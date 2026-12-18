"""Portable, offline review of landscape batches. No uploads or automatic approvals."""

from __future__ import annotations

import base64
import io
import json
from html import escape
from typing import TYPE_CHECKING
from urllib.parse import quote

from PIL import Image

from .landscapes import inspect_frame

if TYPE_CHECKING:
    from pathlib import Path


def review(directory: Path, *, originals: bool = True) -> str:
    """Embed small previews so the page can also be shared independently of the PNGs."""
    sections = []
    for plan_path in sorted(directory.glob("*/plan.json")):
        folder = plan_path.parent
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        answers = [json.loads(line) for line in (folder / "result.jsonl").read_text(encoding="utf-8").splitlines()]
        if not answers or answers[-1]["type"] != "views_complete" or answers[-1]["cancelled"]:
            raise ValueError(f"Incomplete capture in {folder}")
        title = escape(plan.get("title", plan["scene"]))
        cards = []
        for i, (shot, answer) in enumerate(zip(plan["views"], answers[:-1], strict=True)):
            file = folder / f"{i:02}.png"
            result = answer["result"]
            report = inspect_frame(file, shot["width"], result)
            if answer.get("sha256", report["sha256"]) != report["sha256"]:
                raise ValueError(f"Changed image {file}")
            buffer = io.BytesIO()
            with Image.open(file) as im:
                im.thumbnail((1280, 720))
                im.convert("RGB").save(buffer, format="JPEG", quality=90)
            src = base64.b64encode(buffer.getvalue()).decode("ascii")
            key = escape(file.relative_to(directory).as_posix(), quote=True)
            label = escape(shot.get("label", file.stem))
            note = escape(" · ".join(report["flags"]))
            light = f"{int(result['hour']):02d}:00" if plan["sun"] else "Zone lighting"
            link = f'<a href="{quote(key)}">Original PNG ↗</a>' if originals else ""
            cards.append(f"""<article>
<button class="photo" aria-label="Enlarge {title} — {label}"><img alt="{title} — {label}"
 src="data:image/jpeg;base64,{src}"></button>
<label><input type="radio" name="{escape(folder.name)}" value="{key}"> {label}</label>
<footer>{light} · {float(shot["fov"]):g}° &nbsp; {link}</footer><small>{note}</small></article>""")
        sections.append(f"<section><h2>{title}</h2><div>{''.join(cards)}</div></section>")
    if not sections:
        raise ValueError("No capture plans found")
    return _HEADER + "".join(sections) + _FOOTER


_HEADER = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Erenshor · Landscape review</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;background:#191a1c;color:#f4efe6;font:16px/1.45 system-ui;
max-width:1520px;padding:2vw 4vw 5vw}h1,h2{font:normal 2.4em Georgia;margin:.6em 0 .25em}
h2{font-size:1.55em;border-bottom:1px solid #7d693f;padding-bottom:.3em;margin:1.1em 0 .6em}
p,footer{color:#c6c6c2}button,a,small{color:#ffdc86}button{cursor:pointer;background:#272729;
border:1px solid #917745;padding:.5em .9em;font:inherit}nav{display:flex;align-items:center;gap:1em;
flex-wrap:wrap;position:sticky;top:0;padding:10px 0;background:#191a1c;z-index:1}
section div{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));gap:18px}
article{background:#242527;padding-bottom:10px}label,footer,small{display:block;padding:3px 12px}
label{cursor:pointer;margin-top:6px}input{accent-color:#ffc752}footer{font-size:.87em}
article:has(input:checked){outline:2px solid #e1bc68}.photo{display:block;width:100%;padding:0;border:0;
cursor:zoom-in}img{display:block;width:100%}.crop .photo img{width:112px;height:56px;object-fit:cover;margin:auto}
.crop .photo{padding:10px 0}dialog{background:#141415;color:white;max-width:96vw;
border:1px solid #917745;padding:8px}dialog img{max-height:80vh;object-fit:contain}
dialog::backdrop{background:#000d}dialog button{float:right}
</style><h1>Erenshor · Landscape review</h1>
<p>Click an image to enlarge it. Select one frame per zone and save your picks before closing.</p>
<nav><button id="crop">Explorer crops</button><button id="save">Save picks</button><output></output></nav>"""
_FOOTER = """<dialog><img alt=""><button>Close</button><p></p></dialog>
<script>
const dialog=document.querySelector('dialog'), picks=()=>Array.from(document.querySelectorAll('input:checked'));
for(const b of document.querySelectorAll('.photo')) b.onclick=()=>{
 const img=b.querySelector('img'); dialog.querySelector('img').src=img.src;
 dialog.querySelector('p').textContent=img.alt; dialog.showModal();
};
dialog.onclick=()=>dialog.close();
document.querySelector('#crop').onclick=e=>{
 e.currentTarget.textContent=document.body.classList.toggle('crop')?'Full frames':'Explorer crops';
};
document.onchange=()=>document.querySelector('output').textContent=picks().length+' selected';
document.querySelector('#save').onclick=()=>{
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([JSON.stringify(picks().map(i=>i.value),null,2)],{type:'application/json'}));
 a.download='zone-picks.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
</script></html>"""
