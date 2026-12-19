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


def review(
    directory: Path, *, originals: bool = True, picks: Path | None = None, comparisons: Path | None = None
) -> str:
    """Embed small previews so the page can also be shared independently of the PNGs."""
    sections = []
    seed = json.loads(picks.read_text(encoding="utf-8")) if picks else []
    paths = set()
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
            paths.add(file.relative_to(directory).as_posix())
            key = escape(file.relative_to(directory).as_posix(), quote=True)
            label = escape(shot.get("label", file.stem))
            note = escape(" · ".join(report["flags"]))
            light = f"{int(result['hour']):02d}:00" if plan["sun"] else "Zone lighting"
            link = f'<a href="{quote(key)}">Original PNG ↗</a>' if originals else ""
            cards.append(f"""<article data-path="{key}" data-hash="{report["sha256"]}">
<button class="photo" aria-label="Enlarge {title} — {label}"><img alt="{title} — {label}"
 src="data:image/jpeg;base64,{src}"></button>
<header><b>{label}</b><select aria-label="Role for {label}">
<option>Undecided</option><option>Primary</option><option>Additional</option>
<option>Reshoot</option><option>Reject</option></select></header>
<footer>{light} · {float(shot["fov"]):g}° &nbsp; {link}</footer><small>{note}</small>
<details><summary>Caption &amp; crop</summary>
<label>Landmark<input class="place"></label><label>Caption<textarea rows="2"></textarea></label>
<label>Review notes<input class="notes"></label>
<canvas width="448" height="224"></canvas>
<label>Zoom<input type="range" min="100" max="300" value="100"></label>
<label>Horizontal<input type="range" value="50"></label>
<label>Vertical<input type="range" value="50"></label>
<button class="reset">Reset crop</button> <button class="download">Save crop</button>
</details></article>""")
        reference = ""
        if comparisons:
            source = comparisons / (folder.name + ".jpg")
            if source.is_file():
                buffer = io.BytesIO()
                with Image.open(source) as image:
                    image.thumbnail((800, 600))
                    image.convert("RGB").save(buffer, format="JPEG", quality=90)
                data = base64.b64encode(buffer.getvalue()).decode("ascii")
                reference = f"""<aside hidden><figure><img alt="Existing {title}" src="data:image/jpeg;base64,{data}">
<figcaption>Current reference</figcaption></figure><figure><img alt="Primary for {title}">
<figcaption>Primary</figcaption></figure></aside>"""
        sections.append(f"<section><h2>{title}</h2>{reference}<div>{''.join(cards)}</div></section>")
    if isinstance(seed, list) and not set(seed).issubset(paths):
        raise ValueError("Some legacy picks are missing from this batch")
    if not sections:
        raise ValueError("No capture plans found")
    return _HEADER + "".join(sections) + _FOOTER.replace("SEED_DATA", json.dumps(seed).replace("<", r"\u003c"))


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
article[data-role=Primary]{outline:2px solid #e1bc68}
article[data-role=Additional]{outline:2px solid #77c4a4}
article[data-role=Reshoot]{outline:2px dashed #e2956c}
.thumbnails .photo{width:132px;margin:12px auto}
#size[aria-pressed=true]{background:#ffdc86;color:#241e11}
.photo{display:block;width:100%;padding:0;border:0;cursor:zoom-in}
img{display:block;width:100%}dialog{background:#141415;color:white;max-width:96vw;
border:1px solid #917745;padding:8px}dialog img{max-height:80vh;object-fit:contain}
dialog::backdrop{background:#000d}dialog button{float:right}
header,aside{display:flex;align-items:center;justify-content:space-between;gap:8px}
header{padding:10px 12px 0;flex-wrap:wrap}details{margin:8px 12px}
summary{cursor:pointer;color:#ffdc86}details label{padding:0;font-size:.9em;color:#decfb7}
select,input,textarea{font:inherit;background:#171819;color:white;padding:5px;border:1px solid #756548}
input,textarea,canvas{display:block;width:100%;margin:5px 0;box-sizing:border-box}
canvas{max-width:320px;margin:12px auto}figure{margin:0;width:49%;text-align:center;color:#e3c682}
figure img{height:min(22vw,300px);object-fit:contain;background:#121314;margin-bottom:6px}
aside{margin-bottom:18px}aside[hidden]{display:none}section div{align-items:start}
@media(max-width:680px){nav{position:static;font-size:.9em}body{padding:12px}}
</style><h1>Erenshor · Landscape review</h1>
<p>Choose one primary per zone and keep as many additional shots as you like. Save a JSON copy to carry your edits
to another browser or batch. Nothing is published.</p>
<nav><button id="size" aria-pressed="false">Wiki thumbnail size</button>
<button id="compare">Compare references</button><button id="load">Import picks</button>
<input hidden style="display:none" type="file" accept=".json"><button id="save">Save picks</button>
<output aria-live="polite"></output></nav>"""
_FOOTER = """<dialog><img alt=""><button>Close</button><p></p></dialog>
<script>
const $=q=>document.querySelector(q),dialog=$('dialog'),statusLine=$('output');
$('#size').onclick=e=>e.currentTarget.setAttribute('aria-pressed',String(document.body.classList.toggle('thumbnails')));
const cards=[...document.querySelectorAll('article')],fields=['select','.place','textarea','.notes'];
const id=c=>c.dataset.path.split('/')[0]+'-'+c.dataset.hash;
const sliders=c=>[...c.querySelectorAll('[type=range]')];
const section=c=>c.closest('section');
function crop(c){
 const [zoom,x,y]=sliders(c).map(i=>i.value/100),im=c.querySelector('img'),canvas=c.querySelector('canvas');
 if(!im.naturalWidth)return;
 const w=im.naturalWidth/zoom,h=w/2;
 canvas.getContext('2d').drawImage(im,(im.naturalWidth-w)*x,(im.naturalHeight-h)*y,w,h,0,0,448,224);
}
function record(c){
 const [role,landmark,caption,notes]=fields.map(q=>c.querySelector(q).value);
 return {path:c.dataset.path,role,landmark,caption,notes,crop:sliders(c).map(i=>Number(i.value))};
}
function snapshot(){return {version:2,frames:Object.fromEntries(cards.map(c=>[id(c),record(c)]))};}
function update(){
 for(const c of cards)c.dataset.role=c.querySelector('select').value;
 for(const s of document.querySelectorAll('section')){
  const primary=s.querySelector('[data-role=Primary] img'),ref=s.querySelector('aside figure:last-child img');
  if(ref){ref.hidden=!primary;if(primary)ref.src=primary.src;}
 }
 statusLine.textContent=document.querySelectorAll('[data-role=Primary]').length+' primary · '+
 document.querySelectorAll('[data-role=Additional]').length+' additional';
}
function restore(data){
 const legacy=Array.isArray(data);
 if(!legacy&&!(data?.version===2&&data.frames))throw Error('Unknown file format');
 const matches=cards.filter(c=>legacy?data.includes(c.dataset.path):Object.hasOwn(data.frames,id(c)));
 const primaries=new Set();
 if(!matches.length)return 0;
 for(const c of matches){
  const r=legacy?{role:'Primary'}:data.frames[id(c)];
  if(![...c.querySelector('select').options].some(o=>o.value===r.role))throw Error('Invalid role');
  if(r.role==='Primary'){
   if(primaries.has(section(c)))throw Error('Multiple primaries in a zone');
   primaries.add(section(c));
  }
  if(!legacy&&(!Array.isArray(r.crop)||r.crop.length!==3||!r.crop.every(Number.isFinite)))throw Error('Invalid crop');
 }
 for(const s of primaries)for(const el of s.querySelectorAll('select'))if(el.value==='Primary')el.value='Additional';
 for(const c of matches){
  if(legacy)c.querySelector('select').value='Primary';
  else{
   const r=data.frames[id(c)];
   fields.forEach((q,i)=>c.querySelector(q).value=[r.role,r.landmark,r.caption,r.notes][i]||'');
   sliders(c).forEach((el,i)=>el.value=r.crop[i]);crop(c);
  }
 }
 return matches.length;
}
const storageKey='erenshor-review-v2/'+cards.map(id).join('/');
function saveLocal(){
 update();
 try{localStorage.setItem(storageKey,JSON.stringify(snapshot()));}
 catch{statusLine.textContent+=' · Use Save picks to keep edits';}
}
restore(SEED_DATA);
try{const saved=localStorage.getItem(storageKey);if(saved)restore(JSON.parse(saved));}catch{}
update();
function download(blob,name){
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;
 a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
for(const c of cards){
 const img=c.querySelector('img');
 img.onload=()=>crop(c);crop(c);
 c.querySelector('.photo').onclick=()=>{
  dialog.querySelector('img').src=img.src;dialog.querySelector('p').textContent=img.alt;dialog.showModal();
 };
 c.oninput=e=>{
  if(e.target.tagName==='SELECT'&&e.target.value==='Primary')
   for(const el of section(c).querySelectorAll('select'))
    if(el!==e.target&&el.value==='Primary')el.value='Additional';
  if(e.target.type==='range')crop(c);
  saveLocal();
 };
 c.querySelector('.reset').onclick=()=>{sliders(c).forEach(el=>el.value=el.defaultValue);crop(c);saveLocal();};
 c.querySelector('.download').onclick=()=>c.querySelector('canvas').toBlob(blob=>
  download(blob,c.dataset.path.replace('/','-').replace('.png','-crop.png')));
}
dialog.onclick=()=>dialog.close();
const refs=[...document.querySelectorAll('aside')];
$('#compare').hidden=!refs.length;
$('#compare').onclick=e=>{
 refs.forEach(a=>a.hidden=!a.hidden);
 e.target.textContent=refs[0].hidden?'Compare references':'Hide references';
};
$('#save').onclick=()=>download(
 new Blob([JSON.stringify(snapshot(),null,2)],{type:'application/json'}),'zone-review.json');
const file=$('input[type=file]');
$('#load').onclick=()=>file.click();
file.onchange=async()=>{
 if(!file.files.length)return;
 try{
  const data=JSON.parse(await file.files[0].text()),count=restore(data);
  saveLocal();statusLine.textContent+=' · '+count+' matched';
 }catch(e){statusLine.textContent=e.message;}
 file.value='';
};
</script></html>"""
