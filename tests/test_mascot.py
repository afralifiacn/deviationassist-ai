"""Tests for services.mascot (markup, stylesheet and assets only; no browser)."""

from __future__ import annotations

import pytest

from services import mascot


@pytest.mark.parametrize("state", mascot.STATES)
def test_markup_has_state_class_and_default_message(state: str) -> None:
    markup = mascot.build_markup(state)
    assert f"da-mascot--{state}" in markup
    assert "da-mascot-bubble" in markup


def test_unknown_state_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unknown mascot state"):
        mascot.build_markup("dancing")


def test_custom_message_is_html_escaped() -> None:
    markup = mascot.build_markup("talking", "<script>alert(1)</script>")
    assert "<script>" not in markup
    assert "&lt;script&gt;" in markup


def test_thinking_state_shows_dots_only_there() -> None:
    assert "da-dots" in mascot.build_markup("thinking")
    assert "da-dots" not in mascot.build_markup("talking")


def test_talking_message_keeps_suggestions_preliminary() -> None:
    assert "preliminary" in mascot.MESSAGES["talking"].lower()
    assert "review" in mascot.MESSAGES["talking"].lower()


def test_state_for_maps_ai_results() -> None:
    assert mascot.state_for({"success": True}) == "talking"
    assert mascot.state_for({"success": False, "error": "x"}) == "error"
    assert mascot.state_for(None) == "error"


def test_stylesheet_inlines_all_images_and_has_no_placeholders() -> None:
    css = mascot.build_css()
    assert "__MASCOT_" not in css
    assert css.count("data:image/webp;base64,") == 3  # sprite, error, wave
    for animation in ("da-blink", "da-talk", "da-tilt", "da-wave-a", "da-wave-b"):
        assert f"@keyframes {animation}" in css


def test_wave_state_has_clickable_toggle_that_restarts_the_wave() -> None:
    markup = mascot.build_markup("wave")
    assert 'type="checkbox"' in markup
    assert 'id="da-wave-toggle"' in markup
    assert 'for="da-wave-toggle"' in markup
    assert "da-wave-body" in markup and "da-wave-arcs" in markup
    css = mascot.build_css()
    assert ".da-wave-toggle:checked" in css
    # The two keyframe sets must stay identical: only the name differs.
    body_a = css.split("@keyframes da-wave-a")[1].split("@keyframes")[0]
    body_b = css.split("@keyframes da-wave-b")[1].split("@keyframes")[0]
    assert body_a == body_b


def test_wave_message_is_english_and_introduces_deon() -> None:
    assert "Deon" in mascot.MESSAGES["wave"]


def test_other_states_do_not_get_the_wave_toggle() -> None:
    for state in ("idle", "thinking", "talking", "error"):
        assert "da-wave-toggle" not in mascot.build_markup(state)


def test_reduced_motion_also_stops_the_wave() -> None:
    css = mascot.build_css()
    reduced = css.split("prefers-reduced-motion")[1]
    assert ".da-wave-stage" in reduced and ".da-wave-arcs" in reduced


def test_asset_files_exist() -> None:
    for path in (mascot._CSS_FILE, mascot._SPRITE_FILE, mascot._ERROR_FILE, mascot._WAVE_FILE):
        assert path.is_file(), path
