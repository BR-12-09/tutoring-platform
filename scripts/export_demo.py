"""Bundle the same UI and six sample offers in a standalone local preview."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]


def render():
    def read(name):
        return (ROOT / name).read_text(encoding="utf-8")

    html = read("frontend/index.html")
    css = read("frontend/style.css")
    source = json.loads(read("scripts/sample.json"))
    sample = json.dumps(source, ensure_ascii=False).replace("<", chr(92) + "u003c")
    preview = read("scripts/preview.js")
    client = read("frontend/app.js")
    script = f"<script>{preview}\nwindow.preview = makePreview({sample});</script>\n<script>{client}</script>"
    return html.replace('<link rel="stylesheet" href="style.css">', f"<style>{css}</style>").replace(
        '<script src="app.js"></script>', script
    )


if __name__ == "__main__":
    path = ROOT / "docs/demo.html"
    path.parent.mkdir(exist_ok=True)
    path.write_text(render(), encoding="utf-8")
