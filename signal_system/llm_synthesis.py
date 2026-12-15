"""Optional Qwen/Gemini Manager-Worker desk synthesis for weekly reports."""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any


def _get_llm_config() -> dict[str, str]:
    return {
        "qwen_api_key": os.environ.get("QWEN_API_KEY", "").strip(),
        "qwen_base_url": os.environ.get(
            "QWEN_BASE_URL",
            "https://token-plan.maas.qwencloudapi.com/compatible-mode/v1",
        ).strip(),
        "qwen_model": os.environ.get("QWEN_MODEL", "qwen3.8-max").strip(),
        "gemini_api_key": os.environ.get("GEMINI_API_KEY", "").strip(),
    }


def _stream_qwen_completion(
    qwen_client: Any,
    model: str,
    messages: list[dict[str, str]],
    gemini_api_key: str,
) -> str:
    candidate_models = [model, "qwen3.8-flash", "deepseek-v4.1-flash"]
    last_err: Exception | None = None
    for m_name in candidate_models:
        try:
            stream = qwen_client.chat.completions.create(
                model=m_name,
                messages=messages,
                stream=True,
                timeout=180.0,
            )
            chunks = [
                chunk.choices[0].delta.content
                for chunk in stream
                if chunk.choices
                and chunk.choices[0].delta
                and chunk.choices[0].delta.content
            ]
            text = "".join(chunks).strip()
            if text:
                return text
        except Exception as exc:
            last_err = exc
            print(
                f"Notice: {m_name} stream attempt failed ({exc}), trying next...",
                file=sys.stderr,
            )

    if gemini_api_key:
        from google import genai

        g_client = genai.Client(api_key=gemini_api_key)
        combined = "\n\n".join(
            f"[{m['role'].upper()}]:\n{m['content']}" for m in messages
        )
        resp = g_client.models.generate_content(
            model="gemini-3.8-flash", contents=combined
        )
        if resp and resp.text:
            return resp.text
    raise RuntimeError(f"All model completion attempts failed: {last_err}")


def _call_manager_review(
    prompt: str, qwen_client: Any | None, gemini_api_key: str
) -> str:
    if gemini_api_key:
        try:
            from google import genai

            g_client = genai.Client(api_key=gemini_api_key)
            resp = g_client.models.generate_content(
                model="gemini-3.8-flash", contents=prompt
            )
            if resp and resp.text:
                return resp.text
        except Exception as exc:
            print(
                f"Notice: Gemini Manager call failed ({exc}); falling back.",
                file=sys.stderr,
            )

    if qwen_client is not None:
        return _stream_qwen_completion(
            qwen_client,
            "deepseek-v4-pro",
            [
                {
                    "role": "system",
                    "content": "You are the Chief Fixed-Income Strategist reviewing a commodity-to-bond desk synthesis.",
                },
                {"role": "user", "content": prompt},
            ],
            gemini_api_key="",
        )
    raise RuntimeError("No LLM client available for Manager review")


def generate_llm_desk_synthesis(
    payload: dict[str, Any],
    evaluation: dict[str, Any],
) -> dict[str, Any] | None:
    """Run optional Qwen/Gemini desk synthesis strictly anchored to deterministic telemetry."""
    cfg = _get_llm_config()
    if not cfg["qwen_api_key"] and not cfg["gemini_api_key"]:
        print(
            "Notice: No LLM API keys configured; skipping LLM desk synthesis.",
            file=sys.stderr,
        )
        return None

    telemetry_payload = {
        "as_of_date": payload.get("as_of_date"),
        "source_mode": payload.get("source_mode"),
        "factors": evaluation.get("factors"),
        "regime": evaluation.get("regime"),
        "dual_gate": evaluation.get("dual_gate"),
        "active_kills": [k["id"] for k in evaluation.get("active_kills", [])],
        "components": payload.get("components"),
        "gates": payload.get("gates"),
        "bond_anchors": payload.get("bond_anchors"),
        "trade_matrix": evaluation.get("trade_matrix"),
    }

    prompt = f"""You are a Fixed-Income & Commodity Quantamental Strategist interpreting deterministic telemetry for {payload.get('as_of_date')}.

CRITICAL RULES:
1. Do NOT make any short-term price point forecasts or target price numbers for oil, commodities, FX, or bonds.
2. Anchor all figures strictly to the deterministic JSON telemetry below.
3. Focus on fixed-income transmission (duration, 2s10s/5s30s curve, TIPS breakevens, HY OAS, and CGB cycle).

TELEMETRY:
{json.dumps(telemetry_payload, indent=2)}

Return ONLY a valid JSON object (wrapped in ```json ... ```) with this exact schema:
{{
  "headline_title": "Short institutional title summarizing the commodity-to-bond regime",
  "regime_summary": "1-2 concise paragraphs synthesizing I_Demand, I_CostPush, quadrant positioning, and Dual-Gate conviction.",
  "horizon_positioning": "Concise walkthrough of T1-T4 fixed-income trade positioning and base-effect implications.",
  "kill_criteria_watch": "Assessment of the 4 Kill Criteria circuit breakers and physical curve confirmation (backwardation/contango).",
  "watchpoints": [
    "Watchpoint 1",
    "Watchpoint 2",
    "Watchpoint 3"
  ]
}}"""

    try:
        qwen_client = None
        if cfg["qwen_api_key"]:
            from openai import OpenAI

            qwen_client = OpenAI(
                api_key=cfg["qwen_api_key"], base_url=cfg["qwen_base_url"]
            )

        if qwen_client is not None:
            draft_text = _stream_qwen_completion(
                qwen_client,
                cfg["qwen_model"],
                [
                    {
                        "role": "system",
                        "content": "You write disciplined fixed-income quantamental desk notes without price point forecasts.",
                    },
                    {"role": "user", "content": prompt},
                ],
                gemini_api_key=cfg["gemini_api_key"],
            )
            review_prompt = (
                "Audit this desk synthesis for strict compliance: (1) zero price point predictions, "
                "(2) accurate citation of telemetry numbers, (3) concise institutional clarity. "
                "Output the final corrected JSON object wrapped in ```json ... ``` with the exact same schema.\n\n"
                f"DRAFT:\n{draft_text}"
            )
            raw_text = _call_manager_review(
                review_prompt, qwen_client, cfg["gemini_api_key"]
            )
        else:
            raw_text = _call_manager_review(prompt, None, cfg["gemini_api_key"])

        match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", raw_text, flags=re.DOTALL)
        if match:
            json_str = match.group(1)
        else:
            start_i, end_i = raw_text.find("{"), raw_text.rfind("}")
            json_str = (
                raw_text[start_i : end_i + 1]
                if (start_i != -1 and end_i != -1)
                else raw_text
            )
        return json.loads(json_str)
    except Exception as exc:
        print(
            f"Warning: LLM desk synthesis failed ({exc}); proceeding deterministically.",
            file=sys.stderr,
        )
        return None
