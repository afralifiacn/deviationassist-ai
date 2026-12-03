"""Unit tests for services.ai_service using mocked Gemini responses."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from dotenv import load_dotenv as real_load_dotenv
from google.genai import errors as genai_errors

from services import ai_service

SAMPLE_DEVIATION = {
    "id": 1,
    "title": "Tablet coating pan inlet temperature excursion",
    "description": (
        "During film coating of Paracetamol 500mg Batch B-204, inlet air "
        "temperature rose from 60°C setpoint to 68°C for approximately 20 minutes "
        "before the operator noticed the alarm."
    ),
    "deviation_date": "2026-11-15",
    "category": "Equipment",
    "severity": "Major",
    "status": "Under Investigation",
    "area_or_equipment": "Tablet Coater #2",
    "product_or_batch": "Paracetamol 500mg / B-204",
    "immediate_action": "Coating paused and batch placed on QA hold.",
}


@pytest.fixture(autouse=True)
def isolated_ai_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests isolated from any local .env file and reset cached clients."""
    ai_service._CLIENT_CACHE.clear()
    monkeypatch.setattr(ai_service, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key-12345")
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "30")


def _mock_gemini_text(monkeypatch: pytest.MonkeyPatch, raw_text: str | None) -> MagicMock:
    """Patch genai.Client so no real network call is made."""
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(text=raw_text)
    mock_client_cls = MagicMock(return_value=mock_client)
    monkeypatch.setattr(ai_service.genai, "Client", mock_client_cls)
    return mock_client


def _assert_standard_meta(result: dict, expected_task: str) -> None:
    meta = result["meta"]
    assert meta["task"] == expected_task
    assert meta["is_ai_suggestion"] is True
    assert meta["requires_human_review"] is True
    assert meta["human_verified"] is False
    assert isinstance(meta["disclaimer"], str) and meta["disclaimer"]


# ---------------------------------------------------------------------------
# Successful response tests
# ---------------------------------------------------------------------------


def test_generate_incident_summary_success(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "summary": "Inlet air temperature on Tablet Coater #2 exceeded setpoint by 8°C for 20 minutes during Batch B-204.",
        "key_facts_observed": [
            "Inlet air temperature rose from 60°C to 68°C.",
            "Duration was approximately 20 minutes.",
            "Batch B-204 was placed on QA hold.",
        ],
        "insufficient_info": False,
        "missing_info_notes": [],
    }
    mock_client = _mock_gemini_text(monkeypatch, json.dumps(payload))

    result = ai_service.generate_incident_summary(SAMPLE_DEVIATION)

    assert result["success"] is True
    assert result["status"] == "ok"
    assert result["error"] is None
    assert result["insufficient_info"] is False
    assert result["data"]["summary"] == payload["summary"]
    assert len(result["data"]["key_facts_observed"]) == 3
    _assert_standard_meta(result, "incident_summary")
    mock_client.models.generate_content.assert_called_once()


def test_generate_contributing_factors_handles_markdown_fences(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "potential_contributing_factors": [
            {
                "category": "Equipment",
                "factor": "Possible temperature sensor calibration drift.",
                "basis_in_input": "Inlet air temperature rose from 60°C to 68°C.",
            }
        ],
        "insufficient_info": False,
        "missing_info_notes": [],
    }
    fenced = f"```json\n{json.dumps(payload)}\n```"
    _mock_gemini_text(monkeypatch, fenced)

    result = ai_service.generate_contributing_factors(
        SAMPLE_DEVIATION,
        additional_context="Sensor last calibrated 11 months ago.",
    )

    assert result["success"] is True
    assert result["status"] == "ok"
    factors = result["data"]["potential_contributing_factors"]
    assert len(factors) == 1
    assert factors[0]["category"] == "Equipment"
    _assert_standard_meta(result, "contributing_factors")


def test_generate_investigation_questions_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "investigation_questions": [
            {
                "question": "When was the inlet air temperature sensor last calibrated?",
                "rationale": "Checks whether sensor drift contributed to the excursion.",
            },
            {
                "question": "Was the alarm audible and acknowledged per SOP?",
                "rationale": "Clarifies why 20 minutes elapsed before response.",
            },
        ],
        "insufficient_info": False,
        "missing_info_notes": [],
    }
    _mock_gemini_text(monkeypatch, json.dumps(payload))

    result = ai_service.generate_investigation_questions(
        SAMPLE_DEVIATION,
        contributing_factors=["Possible sensor drift"],
        focus_area="Equipment controls",
    )

    assert result["success"] is True
    assert len(result["data"]["investigation_questions"]) == 2
    _assert_standard_meta(result, "investigation_questions")


