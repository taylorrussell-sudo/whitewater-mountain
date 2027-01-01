"""Offline contract test. Point ACCESS at the unmodified v0.3.1 access subtree."""
import base64
import json
import os
import runpy
import subprocess
import sys
import unittest
from pathlib import Path

here = Path(__file__).resolve().parent
previous = here.parent / "v0.7.0"
sys.path.insert(0, str(previous))
from renderer import ROOT, digest, manifest, page, script
from playwright.sync_api import expect, sync_playwright
from mountain_service.store import iso

access = Path(os.environ["ACCESS"])
component = access / "custom_components/russell_wall_whitewater"
assert digest((component/"view.py").read_bytes()) == "994bda539970c8aff5923b9fc74b04653e7a52d88d366bfa3085e319a54ab6d4"
bridge = (component/"bridge.js").read_text()
card = (access/"frontend/russell-wall-whitewater.js").read_text()
assert digest(bridge.encode()) == "375891be96d57e726c0c273e4c98c7dd27169915d42bed26b104c579687645e4"
assert digest(card.encode()) == "54662b7d35a2e18126e2a3cafe29842f175707f3739ed3b2487170ac8da7f8d8"
pins = json.loads((here/"manifest.json").read_text())
assert pins == manifest
templates = json.loads((here/"templates.json").read_text())
installed = runpy.run_path(str(component/"view.py"))
lab = runpy.run_path(str(component/"view.py"))
for key, expected in templates.items():
    lab["RENDERERS"][pins[key], pins["dashboard_js"]] = (lab["adapt_07"], key == "html_on", expected)


def compiled(raw, js):
    return lab["compile_view"](raw, js, bridge)


def original(path):
    return subprocess.check_output(["git", "-C", ROOT, "show", "8372fae4fe0b5f3dc18926e482027d709ab70fa0:"+path])


