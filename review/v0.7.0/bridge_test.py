"""Offline dual-pair qualification using the reviewed host, never an HA session."""
import base64
import json
import os
import re
import runpy
import subprocess
import unittest
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from renderer import HERE, ROOT, digest, manifest, native, page, script
from mountain_service.store import iso

PIN = "26b28ce79e1b7cca13f111d70fb0087e71b11009"
MERGE = "43c3968936ccac07d2bf2dd115a072e774f52126"
SUPERSEDED = "4b34f101f9145e280086e2529d0859b07ddcc6f1"
BASE = "d114cfc567e660edf4edf35c2a7982280dad5a2c"
INFRA = Path(os.environ.get("INFRA", ROOT.parent/"infra"))
C = "custom_components/russell_wall_whitewater/"
pinned = json.loads((HERE / "manifest.json").read_text())
fixture = (HERE / "authenticated.js.txt").read_bytes().removesuffix(b"\n")


def source(path):
    return subprocess.check_output(["git", "-C", str(INFRA), "show",
        PIN+":wall/whitewater-access/"+path]).decode()


def original(path, revision=BASE):
    return subprocess.check_output(["git", "-C", str(ROOT), "show", revision+":"+path])


view = {}
compiler = source(C+"view.py")
exec(compile(compiler, "pinned_view", "exec"), view)
bridge = source(C+"bridge.js")
# Exercise the unchanged host HTML transformations and CSP assembly. This fixture
# does not patch the host. It calls the pinned suffix after the verified JS swap.
suffix = compiler[compiler.index("    page = once("):]
finish = dict(view)
exec(compile("def finish(page, js, webcams, bridge):\n"+suffix, "pinned_html", "exec"), finish)


def dual(raw, js):
    if digest(raw) in view["PAGES"]:
        return view["compile_view"](raw, js, bridge)
    flags = {pinned["html_off"]: False, pinned["html_on"]: True}
    if (digest(raw) not in flags or digest(js) != pinned["dashboard_js"]
            or digest(native) != pinned["native_block"] or digest(fixture) != pinned["fixture_block"]):
        raise ValueError("Unapproved renderer")
    authenticated = view["once"](js.decode(), native.decode(), fixture.decode())
    if "fetch(" in authenticated:
        raise ValueError("Unexpected native request")
    html = raw.decode()
    for store, count in [("localStorage", 2), ("sessionStorage", 1)]:
        for op in ["getItem", "setItem"]:
            if html.count(store+"."+op+"(") != count:
                raise ValueError("Preference inventory")
    return finish["finish"](html, authenticated, flags[digest(raw)], bridge)


def old_page(enabled, revision=BASE):
    tag = b"<body data-live data-whitewater-webcams>" if enabled else b"<body data-live>"
    return original("index.html", revision).replace(b"<body>", tag, 1).replace(
        b"</body>", b'<script src="/dashboard.js"></script></body>', 1)


def reference():
    """No session substitution. Pin fixture outputs and independent CSP digests."""
    trees = [subprocess.check_output(["git", "-C", INFRA, "rev-parse",
             rev+":wall/whitewater-access"]).decode().strip() for rev in (PIN, MERGE)]
    assert trees[0] == trees[1] == "cd697683c08ee53267ab598043a79cec13cf138a"
    paths = [C+"view.py", C+"bridge.js", C+"__init__.py", "frontend/russell-wall-whitewater.js"]
    outputs = {}
    for enabled, flag in [(False, "off"), (True, "on")]:
        for version, raw, js in [("0.6.0", old_page(enabled), original("mountain_service/dashboard.js")),
                                 ("0.7.0", page(enabled), script)]:
            compiled = dual(raw, js)
            scripts = re.findall(r"<script>(.*?)</script>", compiled, re.S)
            hashes = [base64.b64encode(bytes.fromhex(digest(item.encode()))).decode() for item in scripts]
            assert len(hashes) == 5 and hashes == re.findall("'sha256-([^']+)'", compiled)
            assert compiled.count("@@MOUNTAIN_SESSION@@") == 1
            outputs[version+"_"+flag] = {
                "pre_session_sha256": digest(compiled.encode()), "script_sha256_base64": hashes,
            }
    return {
        "host_review": PIN, "host_merge": MERGE, "access_tree": trees[0],
        "host_sha256": {path: digest(source(path).encode()) for path in paths},
        "adapter_file_sha256_including_lf": digest((HERE/"authenticated.js.txt").read_bytes()),
        "authenticated_js_sha256_before_tab_restore": digest(script.replace(native, fixture)),
        "fixture_templates": outputs,
    }


class Compatibility(unittest.TestCase):
    def test_served_variants(self):
        self.assertEqual(manifest, pinned)
        for enabled in (False, True):
            with self.assertRaises(ValueError):
                view["compile_view"](page(enabled), script, bridge)
            html = dual(page(enabled), script)
            self.assertEqual(html.count("@@MOUNTAIN_SESSION@@"), 1)
            self.assertIn("default-src 'none'", html)
            self.assertEqual(html.count("'sha256-"), 5)
            self.assertEqual("connect-src https://webcams." in html, enabled)
            self.assertNotIn("localStorage.", html)
            self.assertNotIn("sessionStorage.", html)

    def test_old_pairs_and_mixed_versions(self):
        old_js = original("mountain_service/dashboard.js")
        for enabled in (False, True):
            html = old_page(enabled)
            self.assertEqual(dual(html, old_js), view["compile_view"](html, old_js, bridge))
            for mixed in [(html, script), (page(enabled), old_js)]:
                with self.assertRaises(ValueError):
                    dual(*mixed)

    def test_host_identity_and_session_free_templates(self):
        self.assertEqual(reference(), json.loads((HERE/"host-reference.json").read_text()))

    def test_superseded_candidate_and_crossed_inputs_are_denied(self):
        obsolete = original("mountain_service/dashboard.js", SUPERSEDED)
        for enabled in (False, True):
            html = old_page(enabled, SUPERSEDED)
            for pair in [(html, obsolete), (html, script), (page(enabled), obsolete)]:
                with self.assertRaises(ValueError):
                    dual(*pair)
                with self.assertRaises(ValueError):
                    view["compile_view"](*pair, bridge)

    def test_mutations(self):
        for enabled in (False, True):
            for raw, js in [(page(enabled), script), (old_page(enabled), original("mountain_service/dashboard.js"))]:
                for pair in [(raw+b" ", js), (raw, js+b" "), (raw[:-1], js), (raw, js[:-1])]:
                    with self.assertRaises(ValueError):
                        dual(*pair)
        for js in [script+native, script.replace(native, b""), script.replace(native, fixture)]:
            with self.assertRaises(ValueError):
                dual(page(False), js)
        for text in ("", "twotwo"):
            with self.assertRaises(ValueError):
                view["once"](text, "two", "x")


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
            results={"view":dual(page(False),script),
                     "image":{"mime":"image/webp","data":media}}
            for op,path in [("weather","weather"),("refresh_status","refresh")]:
                results[op]={"status":200,"body":p.request.get(origin+"/v1/"+path).json()}
            results["weather"]["body"] = runpy.run_path(str(HERE/"capture.py"))["fixture"](
                results["weather"]["body"], "previous")
            now = 1795690800
            chart = HERE.parent/"v0.6.0/sherpa-synthetic.png"
            results["bulletin"] = {"status":"unavailable"}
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
                for key in ("bulletin", "sherpa", str(now)+".png", "sherpa")])
            self.assertEqual(blocked,[])
            b.close()

if __name__=="__main__":unittest.main(verbosity=2)