def test_generate_followup_questions_respects_max_and_five_whys_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "followup_questions": [
            {"question": "Why was the alarm threshold not noticed earlier?", "purpose": "Check alarm visibility"},
            {"question": "Why did the damper fail to modulate?", "purpose": "Check actuator control"},
            {"question": "Why was no secondary interlock triggered?", "purpose": "Check safety limit"},
        ],
        "insufficient_info": False,
        "missing_info_notes": [],
    }
    mock_client = _mock_gemini_text(monkeypatch, json.dumps(payload))

    result = ai_service.generate_followup_questions(
        SAMPLE_DEVIATION,
        context={"why_1_answer": "Operator was inspecting packaging line in adjacent room."},
        history=[{"question": "Why did temperature stay elevated?", "answer": "Alarm was not heard."}],
        purpose="five_whys",
        max_questions=2,
    )

    assert result["success"] is True
    assert len(result["data"]["followup_questions"]) == 2
    _assert_standard_meta(result, "followup_questions")
    call_kwargs = mock_client.models.generate_content.call_args.kwargs
    assert "5 Whys" in call_kwargs["contents"]


def test_generate_capa_suggestions_success_and_missing_findings_warning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "corrective_actions": [
            {"action": "Verify calibration of Tablet Coater #2 inlet sensor.", "target": "Equipment accuracy"}
        ],
        "preventive_actions": [
            {"action": "Review alarm escalation and preventive maintenance schedule.", "target": "Recurrence prevention"}
        ],
        "insufficient_info": False,
        "missing_info_notes": [],
    }
    _mock_gemini_text(monkeypatch, json.dumps(payload))

    result = ai_service.generate_capa_suggestions(SAMPLE_DEVIATION)

    assert result["success"] is True
    assert len(result["data"]["corrective_actions"]) == 1
    assert len(result["data"]["preventive_actions"]) == 1
    assert any("investigation findings" in w.lower() for w in result["warnings"])
    _assert_standard_meta(result, "capa_suggestions")


def test_shared_client_reused_across_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "summary": "Summary text.",
        "key_facts_observed": ["Fact 1"],
        "insufficient_info": False,
        "missing_info_notes": [],
    }
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(text=json.dumps(payload))
    mock_client_cls = MagicMock(return_value=mock_client)
    monkeypatch.setattr(ai_service.genai, "Client", mock_client_cls)

    ai_service.generate_incident_summary(SAMPLE_DEVIATION)
    ai_service.generate_incident_summary(SAMPLE_DEVIATION)

    mock_client_cls.assert_called_once()
    assert mock_client.models.generate_content.call_count == 2


# ---------------------------------------------------------------------------
# Missing / insufficient input tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_deviation",
    [
        None,
        {},
        {"title": "", "description": ""},
        {"title": "Short incident", "description": "Too short"},
    ],
)
def test_missing_or_insufficient_deviation_skips_api_call(
    monkeypatch: pytest.MonkeyPatch,
    bad_deviation: object,
) -> None:
    mock_client = _mock_gemini_text(monkeypatch, "{}")

    result = ai_service.generate_incident_summary(bad_deviation)  # type: ignore[arg-type]

    assert result["success"] is False
    assert result["status"] == "insufficient_input"
    assert result["insufficient_info"] is True
    assert result["missing_info_notes"]
    assert result["data"] is None
    mock_client.models.generate_content.assert_not_called()


