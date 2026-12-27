from scripts.export_demo import render, ROOT


def test_preview_is_up_to_date():
    assert (ROOT / "docs/demo.html").read_text(encoding="utf-8") == render()
