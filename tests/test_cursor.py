from services.cursor import CURSOR_DIR, CURSOR_NAMES, build_css


def test_css_defines_all_cursors():
    css = build_css()
    for name in CURSOR_NAMES:
        assert f"--cur-{name}" in css


def test_cursor_assets_exist():
    assert (CURSOR_DIR / "cursors.json").exists()
    for name in CURSOR_NAMES:
        assert (CURSOR_DIR / f"{name}.png").exists(), name
