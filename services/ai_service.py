"""Shared AI service for DeviationAssist AI.

Provides a single, reusable LLM integration layer for:
- AI Investigation (pages/2_AI_Investigation.py)
- Root Cause Analysis (pages/3_Root_Cause_Analysis.py)
- CAPA Generator (pages/4_CAPA_Generator.py)

All outputs are preliminary decision-support suggestions and must be
reviewed by qualified personnel before being used as investigation findings.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

DEFAULT_PROVIDER = "gemini"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_TIMEOUT_SECONDS = 30
MIN_DESCRIPTION_LENGTH = 15
PROJECT_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"

PLACEHOLDER_API_KEYS = {
    "",
    "your_gemini_api_key_here",
    "your_api_key_here",
    "replace_me",
}

STANDARD_DISCLAIMER = (
    "AI-generated suggestion only. Users must review and verify all outputs. "
    "Does not confirm root cause, approve CAPA, or guarantee GMP compliance."
)

SYSTEM_GUARDRAILS = (
    "You are an assistant for a pharmaceutical deviation documentation prototype "
    "(DeviationAssist AI). Follow these strict safety rules:\n"
    "1. Base your response ONLY on the facts explicitly provided in the input.\n"
    "2. NEVER invent incident details, batch numbers, timestamps, SOPs, or test results.\n"
    "3. Present all causes, factors, and actions strictly as preliminary suggestions "
    "for human review—NEVER declare a confirmed root cause or approved CAPA.\n"
    "4. Do NOT claim that any investigation is resolved or GMP-compliant.\n"
    "5. If provided information is incomplete or ambiguous, set "
    '"insufficient_info" to true and explain what is missing in "missing_info_notes".\n'
    "6. Respond ONLY with valid JSON matching the requested schema."
)

# Single cached client connection keyed by (api_key, timeout_ms)
_CLIENT_CACHE: dict[tuple[str, int], genai.Client] = {}


def _build_response(
    *,
    task: str,
    success: bool,
    status: str,
    data: dict[str, Any] | None = None,
    error: str | None = None,
    warnings: list[str] | None = None,
    insufficient_info: bool = False,
    missing_info_notes: list[str] | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    """Build the standardized response dictionary returned by all AI functions."""
    return {
        "success": success,
        "status": status,
        "data": data,
        "error": error,
        "warnings": warnings or [],
        "insufficient_info": insufficient_info,
        "missing_info_notes": missing_info_notes or [],
        "meta": {
            "task": task,
            "is_ai_suggestion": True,
            "requires_human_review": True,
            "human_verified": False,
            "disclaimer": STANDARD_DISCLAIMER,
            "model": model,
        },
    }


def _load_provider_config() -> dict[str, Any]:
    """Load isolated LLM provider settings from environment / project-root .env."""
    for key_var in ("GEMINI_API_KEY", "LLM_API_KEY"):
        if key_var in os.environ and os.environ[key_var].strip().lower() in PLACEHOLDER_API_KEYS:
            os.environ.pop(key_var, None)

    load_dotenv(dotenv_path=PROJECT_ENV_PATH, override=False)

    provider = (os.getenv("LLM_PROVIDER") or DEFAULT_PROVIDER).strip().lower()
    api_key = (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("LLM_API_KEY")
        or ""
    ).strip()
    model = (os.getenv("LLM_MODEL") or DEFAULT_GEMINI_MODEL).strip()

    raw_timeout = (os.getenv("LLM_TIMEOUT_SECONDS") or "").strip()
    try:
        timeout_seconds = int(raw_timeout) if raw_timeout else DEFAULT_TIMEOUT_SECONDS
    except ValueError:
        timeout_seconds = DEFAULT_TIMEOUT_SECONDS
    if timeout_seconds <= 0:
        timeout_seconds = DEFAULT_TIMEOUT_SECONDS

    return {
        "provider": provider,
        "api_key": api_key,
        "model": model,
        "timeout_seconds": timeout_seconds,
    }


def _get_gemini_client(api_key: str, timeout_seconds: int) -> genai.Client:
    """Return a shared Gemini client instance for the active configuration."""
    timeout_ms = timeout_seconds * 1000
    cache_key = (api_key, timeout_ms)
    if cache_key not in _CLIENT_CACHE:
        _CLIENT_CACHE[cache_key] = genai.Client(
            api_key=api_key,
            http_options=genai_types.HttpOptions(timeout=timeout_ms),
        )
    return _CLIENT_CACHE[cache_key]


def _call_llm(
    system_prompt: str,
    user_prompt: str,
    config: dict[str, Any],
    temperature: float = 0.2,
) -> str:
    """Invoke the configured LLM provider and return raw text output."""
    provider = config["provider"]
    if provider != "gemini":
        raise ValueError(
            f"Unsupported LLM_PROVIDER '{provider}'. Currently supported: 'gemini'."
        )

    client = _get_gemini_client(config["api_key"], config["timeout_seconds"])
    response = client.models.generate_content(
        model=config["model"],
        contents=user_prompt,
        config=genai_types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            response_mime_type="application/json",
        ),
    )

    text = getattr(response, "text", None)
    if not isinstance(text, str) or not text.strip():
        raise ValueError("EMPTY_RESPONSE")
    return text


def _map_api_error(exc: Exception) -> str:
    """Convert provider or network exceptions into safe, user-facing messages."""
    if isinstance(exc, TimeoutError):
        return "AI service request timed out. Please try again later."

    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        detail = str(getattr(exc, "message", "") or "").lower()
        if code in (401, 403) or "api key" in detail or "permission" in detail:
            return (
                "AI service authentication failed. Check that GEMINI_API_KEY "
                "is valid in your local .env file."
            )
        if code == 429 or "quota" in detail or "rate" in detail:
            return "AI service rate limit or quota exceeded. Please wait and try again."
        if code in (408, 504) or "timeout" in detail:
            return "AI service request timed out. Please try again later."
        return f"AI service returned an API error (status {code or 'unknown'})."

    message = str(exc).lower()
    if "timed out" in message or "timeout" in message:
        return "AI service request timed out. Please try again later."
    if "unsupported llm_provider" in message:
        return str(exc)
    if "empty_response" in message:
        return "AI service returned an empty response. Please try again."

    return "AI service is currently unavailable due to an unexpected error."


def _strip_markdown_fences(raw_text: str) -> str:
    """Remove surrounding markdown code fences if an LLM wraps JSON output."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


