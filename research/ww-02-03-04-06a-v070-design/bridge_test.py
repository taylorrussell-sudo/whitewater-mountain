"""Read pinned host files using git show. No HA instance, real account or configuration."""
import base64
import hashlib
import os
import runpy
import subprocess
import sys
import unittest
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
from mountain_service import api

PIN="26b28ce79e1b7cca13f111d70fb0087e71b11009"
INFRA=Path(os.environ.get("INFRA",ROOT.parent/"infra"))
C="custom_components/russell_wall_whitewater/"
def source(path):
    return subprocess.check_output(["git","-C",str(INFRA),"show",PIN+":wall/whitewater-access/"+path]).decode()
view={}
exec(compile(source(C+"view.py"),"pinned_view","exec"),view)
bridge=source(C+"bridge.js")
script=api.LIVE_SCRIPT.read_bytes()
def page(enabled):
    class Handler:
        path="/"
        server=type("Config",(),dict(whitewater_webcams=enabled))
        def send_content(self,status,body,mime):
            self.body=body
    h=Handler()
    api.Handler.dashboard_route(h)
    return h.body

class Compatibility(unittest.TestCase):
    def test_served_variants(self):
        for enabled in (False,True):
            html=view["compile_view"](page(enabled),script,bridge)
            self.assertEqual(html.count("@@MOUNTAIN_SESSION@@"),1)
            self.assertIn("default-src 'none'",html)
            self.assertEqual(html.count("'sha256-"),5)
            self.assertEqual("connect-src https://webcams." in html,enabled)
            print("webcams",enabled,hashlib.sha256(page(enabled)).hexdigest())
        print("script",hashlib.sha256(script).hexdigest())
    def test_mutations(self):
        for html,js in [(page(True)+b" ",script),(page(False),script+b" "),(HERE.joinpath("index.html").read_bytes(),script)]:
            with self.assertRaises(ValueError):view["compile_view"](html,js,bridge)
        for text in ("","twotwo"):
            with self.assertRaises(ValueError):view["once"](text,"two","x")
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
            p.add_script_tag(content=source("frontend/russell-wall-whitewater.js"))
            media=base64.b64encode((ROOT/"mountain_service/camera_fixtures/road.webp").read_bytes()).decode()
            results={"view":view["compile_view"](page(False),script,bridge),
                     "image":{"mime":"image/webp","data":media}}
            for op,path in [("weather","weather"),("refresh_status","refresh")]:
                results[op]={"status":200,"body":p.request.get(origin+"/v1/"+path).json()}
            p.evaluate("""results=>{
              window.ops=[];window.http=[]
              const card=document.createElement('russell-wall-whitewater')
              card.setConfig({})
              card.hass={connection:{connected:true,addEventListener(){},removeEventListener(){}},
                user:{id:'fixture'},async callWS({operation}){ops.push(operation);return results[operation]},
                async fetchWithAuth(path,opts){http.push([path,opts.cache,opts.redirect]);return {status:403}}}
              document.querySelector('#slot').appendChild(card)
            }""",results)
            frame=p.frame_locator("iframe")
            expect(p.locator("iframe")).to_have_attribute("sandbox","allow-scripts")
            expect(frame.locator("#reported-snow")).to_contain_text("22")
            frame.locator('[data-tab="forecast"]').click()
            p.evaluate("window.dispatchEvent(new PageTransitionEvent('pagehide'))")
            expect(p.locator("iframe")).to_have_count(0)
            p.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow'))")
            expect(frame.locator('[data-tab="forecast"]')).to_have_attribute("aria-current","page")
            expect(frame.locator("#reported-snow")).to_contain_text("22")
            frame.locator('[data-tab="avalanche"]').click()
            expect(p.get_by_text("Whitewater access denied")).to_be_visible()
            expect(p.locator("iframe")).to_have_count(0)
            ops,http=p.evaluate("[ops,http]")
            self.assertEqual(ops.count("view"),2)
            self.assertEqual(ops.count("weather"),2)
            self.assertFalse({"refresh","bulletin","sherpa"} & set(ops))
            self.assertEqual(http,[["/api/russell_wall_whitewater/guidance/bulletin","no-store","error"]])
            self.assertEqual(blocked,[])
            b.close()

if __name__=="__main__":unittest.main(verbosity=2)
