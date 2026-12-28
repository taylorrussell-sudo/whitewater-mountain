"""Headless offline review. Playwright intercepts every browser request."""
from pathlib import Path
from urllib.parse import urlparse
import os
from playwright.sync_api import sync_playwright, expect

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
URL = "http://study.test/research/" + HERE.name + "/index.html"
shots = HERE/"screens"
layout = """() => {
 const root=document.documentElement, active=document.querySelector('dialog[open]')||document;
 const tiny=[...active.querySelectorAll('button,select,input')].filter(el=>{
   const r=el.getBoundingClientRect();return r.width&&Math.min(r.width,r.height)<43.99
 }).map(el=>el.outerHTML.slice(0,70));
 const clipped=[...active.querySelectorAll('.hero,section,dialog,.row,.column,.modes,.week')].filter(el=>el.clientWidth&&el.scrollWidth>el.clientWidth+1).map(el=>el.className)
 return [root.scrollWidth-innerWidth,root.scrollHeight,tiny,clipped,document.getAnimations().length]
}"""
contrast = """() => {
 const s=getComputedStyle(document.documentElement)
 const lum=k=>s.getPropertyValue('--'+k).trim().slice(1).match(/../g).map(v=>parseInt(v,16)/255)
 .map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((a,x,i)=>a+x*[.2126,.7152,.0722][i],0)
 return ['text','muted','blue','violet','gold'].map(a=>Math.min(...['panel','bg','inner','tint'].map(b=>{
 const x=lum(a)+.05,y=lum(b)+.05;return Math.max(x/y,y/x)
 })))
}"""
def run(browser):
    errors=[]
    p=browser.new_page(reduced_motion="reduce",has_touch=True)
    p.on("pageerror",lambda e: errors.append(str(e)))
    def route(r):
        u=urlparse(r.request.url)
        path=(ROOT/u.path[1:]).resolve()
        if u.hostname=="study.test" and path.parent in (HERE,ROOT/"mountain_service/camera_fixtures"):
            r.fulfill(path=path)
        else:
            errors.append(u.hostname)
            r.abort()
    p.route("**/*",route)
    p.goto(URL)
    def tap(name,prefix=""):
        p.locator(prefix+'[data-do="'+name+'"]').first.tap()
    def save(name,full=False):
        p.mouse.move(0,0)
        p.wait_for_timeout(350)
        p.frames[-1].evaluate("Promise.all([...document.images].map(i=>i.decode()))")
        p.screenshot(path=shots/(name+".jpg"),quality=92,animations="disabled",full_page=full)
    def check(w,h,label,wall=False):
        dx,dy,tiny,clip,animation=p.evaluate(layout)
        if dx or tiny or clip or animation or (wall and dy>h):
            errors.append((w,h,label,dx,dy,tiny,clip,animation))
        return dy
    count=0
    for w,h in [(1920,1080),(1920,984),(1366,768),(390,844),(320,568)]:
        p.set_viewport_size(dict(width=w,height=h))
        for theme in ("Dark","Light"):
            p.select_option("#theme",theme)
            ratios=p.evaluate(contrast)
            assert min(ratios)>=4.5,ratios
            if w==390:print(theme,"minimum by token",*[round(v,2) for v in ratios])
            heights=[]
            for case in p.evaluate("Object.keys(scenarios)"):
                p.select_option("#scenario",case)
                heights.append(check(w,h,case,w==1920))
                count+=1
                if h==984 and ((theme=="Light" and case in ["quiet","overnight","warm","stale","single","late"]) or
                               (theme=="Dark" and case in ["powder","split","partial","layers","old","missing","watch","band","broken","gap"])):
                    save(case)
                if case=="powder" and h!=984:
                    name=f"{w}-{theme.lower()}"
                    save(name)
                    if w<=390 and theme=="Dark":save(name+"-full",True)
            print(w,h,theme,"heights",min(heights),max(heights))
            if h==984 and theme=="Light":
                p.select_option("#scenario","delay")
                tap("air")
                save("delay")
                p.keyboard.press("Escape")
            p.select_option("#scenario","split")
            tap("best")
            check(w,h,"detail")
            if h==984 and theme=="Dark":save("agreement")
            p.keyboard.press("Escape")
            expect(p.locator('[data-do="best"]')).to_be_focused()
            tap("tab1")
            check(w,h,"forecast")
            if h==984 and theme=="Light":save("forecast")
            tap("tab0")
            p.select_option("#scenario","layers")
            tap("air")
            check(w,h,"air")
            if w==390 and theme=="Light":save("air-phone")
            if h==984 and theme=="Dark":save("contrast")
            tap("mode1","dialog ")
            tap("mode2","dialog ")
            p.locator('input[type="range"]').focus()
            for _ in range(18):p.keyboard.press("ArrowRight")
            assert p.input_value('input[type="range"]')=="18"
            check(w,h,"timeline")
            if h==984 and theme=="Light":save("timeline")
            if w==390 and theme=="Dark":
                p.locator("#modal").evaluate("e=>e.scrollTop=e.scrollHeight")
                save("timeline-phone")
            p.keyboard.press("Escape")
            tap("tab2")
            tap("cam4")
            tap("zoom")
            check(w,h,"camera")
            if h==984 and theme=="Dark":save("camera")
            tap("loop","dialog ")
            assert p.input_value("#external input").endswith("/weatherstick.gif")
            if w==390 and theme=="Light":save("link")
            tap("back")
            tap("next","dialog ")
            assert p.locator("#modal [data-do=loop]").count()==0
            tap("close","dialog ")
            tap("cam0")
            for n in (3,4,0):
                tap("tab"+str(n))
                check(w,h,"tab"+str(n))
            p.evaluate("window.scrollTo(0,0)")
    p.set_viewport_size(dict(width=1920,height=1080))
    p.goto("http://study.test/research/"+HERE.name+"/frame.html")
    frame=p.frames[-1]
    assert frame.evaluate("document.documentElement.scrollHeight===innerHeight && innerHeight===984")
    assert p.locator("iframe").bounding_box()["height"]<=p.locator("aside").bounding_box()["y"]
    save("framed")
    p.set_viewport_size(dict(width=390,height=844))
    assert frame.evaluate("document.documentElement.scrollWidth===innerWidth && innerHeight===748")
    save("framed-mobile")
    print("Overview cases",count,"errors",len(errors),errors[:12])
    assert not errors
    p.close()

if __name__=="__main__":
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"))
        run(b)