def _parse_json_response(
    raw_text: str,
    required_keys: tuple[str, ...],
) -> tuple[dict[str, Any] | None, str | None]:
    """Parse and validate JSON returned by the LLM."""
    cleaned = _strip_markdown_fences(raw_text)
    if not cleaned:
        return None, "AI service returned an empty response."

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        return None, "AI service returned a malformed response that could not be parsed."

    if not isinstance(parsed, dict):
        return None, "AI service returned an unexpected response structure."

    missing_keys = [key for key in required_keys if key not in parsed]
    if missing_keys:
        return (
            None,
            "AI service returned an incomplete response "
            f"(missing fields: {', '.join(missing_keys)}).",
        )

    return parsed, None


def _normalize_deviation(
    deviation: Any,
) -> tuple[dict[str, Any] | None, list[str], list[str]]:
    """Validate and normalize a deviation dictionary into canonical fields."""
    if not isinstance(deviation, dict) or not deviation:
        return (
            None,
            [],
            [
                "A deviation record dictionary with 'title' and 'description' is required."
            ],
        )

    normalized = {
        "id": deviation.get("id"),
        "title": str(deviation.get("title") or "").strip(),
        "description": str(deviation.get("description") or "").strip(),
        "deviation_date": str(
            deviation.get("deviation_date") or deviation.get("date") or ""
        ).strip(),
        "category": str(deviation.get("category") or "").strip(),
        "severity": str(deviation.get("severity") or "").strip(),
        "status": str(deviation.get("status") or "").strip(),
        "area_or_equipment": str(
            deviation.get("area_or_equipment")
            or deviation.get("equipment")
            or deviation.get("department")
            or ""
        ).strip(),
        "product_or_batch": str(deviation.get("product_or_batch") or "").strip(),
        "immediate_action": str(
            deviation.get("immediate_action")
            or deviation.get("immediate_action_taken")
            or ""
        ).strip(),
    }

    missing_required: list[str] = []
    if not normalized["title"]:
        missing_required.append("Deviation title is missing.")
    if not normalized["description"]:
        missing_required.append("Deviation description is missing.")
    elif len(normalized["description"]) < MIN_DESCRIPTION_LENGTH:
        missing_required.append(
            "Deviation description is too brief. Provide more detail about what "
            "occurred, affected process/equipment, and observed impact."
        )

    if missing_required:
        return None, [], missing_required

    warnings: list[str] = []
    for field_name, label in (
        ("deviation_date", "Deviation date"),
        ("category", "Category"),
        ("severity", "Severity"),
    ):
        if not normalized[field_name]:
            warnings.append(f"Optional context '{label}' was not provided.")

    return normalized, warnings, []


