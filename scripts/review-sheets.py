"""Create contact sheets and an offline index from the Playwright screenshot manifest."""
import html
import json
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1] / "review" / "screenshots"


def contact_sheet(group, shots, prefix, output):
    thumbs = []
    for shot in shots:
        with Image.open(ROOT / shot["file"]) as source:
            # The index opens the complete document screenshot. The sheet shows the initial viewport.
            picture = source.crop((0, 0, source.width, min(source.height, shot["height"]))).convert("RGB")
            picture.thumbnail((360, 264), Image.Resampling.LANCZOS)
            thumbs.append((shot, picture))
    width, height, columns = 384, 296, 3
    canvas = Image.new("RGB", (width * columns, 34 + height * ((len(thumbs) + 2) // 3)), "#e7ece4")
    draw = ImageDraw.Draw(canvas)
    draw.text((12, 9), group, font=ImageFont.load_default(size=15), fill="#20392d")
    for index, (shot, picture) in enumerate(thumbs):
        x, y = (index % columns) * width + 10, (index // columns) * height + 37
        file = Path(shot["file"])
        draw.text((x, y), f"{shot['role']} / {file.stem}", font=ImageFont.load_default(size=13), fill="#20392d")
        canvas.paste(picture, (x, y + 22))
    path = output / f"{prefix}.png"
    canvas.save(path, optimize=True)
    return path.relative_to(ROOT).as_posix()


def main():
    data = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    output = ROOT / "contact-sheets"
    output.mkdir(exist_ok=True)
    groups = defaultdict(list)
    for record in data["screenshots"]:
        device, role, _ = record["file"].split("/")
        groups[f"{device}-{role}" if device == "desktop" else device].append(record)
    content = []
    for group, shots in groups.items():
        cards = []
        for position in range(0, len(shots), 9):
            page = position // 9 + 1
            sheet = contact_sheet(group, shots[position : position + 9], f"{group}-{page:02}", output)
            cards.append(f'<a href="{sheet}">Contact sheet {page}</a>')
        items = []
        for shot in shots:
            file = html.escape(shot["file"], quote=True)
            name = html.escape(Path(shot["file"]).stem.replace("-", " "))
            items.append(f'<li><a href="{file}">{html.escape(shot["role"])} · {name}</a></li>')
        links = " · ".join(cards)
        content.append(f"<section><h2>{html.escape(group.title())}</h2><p>{links}</p><ul>{''.join(items)}</ul></section>")
    title = "MediShare visual verification"
    markup = (
        f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" '
        f'content="width=device-width,initial-scale=1"><title>{title}</title>'
        "<style>body{font:15px/1.55 system-ui,sans-serif;color:#263d30;background:#f4f6f0;margin:24px auto;"
        "max-width:950px;padding:0 16px}section{border-top:1px solid #d7e1d5;padding:12px 0}a{color:#245b42}"
        "ul{columns:2;list-style:square}@media(max-width:590px){ul{columns:1}}</style>"
        f"<h1>{title}</h1><p>{len(data['screenshots'])} captures from the isolated synthetic review workspace. "
        "Each file is a full-page capture. Contact sheets show the initial viewport.</p>"
        '<p><a href="manifest.json">Screenshot manifest and browser diagnostics</a></p>'
        f"{''.join(content)}</html>"
    )
    (ROOT / "index.html").write_text(markup, encoding="utf-8")
    print(f"Wrote {len(data['screenshots'])} screenshot links and {len(list(output.glob('*.png')))} contact sheets.")


if __name__ == "__main__":
    main()