def test_followup_questions_missing_context_and_history(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_client = _mock_gemini_text(monkeypatch, "{}")

    result = ai_service.generate_followup_questions(
        SAMPLE_DEVIATION,
        context="",
        history=[],
    )

    assert result["success"] is False
    assert result["status"] == "insufficient_input"
    assert result["insufficient_info"] is True
    mock_client.models.generate_content.assert_not_called()


def test_followup_questions_invalid_max_questions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mock_client = _mock_gemini_text(monkeypatch, "{}")

    result = ai_service.generate_followup_questions(
        SAMPLE_DEVIATION,
        context="Operator noticed excursion at 10:15.",
        max_questions=0,
    )

    assert result["success"] is False
    assert result["status"] == "error"
    mock_client.models.generate_content.assert_not_called()


def test_llm_flags_insufficient_info(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = {
        "summary": "Temperature excursion reported, but equipment ID and batch impact are unspecified.",
        "key_facts_observed": ["Temperature excursion occurred."],
        "insufficient_info": True,
        "missing_info_notes": ["Specify affected batch number and duration."],
    }
    _mock_gemini_text(monkeypatch, json.dumps(payload))

    result = ai_service.generate_incident_summary(
        {
            "title": "Temperature excursion",
            "description": "Temperature exceeded the allowed operating range during production.",
        }
    )

    assert result["success"] is True
    assert result["insufficient_info"] is True
    assert "Specify affected batch number and duration." in result["missing_info_notes"]
    assert result["warnings"]  # optional date/category/severity missing


# ---------------------------------------------------------------------------
# API key, API error, and timeout tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("api_key_value", ["", "your_gemini_api_key_here"])
def test_missing_or_placeholder_api_key(
    monkeypatch: pytest.MonkeyPatch,
    api_key_value: str,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", api_key_value)
    mock_client = _mock_gemini_text(monkeypatch, "{}")

    result = ai_service.generate_incident_summary(SAMPLE_DEVIATION)

    assert result["success"] is False
    assert result["status"] == "error"
    assert "GEMINI_API_KEY" in result["error"]
    mock_client.models.generate_content.assert_not_called()


def test_project_env_path_points_to_repo_root() -> None:
    expected_root_env = Path(__file__).resolve().parent.parent / ".env"
    assert ai_service.PROJECT_ENV_PATH == expected_root_env


@pytest.mark.parametrize("stale_value", ["", "your_gemini_api_key_here"])
def test_placeholder_env_var_is_replaced_by_dotenv(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    stale_value: str,
) -> None:
    temp_env = tmp_path / ".env"
    temp_env.write_text("GEMINI_API_KEY=valid-dotenv-key-123\n", encoding="utf-8")

    monkeypatch.setattr(ai_service, "PROJECT_ENV_PATH", temp_env)
    monkeypatch.setattr(ai_service, "load_dotenv", real_load_dotenv)
    monkeypatch.setenv("GEMINI_API_KEY", stale_value)

    config = ai_service._load_provider_config()

    assert config["api_key"] == "valid-dotenv-key-123"


def test_valid_env_var_takes_priority_over_dotenv(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    temp_env = tmp_path / ".env"
    temp_env.write_text("GEMINI_API_KEY=dotenv-lower-priority-key\n", encoding="utf-8")

    monkeypatch.setattr(ai_service, "PROJECT_ENV_PATH", temp_env)
    monkeypatch.setattr(ai_service, "load_dotenv", real_load_dotenv)
    monkeypatch.setenv("GEMINI_API_KEY", "valid-os-env-priority-key")

    config = ai_service._load_provider_config()

    assert config["api_key"] == "valid-os-env-priority-key"


def test_api_auth_error_does_not_leak_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "secret-test-key-xyz"
    monkeypatch.setenv("GEMINI_API_KEY", secret)
    mock_client = _mock_gemini_text(monkeypatch, "{}")
    mock_client.models.generate_content.side_effect = genai_errors.APIError(
        401,
        {"error": {"message": "API key not valid."}},
    )

    result = ai_service.generate_contributing_factors(SAMPLE_DEVIATION)

    assert result["success"] is False
    assert result["status"] == "error"
    assert "authentication failed" in result["error"].lower()
    assert secret not in result["error"]


def test_api_rate_limit_error(monkeypatch: pytest.MonkeyPatch) -> None:
    mock_client = _mock_gemini_text(monkeypatch, "{}")
    mock_client.models.generate_content.side_effect = genai_errors.APIError(
        429,
        {"error": {"message": "Quota exceeded"}},
    )

    result = ai_service.generate_investigation_questions(SAMPLE_DEVIATION)

    assert result["success"] is False
    assert result["status"] == "error"
    assert "rate limit" in result["error"].lower()


def test_timeout_error_handled_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    mock_client = _mock_gemini_text(monkeypatch, "{}")
    mock_client.models.generate_content.side_effect = TimeoutError("Read timed out")

    result = ai_service.generate_capa_suggestions(SAMPLE_DEVIATION)

    assert result["success"] is False
    assert result["status"] == "error"
    assert "timed out" in result["error"].lower()


def test_unsupported_provider_handled_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "unknown_provider")

    result = ai_service.generate_incident_summary(SAMPLE_DEVIATION)

    assert result["success"] is False
    assert result["status"] == "error"
    assert "unsupported llm_provider" in result["error"].lower()


# ---------------------------------------------------------------------------
# Malformed / empty / incomplete response tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw_response",
    [
        "",
        "   ",
        None,
        "Here is your summary without JSON.",
        '["list_instead_of_dict"]',
        json.dumps({"summary": "Missing key_facts_observed field"}),
        json.dumps({"summary": "", "key_facts_observed": []}),
    ],
)
def test_malformed_or_incomplete_responses(
    monkeypatch: pytest.MonkeyPatch,
    raw_response: str | None,
) -> None:
    _mock_gemini_text(monkeypatch, raw_response)

    result = ai_service.generate_incident_summary(SAMPLE_DEVIATION)

    assert result["success"] is False
    assert result["status"] == "error"
    assert result["data"] is None
    assert result["error"]
    _assert_standard_meta(result, "incident_summary")