def _format_deviation_prompt_block(deviation: dict[str, Any]) -> str:
    """Format normalized deviation fields cleanly for prompt input."""
    fields = [
        ("Title", deviation["title"]),
        ("Description", deviation["description"]),
        ("Date", deviation["deviation_date"] or "Not provided"),
        ("Category", deviation["category"] or "Not provided"),
        ("Severity", deviation["severity"] or "Not provided"),
        ("Status", deviation["status"] or "Not provided"),
        ("Area/Equipment", deviation["area_or_equipment"] or "Not provided"),
        ("Product/Batch", deviation["product_or_batch"] or "Not provided"),
        ("Immediate Action Taken", deviation["immediate_action"] or "Not provided"),
    ]
    return "\n".join(f"- {label}: {value}" for label, value in fields)


def _execute_ai_task(
    *,
    task: str,
    user_prompt: str,
    required_keys: tuple[str, ...],
    warnings: list[str],
    payload_builder: Any,
) -> dict[str, Any]:
    """Run configuration check, LLM call, JSON parsing, and response wrapping."""
    config = _load_provider_config()

    if config["provider"] == "gemini" and config["api_key"].lower() in PLACEHOLDER_API_KEYS:
        return _build_response(
            task=task,
            success=False,
            status="error",
            error=(
                "Gemini API key is not configured. Copy .env.example to .env "
                "and set GEMINI_API_KEY."
            ),
            warnings=warnings,
            model=None,
        )

    try:
        raw_text = _call_llm(SYSTEM_GUARDRAILS, user_prompt, config)
    except Exception as exc:  # noqa: BLE001 - intentional single error boundary
        return _build_response(
            task=task,
            success=False,
            status="error",
            error=_map_api_error(exc),
            warnings=warnings,
            model=config["model"],
        )

    parsed, parse_error = _parse_json_response(raw_text, required_keys)
    if parse_error or parsed is None:
        return _build_response(
            task=task,
            success=False,
            status="error",
            error=parse_error or "AI service returned an invalid response.",
            warnings=warnings,
            model=config["model"],
        )

    insufficient_info = bool(parsed.get("insufficient_info", False))
    raw_notes = parsed.get("missing_info_notes")
    missing_info_notes = (
        [str(item).strip() for item in raw_notes if str(item).strip()]
        if isinstance(raw_notes, list)
        else []
    )

    data, validation_error = payload_builder(parsed)
    if validation_error or data is None:
        return _build_response(
            task=task,
            success=False,
            status="error",
            error=validation_error or "AI response data was incomplete.",
            warnings=warnings,
            insufficient_info=insufficient_info,
            missing_info_notes=missing_info_notes,
            model=config["model"],
        )

    return _build_response(
        task=task,
        success=True,
        status="ok",
        data=data,
        warnings=warnings,
        insufficient_info=insufficient_info,
        missing_info_notes=missing_info_notes,
        model=config["model"],
    )


