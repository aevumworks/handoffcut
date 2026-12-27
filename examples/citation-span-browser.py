"""Optional real Chrome DOM assertion for the synthetic citation fixture."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
import threading

def replay(browser):
    from playwright.sync_api import sync_playwright
    root=Path(__file__).resolve().parent.parent
    class Handler(SimpleHTTPRequestHandler):
        def do_GET(self):
            if self.path not in ("/examples/citation-span-browser.html","/examples/citation-span-fixtures.mjs","/citation-span.mjs"):
                self.send_error(404);return
            super().do_GET()
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=root))
    worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
    base="http://127.0.0.1:"+str(server.server_port)
    try:
        with sync_playwright() as p:
            with p.chromium.launch(executable_path=browser,headless=True,chromium_sandbox=True,
                                   args=["--disable-background-networking","--no-first-run"]) as chrome:
                page=chrome.new_page()
                requests=[]
                page.on("request",lambda r:requests.append(r.url))
                page.goto(base+"/examples/citation-span-browser.html")
                page.wait_for_selector('body[data-ready="true"]')
                # JSON.stringify escapes the intentionally split surrogate in the bad anchor.
                cases=json.loads(page.evaluate("""async ()=>{
                  const {citationFixtures}=await import('./citation-span-fixtures.mjs');
                  return JSON.stringify(citationFixtures.map((f,i)=>{
                    const correct=document.getElementById(f.name+'-correct');
                    const direct=document.getElementById(f.name+'-direct');
                    return {name:f.name,correct_whole_text:correct.textContent===f.text,
                      direct_whole_text:direct.textContent===f.text,
                      correct_anchor:correct.querySelector('a').textContent,
                      direct_anchor:direct.querySelector('a').textContent,
                      href_correct:correct.querySelector('a').href==='https://example.invalid/'+i,
                      href_direct:direct.querySelector('a').href==='https://example.invalid/'+i};
                  }));
                }"""))
                assert all(c["correct_whole_text"] and c["direct_whole_text"] and c["href_correct"] and c["href_direct"]
                           and c["correct_anchor"]=="沪市" for c in cases)
                assert sum(c["direct_anchor"]!="沪市" for c in cases)==3
                assert all(url.startswith(base+"/") for url in requests)
                return {"chrome":chrome.version,"cases":cases,"external_page_requests":0}
    finally:
        server.shutdown();server.server_close();worker.join(timeout=5)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--browser",required=True)
    a=p.parse_args()
    print(json.dumps(replay(a.browser),indent=2,sort_keys=True,ensure_ascii=True))
