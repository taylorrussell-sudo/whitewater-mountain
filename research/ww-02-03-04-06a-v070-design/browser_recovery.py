"""Browser component experiments. Network fully intercepted, clock and wake events injected."""
from pathlib import Path
import os
import unittest
from playwright.sync_api import sync_playwright
from qualify import ROOT,HERE,URL

class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw=sync_playwright().start()
        cls.browser=cls.pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"))
    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
    def setUp(self):
        self.p=self.browser.new_page(has_touch=True)
        self.calls=[]
        def route(r):
            url=r.request.url
            if url.endswith('/1.png'):
                self.calls.append(url)
                if len(self.calls)==1:
                    r.fulfill(content_type="image/png",body=b"truncated")
                else:
                    r.fulfill(path=ROOT/"review/v0.6.0/sherpa-synthetic.png",headers={"Cache-Control":"no-store"})
            elif url.startswith("http://study.test/"):
                r.fulfill(path=ROOT/url.split(".test/")[1])
            else:r.abort()
        self.p.route("**/*",route)
        self.p.goto(URL)
        self.p.add_script_tag(url=URL.replace("index.html","recovery.js"))
    def tearDown(self):
        self.p.close()
    def test_image_reuse_characterization(self):
        # Chromium may reuse an already decoded same-URL image even on no-store.
        self.p.evaluate("""async()=>{
          const img=new Image()
          img.src='/1.png'
          await img.decode().catch(()=>{})
          window.keep=new Image()
          keep.src='/1.png'
          await keep.decode()
          window.again=new Image()
          again.src='/1.png'
          await again.decode()
        }""")
        print("Same src requests across three attempts",len(self.calls))
        self.assertIn(len(self.calls),(2,3))
    def test_decode(self):
        result=self.p.evaluate("""async()=>{
          let now=0
          const visible=document.createElement('div')
          const g=new Graphic(()=>now,async path=>{
            const r=await fetch(path,{cache:'no-store',redirect:'error'})
            if(!r.ok||r.headers.get('Content-Type')!=='image/png')throw Error()
            const bitmap=await createImageBitmap(await r.blob())
            const canvas=document.createElement('canvas')
            canvas.width=bitmap.width;canvas.height=bitmap.height
            canvas.getContext('2d').drawImage(bitmap,0,0)
            bitmap.close()
            return canvas
          },v=>v?visible.replaceChildren(v):visible.replaceChildren())
          const m={path:'/1.png',slot:1,modified:1,until:80000}
          await g.check(m)
          const failed=[g.state,visible.childElementCount]
          await g.check(m)
          now+=15000
          await g.check(m)
          const first=visible.firstChild
          const loaded=first.width>0
          await g.check({...m,modified:2})
          const replaced=first!==visible.firstChild
          now=100000
          await g.check(m)
          return [...failed,loaded,replaced,visible.childElementCount]
        }""")
        self.assertEqual(result,['failed',0,True,True,0])
        self.assertEqual(len(self.calls),3)
    def test_wake(self):
        self.assertEqual(self.p.evaluate("""async()=>{
          const reads=[],states=[]
          let now=0
          const r=new Reads(op=>{reads.push(op);return Promise.resolve({status:200,asOf:now})},()=>now,(_,s)=>states.push(s))
          for(const name of ['pageshow','online','focus','resume'])window.addEventListener(name,()=>r.wake())
          window.addEventListener('pagehide',()=>r.hide())
          document.addEventListener('visibilitychange',()=>document.hidden?r.hide():r.wake())
          await r.wake()
          window.dispatchEvent(new Event('pagehide'))
          now+=3600000
          for(const name of ['pageshow','online','focus','resume'])window.dispatchEvent(new Event(name))
          document.dispatchEvent(new Event('visibilitychange'))
          await r.pending
          return [reads,states]
        }"""),[['weather','weather'],['checking','ok','paused','checking','ok']])
    def test_time_vs_geometry(self):
        times=self.p.evaluate("""()=>{
          const snap=()=>[$('.air .sub').textContent,$('.mountain').innerHTML]
          const now=snap()
          move(1);redrawAir()
          const next=snap()
          key='warm';cursor=0;redrawAir()
          const warm=snap()
          return [now[0]!==next[0],now[1]===next[1],now[1]!==warm[1]]
        }""")
        self.assertEqual(times,[True,True,True])
    def test_camera_selection(self):
        p=self.p
        for i,key in enumerate(['lodge','summit','raven','glory','weatherstick']):
            p.locator(f'[data-do=cam{i}]').tap()
            p.locator('[data-do=loop]').tap()
            self.assertEqual(p.input_value("#external input"),f"https://webcams.skiwhitewater.com/webcams/time-lapse/{key}.gif")
            p.locator('[data-do=back]').tap()
            self.assertEqual(p.locator(f'[data-do=cam{i}]').get_attribute("aria-pressed"),"true")
        p.locator('[data-do=zoom]').tap()
        p.evaluate("""()=>{const img=$('#modal .photo')
          for(const [name,x] of [['touchstart',200],['touchend',90]]){
            const t=new Touch({identifier:1,target:img,clientX:x,clientY:80})
            img.dispatchEvent(new TouchEvent(name,{bubbles:true,touches:[t],changedTouches:[t]}))
          }}""")
        self.assertEqual(p.locator("#modal [data-do=loop]").count(),0)
        p.keyboard.press("Escape")
        self.assertEqual(p.locator("main [data-do=cam5]").get_attribute("aria-pressed"),"true")
if __name__=="__main__":unittest.main(verbosity=2)
