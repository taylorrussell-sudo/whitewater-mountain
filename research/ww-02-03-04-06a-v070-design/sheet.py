"""Lay out already rendered synthetic screenshots in Chromium. WW-01 base pinned."""
import os
import subprocess
from playwright.sync_api import sync_playwright
from qualify import ROOT,shots

pin="4d4952699ac187d15762af626ab6fa6a48adcadb"
baseline=subprocess.check_output(["git","-C",str(ROOT),"show",pin+":research/ww-01-comprehensive-audit/1920-dark.jpg"])
tiles=[("baseline","01   /   v0.6.0     ·     Baseline with dock"),("framed","02   /   v0.7.0     ·     Powder supported"),
       ("overnight","03   /   Snow already falling"),("split","04   /   Major potential     ·     Models split"),
       ("contrast","05   /   Multiple levels     ·     Site contrast"),("timeline","06   /   Next 48 hours"),
       ("forecast","07   /   Model agreement"),("camera","08   /   External time-lapse controls")]
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"))
    p=b.new_page(viewport=dict(width=1600,height=980))
    p.route("**/*",lambda r:r.fulfill(content_type="image/jpeg",body=baseline if r.request.url.endswith("/baseline.jpg")
              else (shots/r.request.url.split("/")[-1]).read_bytes()))
    p.set_content("""<style>
    body{background:#0d1b28;color:#edf5fc;margin:38px;font:21px system-ui}
    h1{letter-spacing:-2px;margin-bottom:4px}span{color:#88d8ff}
    main{display:grid;grid-template-columns:1fr 1fr;gap:24px}
    img{width:100%;display:block;margin-top:10px;border:1px solid #344d66;border-radius:9px}
    </style><h1>Whitewater Mountain <span> /  v0.7.0</span></h1>
    <p>Opening decisions, atmospheric evidence and camera controls    ·    Synthetic review</p>
    <main>"""+"".join(f'<div>{label}<img src="http://sheet.test/{key}.jpg"></div>' for key,label in tiles)+"</main>")
    p.evaluate("Promise.all([...document.images].map(i=>i.decode()))")
    p.screenshot(path=shots/"index.jpg",quality=92,full_page=True)
    b.close()
