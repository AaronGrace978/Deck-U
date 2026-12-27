"""Test the Deck viewport, gamepad processing and pairing on a loopback host."""
import pathlib
import shutil
import subprocess
import sys

from playwright.sync_api import sync_playwright

server = subprocess.Popen([sys.executable, '-c', """
import host, asyncio, io
from PIL import Image
from websockets.asyncio.server import serve

buf = io.BytesIO()
Image.new('RGB', (800,500), 'blue').save(buf, 'JPEG')
host.capture = lambda monitor: buf.getvalue()

async def run():
    demo = host.Host(demo=True)
    async with serve(demo.connect, '127.0.0.1', 8765, origins=['null']):
        print(demo.key, flush=True)
        await asyncio.Future()

asyncio.run(run())
"""], stdout=subprocess.PIPE)

try:
    key = server.stdout.readline().decode().strip()
    assert key
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=shutil.which('chromium'))
        page = browser.new_page(viewport={'width': 1280, 'height': 800}, has_touch=True)
        page.set_default_timeout(4000)
        errors = []
        page.on('pageerror', lambda e: errors.append(e))
        page.evaluate("""() => {
            window.padMock = {
                mapping: 'standard', axes: [.06,0,0,.55],
                buttons: Array.from({length:16},()=>({value:0}))
            }
            navigator.getGamepads = () => [padMock]
            const send = WebSocket.prototype.send
            WebSocket.prototype.send = function(msg){
                if (msg.startsWith('[')) window.state = JSON.parse(msg)
                send.call(this,msg)
            }
        }""")
        page.set_content(pathlib.Path('Deck-U.html').read_text(encoding='utf-8'))
        page.tap('#test')
        page.evaluate("padMock.buttons[6].value=.45")
        page.wait_for_function("document.querySelector('#lt').value===.45")
        page.fill('#dead', '10')
        page.locator('#bindings select').last.select_option('3')
        assert page.evaluate("controls.scrollHeight <= controls.clientHeight")
        page.tap('#done')
        page.fill('#ip', '127.0.0.1')
        page.fill('#code', key)
        page.tap('#pair')
        page.wait_for_selector('#pad')
        page.wait_for_function("window.state && state[1][6]===.45")
        axes = page.evaluate("state[0]")
        assert axes[:3] == [0, 0, 0] and abs(axes[3]-.5) < 1e-6
        page.tap('#test')
        page.wait_for_function("state[1].every(v=>v===0) && state[0].every(v=>v===0)")
        page.evaluate("padMock.buttons[6].value=0")
        page.tap('#done')
        last = page.locator('footer button').last
        assert last.inner_text() == 'Y'
        last.hover()
        page.mouse.down()
        page.wait_for_function("activity.textContent==='Y' && state[1][3]===1")
        page.mouse.up()
        page.wait_for_function("state[1][3]===0")
        page.tap('text=Live view')
        page.wait_for_function("document.querySelector('img').naturalWidth===800")
        page.tap('img')
        assert page.eval_on_selector('img', 'e=>e.style.transform') == 'scale(3)'
        page.get_by_role('button', name='Controller', exact=True).tap()
        page.wait_for_function("state[2]==='pad'")
        assert page.evaluate("document.body.scrollWidth===1280 && document.body.scrollHeight===800")
        page.tap('#leave')
        page.wait_for_selector('form')
        assert not errors, errors
        print("Deck UI smoke test passed")
finally:
    server.terminate()
    server.wait()
