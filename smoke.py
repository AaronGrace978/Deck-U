import subprocess,sys,pathlib
from playwright.sync_api import sync_playwright
server=subprocess.Popen([sys.executable,'-c',"""
import host, asyncio, io
from PIL import Image
buf=io.BytesIO()
Image.new('RGB',(800,500),'blue').save(buf,'JPEG')
host.capture=buf.getvalue
host.demo=True
asyncio.run(host.main())
"""],stdout=subprocess.PIPE)
try:
    key=server.stdout.readline().decode().split()[-1]
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1280,'height':800})
        page.on('pageerror',lambda e:print(e))
        page.set_content(pathlib.Path('Deck-U.html').read_text())
        page.fill('#ip','127.0.0.1')
        page.fill('#code',key)
        page.click('form button')
        page.wait_for_selector('#pad',timeout=4000)
        page.locator('footer button').last.hover()
        page.mouse.down()
        page.wait_for_function("activity.textContent==='A'",timeout=2000)
        page.mouse.up()
        page.click('text=Live view')
        page.wait_for_function("document.querySelector('img').naturalWidth===800",timeout=3000)
        page.click('img')
        assert page.eval_on_selector('img','e=>e.style.transform')=='scale(3)'
        page.click('#leave')
        page.wait_for_selector('form')
        print('Passed')
finally:
    server.terminate()