class Host(unittest.TestCase):
    def test_pairs(self):
        old_js = original("mountain_service/dashboard.js")
        for enabled in (False, True):
            tag = b"<body data-live data-whitewater-webcams>" if enabled else b"<body data-live>"
            old = original("index.html").replace(b"<body>", tag, 1).replace(
                b"</body>", b'<script src="/dashboard.js"></script></body>', 1)
            self.assertEqual(compiled(old, old_js), installed["compile_view"](old, old_js, bridge))
            raw = page(enabled)
            with self.assertRaisesRegex(ValueError, "Unsupported Mountain release"):
                installed["compile_view"](raw, script, bridge)
            template = compiled(raw, script)
            self.assertEqual(template.count("'sha256-"), 5)
            self.assertEqual(template.count("@@MOUNTAIN_SESSION@@"), 1)
            for pair in [(old, script), (raw, old_js), (raw+b" ", script), (raw, script[:-1])]:
                with self.assertRaises(ValueError):
                    compiled(*pair)
            with self.assertRaises(ValueError):
                lab["compile_view"](raw, script, bridge+" ")

    def test_card(self):
        cap=runpy.run_path(str(ROOT/"review/v0.6.0/capture.py"))
        with sync_playwright() as pw,cap["wall_preview"]("fresh",0,0,whitewater_webcams=False) as hosts:
            origin=cap["loopback_origin"](hosts[0])
            b=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"))
            p=b.new_page(viewport={"width":390,"height":844})
            p.set_default_timeout(6500)
            blocked=[]
            def local(r):
                if r.request.url=="http://wall.test/":
                    r.fulfill(content_type="text/html",body='<body style="margin:0"><div id="slot"></div>')
                else:
                    blocked.append(r.request.url)
                    r.abort()
            p.route("**/*",local)
            p.goto("http://wall.test")
            p.add_script_tag(content=card)
            media=base64.b64encode((ROOT/"mountain_service/camera_fixtures/road.webp").read_bytes()).decode()
            results={"view":compiled(page(False),script),
                     "image":{"mime":"image/webp","data":media}}
            for op,path in [("weather","weather"),("refresh_status","refresh")]:
                results[op]={"status":200,"body":p.request.get(origin+"/v1/"+path).json()}
            results["weather"]["body"] = runpy.run_path(str(previous/"capture.py"))["fixture"](
                results["weather"]["body"], "previous")
            results["weather"]["body"]["automatic_bulletin"] = True
            now = 1795690800
            chart = previous.parent/"v0.6.0/sherpa-synthetic.png"
            from mountain_service.tests.test_backcountry import bulletin_fixture
            from mountain_service.backcountry import bulletin_view
            results["bulletin"] = dict(status="available",checking=False,as_of=iso(now),
                cache_until=iso(now+7200), next_check_at=iso(now+7200),
                data=bulletin_view(bulletin_fixture(now)))
            results["sherpa"] = {
                "as_of": iso(now), "cache_until": iso(now+1800),
                "data": {"cycle_at": iso(now), "file_updated_at": iso(now),
                         "image": f"/v1/backcountry/sherpa/{now}.png"}}
            for product in ("sherpa", "bulletin"):
                results[product] = {"status": 200, "body": results[product]}
            results[str(now)+".png"] = {
                "mime": "image/png", "data": base64.b64encode(chart.read_bytes()).decode()}
            p.evaluate("""results=>{
              window.ops=[];window.http=[]
              const card=document.createElement('russell-wall-whitewater')
              card.setConfig({})
              card.hass={connection:{connected:true,addEventListener(){},removeEventListener(){}},
                user:{id:'fixture'},async callWS({operation}){ops.push(operation);return results[operation]},
                async fetchWithAuth(path,opts){http.push([path,opts.cache,opts.redirect]);if (window.denied) return {status:403};
                    return {ok:true, status:200, json:async()=>results[path.split('/').at(-1)]}}}
              document.querySelector('#slot').appendChild(card)
            }""",results)
            frame=p.frame_locator("iframe")
            expect(p.locator("iframe")).to_have_attribute("sandbox","allow-scripts")
            expect(frame.locator("#reported-snow")).to_contain_text("22")
            expect(frame.locator("#report-tier")).to_have_text("Previous report · Fri Jan 15")
            expect(frame.locator("#opportunity-headline")).to_have_text("Powder day")
            expect(frame.locator("#regional-copy")).to_contain_text("Fictional flurries")
            frame.locator('[data-tab="forecast"]').click()
            p.evaluate("window.dispatchEvent(new PageTransitionEvent('pagehide'))")
            expect(p.locator("iframe")).to_have_count(0)
            p.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow'))")
            expect(frame.locator('[data-tab="forecast"]')).to_have_attribute("aria-current","page")
            expect(frame.locator("#reported-snow")).to_contain_text("22")
            expect(frame.locator("#report-tier")).to_have_text("Previous report · Fri Jan 15")
            expect(frame.locator("#opportunity-headline")).to_have_text("Powder day")
            frame.locator('[data-tab="avalanche"]').click()
            frame.locator("#sherpa-open").click()
            expect(frame.locator("#sherpa-image")).to_be_visible()
            frame.locator("#sherpa-detail [data-close-detail]").click()
            p.evaluate("window.denied=true")
            frame.locator("#sherpa-open").click()
            expect(p.get_by_text("Whitewater access denied")).to_be_visible()
            expect(p.locator("iframe")).to_have_count(0)
            ops,http=p.evaluate("[ops,http]")
            self.assertEqual(ops.count("view"),2)
            self.assertEqual(ops.count("weather"),2)
            self.assertFalse({"refresh","bulletin","sherpa"} & set(ops))
            self.assertEqual(http, [
                ["/api/russell_wall_whitewater/guidance/"+key, "no-store", "error"]
                for key in ("bulletin", "bulletin", "sherpa", str(now)+".png", "sherpa")])
            self.assertEqual(blocked,[])
            b.close()

if __name__=="__main__":unittest.main(verbosity=2)