def generate_incident_summary(deviation: dict[str, Any]) -> dict[str, Any]:
    """Generate a factual, preliminary summary of a deviation record."""
    task = "incident_summary"
    normalized, warnings, missing = _normalize_deviation(deviation)
    if normalized is None:
        return _build_response(
            task=task,
            success=False,
            status="insufficient_input",
            error="Insufficient deviation details to generate an incident summary.",
            insufficient_info=True,
            missing_info_notes=missing,
        )

    prompt = (
        "Summarize the following pharmaceutical deviation incident strictly using "
        "only the facts provided.\n\n"
        f"{_format_deviation_prompt_block(normalized)}\n\n"
        "Return JSON with exactly these keys:\n"
        "{\n"
        '  "summary": "Concise factual summary (2-4 sentences)",\n'
        '  "key_facts_observed": ["Fact 1", "Fact 2"],\n'
        '  "insufficient_info": false,\n'
        '  "missing_info_notes": ["Optional missing detail"]\n'
        "}"
    )

    def _build_payload(parsed: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
        summary = str(parsed.get("summary") or "").strip()
        facts = parsed.get("key_facts_observed")
        if not summary or not isinstance(facts, list):
            return None, "AI service returned an incomplete incident summary."
        cleaned_facts = [str(item).strip() for item in facts if str(item).strip()]
        return {"summary": summary, "key_facts_observed": cleaned_facts}, None

    return _execute_ai_task(
        task=task,
        user_prompt=prompt,
        required_keys=("summary", "key_facts_observed"),
        warnings=warnings,
        payload_builder=_build_payload,
    )


def generate_contributing_factors(
    deviation: dict[str, Any],
    additional_context: str | None = None,
) -> dict[str, Any]:
    """Generate potential contributing factors as preliminary investigation hypotheses."""
    task = "contributing_factors"
    normalized, warnings, missing = _normalize_deviation(deviation)
    if normalized is None:
        return _build_response(
            task=task,
            success=False,
            status="insufficient_input",
            error="Insufficient deviation details to suggest contributing factors.",
            insufficient_info=True,
            missing_info_notes=missing,
        )

    extra = str(additional_context or "").strip()
    extra_block = f"\nAdditional Context:\n{extra}\n" if extra else ""

    prompt = (
        "Identify potential contributing factors (hypotheses only, NOT confirmed "
        "root causes) for the following deviation.\n\n"
        f"{_format_deviation_prompt_block(normalized)}\n"
        f"{extra_block}\n"
        "Return JSON with exactly these keys:\n"
        "{\n"
        '  "potential_contributing_factors": [\n'
        "    {\n"
        '      "category": "e.g. Equipment / Process / Human / Material / Environment",\n'
        '      "factor": "Potential factor phrased as a hypothesis to verify",\n'
        '      "basis_in_input": "Specific detail from the input supporting this suggestion"\n'
        "    }\n"
        "  ],\n"
        '  "insufficient_info": false,\n'
        '  "missing_info_notes": []\n'
        "}"
    )

    def _build_payload(parsed: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
        raw_factors = parsed.get("potential_contributing_factors")
        if not isinstance(raw_factors, list) or not raw_factors:
            return None, "AI service returned no contributing factors."

        cleaned: list[dict[str, str]] = []
        for item in raw_factors:
            if isinstance(item, dict) and str(item.get("factor") or "").strip():
                cleaned.append(
                    {
                        "category": str(item.get("category") or "General").strip(),
                        "factor": str(item.get("factor") or "").strip(),
                        "basis_in_input": str(item.get("basis_in_input") or "").strip(),
                    }
                )
            elif isinstance(item, str) and item.strip():
                cleaned.append(
                    {"category": "General", "factor": item.strip(), "basis_in_input": ""}
                )

        if not cleaned:
            return None, "AI service returned incomplete contributing factor items."
        return {"potential_contributing_factors": cleaned}, None

    return _execute_ai_task(
        task=task,
        user_prompt=prompt,
        required_keys=("potential_contributing_factors",),
        warnings=warnings,
        payload_builder=_build_payload,
    )


def generate_investigation_questions(
    deviation: dict[str, Any],
    contributing_factors: list[str] | None = None,
    focus_area: str | None = None,
) -> dict[str, Any]:
    """Generate suggested investigation questions to verify facts and explore causes."""
    task = "investigation_questions"
    normalized, warnings, missing = _normalize_deviation(deviation)
    if normalized is None:
        return _build_response(
            task=task,
            success=False,
            status="insufficient_input",
            error="Insufficient deviation details to generate investigation questions.",
            insufficient_info=True,
            missing_info_notes=missing,
        )

    factors_list = [
        str(f).strip() for f in (contributing_factors or []) if str(f).strip()
    ]
    factors_block = (
        "\nPotential Contributing Factors to Explore:\n"
        + "\n".join(f"- {factor}" for factor in factors_list)
        if factors_list
        else ""
    )
    focus_text = str(focus_area or "").strip()
    focus_block = f"\nFocus Area: {focus_text}" if focus_text else ""

    prompt = (
        "Generate practical preliminary investigation questions to help QA or a "
        "pharmacy investigator gather evidence for this deviation.\n\n"
        f"{_format_deviation_prompt_block(normalized)}"
        f"{factors_block}{focus_block}\n\n"
        "Return JSON with exactly these keys:\n"
        "{\n"
        '  "investigation_questions": [\n'
        "    {\n"
        '      "question": "Specific evidence-gathering question",\n'
        '      "rationale": "Why this question helps clarify the deviation"\n'
        "    }\n"
        "  ],\n"
        '  "insufficient_info": false,\n'
        '  "missing_info_notes": []\n'
        "}"
    )

    def _build_payload(parsed: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
        raw_questions = parsed.get("investigation_questions")
        if not isinstance(raw_questions, list) or not raw_questions:
            return None, "AI service returned no investigation questions."

        cleaned: list[dict[str, str]] = []
        for item in raw_questions:
            if isinstance(item, dict) and str(item.get("question") or "").strip():
                cleaned.append(
                    {
                        "question": str(item.get("question") or "").strip(),
                        "rationale": str(item.get("rationale") or "").strip(),
                    }
                )
            elif isinstance(item, str) and item.strip():
                cleaned.append({"question": item.strip(), "rationale": ""})

        if not cleaned:
            return None, "AI service returned incomplete investigation questions."
        return {"investigation_questions": cleaned}, None

    return _execute_ai_task(
        task=task,
        user_prompt=prompt,
        required_keys=("investigation_questions",),
        warnings=warnings,
        payload_builder=_build_payload,
    )


def generate_followup_questions(
    deviation: dict[str, Any],
    context: dict[str, Any] | str,
    history: list[dict[str, str]] | None = None,
    purpose: str = "investigation",
    max_questions: int = 3,
) -> dict[str, Any]:
    """Generate contextual AI-assisted follow-up questions.

    Designed for reuse by both AI Investigation (purpose='investigation')
    and Root Cause Analysis 5 Whys (purpose='five_whys').
    """
    task = "followup_questions"
    normalized, warnings, missing = _normalize_deviation(deviation)
    if normalized is None:
        return _build_response(
            task=task,
            success=False,
            status="insufficient_input",
            error="Insufficient deviation details to generate follow-up questions.",
            insufficient_info=True,
            missing_info_notes=missing,
        )

    if not isinstance(max_questions, int) or max_questions < 1:
        return _build_response(
            task=task,
            success=False,
            status="error",
            error="Parameter 'max_questions' must be a positive integer.",
            warnings=warnings,
        )

    if isinstance(context, dict):
        context_text = json.dumps(context, ensure_ascii=False).strip()
        has_context = any(str(v).strip() for v in context.values() if v is not None)
    else:
        context_text = str(context or "").strip()
        has_context = bool(context_text)

    clean_history = [
        item for item in (history or []) if isinstance(item, dict) and item
    ]

    if not has_context and not clean_history:
        return _build_response(
            task=task,
            success=False,
            status="insufficient_input",
            error="Insufficient follow-up context or history provided.",
            warnings=warnings,
            insufficient_info=True,
            missing_info_notes=[
                "Provide current investigation notes, a Why answer, or prior Q&A history."
            ],
        )

    purpose_clean = str(purpose or "investigation").strip().lower()
    purpose_instruction = (
        "Assist a preliminary 5 Whys root cause analysis by suggesting deeper 'Why' "
        "follow-up questions based on the user's latest answer—without declaring a "
        "confirmed root cause."
        if purpose_clean == "five_whys"
        else "Assist the ongoing preliminary deviation investigation by suggesting "
        "targeted follow-up questions to close information gaps."
    )

    history_block = (
        f"\nPrior Q&A / Steps:\n{json.dumps(clean_history, ensure_ascii=False, indent=2)}\n"
        if clean_history
        else ""
    )

    prompt = (
        f"{purpose_instruction}\n"
        f"Generate at most {max_questions} follow-up questions.\n\n"
        f"{_format_deviation_prompt_block(normalized)}\n"
        f"\nCurrent Context / Latest Response:\n{context_text}\n"
        f"{history_block}\n"
        "Return JSON with exactly these keys:\n"
        "{\n"
        '  "followup_questions": [\n'
        "    {\n"
        '      "question": "Follow-up question text",\n'
        '      "purpose": "What gap or deeper cause this question explores"\n'
        "    }\n"
        "  ],\n"
        '  "insufficient_info": false,\n'
        '  "missing_info_notes": []\n'
        "}"
    )

    def _build_payload(parsed: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
        raw_questions = parsed.get("followup_questions")
        if not isinstance(raw_questions, list) or not raw_questions:
            return None, "AI service returned no follow-up questions."

        cleaned: list[dict[str, str]] = []
        for item in raw_questions[:max_questions]:
            if isinstance(item, dict) and str(item.get("question") or "").strip():
                cleaned.append(
                    {
                        "question": str(item.get("question") or "").strip(),
                        "purpose": str(item.get("purpose") or "").strip(),
                    }
                )
            elif isinstance(item, str) and item.strip():
                cleaned.append({"question": item.strip(), "purpose": ""})

        if not cleaned:
            return None, "AI service returned incomplete follow-up questions."
        return {"followup_questions": cleaned}, None

    return _execute_ai_task(
        task=task,
        user_prompt=prompt,
        required_keys=("followup_questions",),
        warnings=warnings,
        payload_builder=_build_payload,
    )


def generate_capa_suggestions(
    deviation: dict[str, Any],
    investigation_findings: dict[str, Any] | None = None,
    rca_findings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate preliminary Corrective and Preventive Action (CAPA) suggestions.

    Intended for reuse by CAPA Generator (pages/4_CAPA_Generator.py). All
    returned actions are unapproved recommendations requiring human review.
    """
    task = "capa_suggestions"
    normalized, warnings, missing = _normalize_deviation(deviation)
    if normalized is None:
        return _build_response(
            task=task,
            success=False,
            status="insufficient_input",
            error="Insufficient deviation details to generate CAPA suggestions.",
            insufficient_info=True,
            missing_info_notes=missing,
        )

    if not investigation_findings and not rca_findings:
        warnings.append(
            "Neither investigation findings nor RCA findings were provided; "
            "CAPA suggestions are based only on the deviation description."
        )

    inv_block = (
        "\nReviewed Investigation Findings:\n"
        f"{json.dumps(investigation_findings, ensure_ascii=False, indent=2)}\n"
        if investigation_findings
        else ""
    )
    rca_block = (
        "\nPreliminary RCA (5 Whys) Findings:\n"
        f"{json.dumps(rca_findings, ensure_ascii=False, indent=2)}\n"
        if rca_findings
        else ""
    )

    prompt = (
        "Suggest preliminary Corrective Actions (to address the immediate issue) "
        "and Preventive Actions (to prevent recurrence). Present every item strictly "
        "as an unapproved recommendation requiring QA review.\n\n"
        f"{_format_deviation_prompt_block(normalized)}"
        f"{inv_block}{rca_block}\n"
        "Return JSON with exactly these keys:\n"
        "{\n"
        '  "corrective_actions": [\n'
        '    {"action": "Recommended corrective action", "target": "What it addresses"}\n'
        "  ],\n"
        '  "preventive_actions": [\n'
        '    {"action": "Recommended preventive action", "target": "System/process risk addressed"}\n'
        "  ],\n"
        '  "insufficient_info": false,\n'
        '  "missing_info_notes": []\n'
        "}"
    )

    def _clean_actions(raw: Any) -> list[dict[str, str]]:
        if not isinstance(raw, list):
            return []
        actions: list[dict[str, str]] = []
        for item in raw:
            if isinstance(item, dict) and str(item.get("action") or "").strip():
                actions.append(
                    {
                        "action": str(item.get("action") or "").strip(),
                        "target": str(item.get("target") or "").strip(),
                    }
                )
            elif isinstance(item, str) and item.strip():
                actions.append({"action": item.strip(), "target": ""})
        return actions

    def _build_payload(parsed: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
        corrective = _clean_actions(parsed.get("corrective_actions"))
        preventive = _clean_actions(parsed.get("preventive_actions"))
        if not corrective and not preventive:
            return None, "AI service returned no corrective or preventive actions."
        return {
            "corrective_actions": corrective,
            "preventive_actions": preventive,
        }, None

    return _execute_ai_task(
        task=task,
        user_prompt=prompt,
        required_keys=("corrective_actions", "preventive_actions"),
        warnings=warnings,
        payload_builder=_build_payload,
    )
