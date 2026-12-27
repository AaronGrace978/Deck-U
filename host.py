import asyncio, json, math, secrets, socket, sys
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

demo = '--demo' in sys.argv
key = secrets.token_hex(5)
busy = False
buttons = [4096,8192,16384,32768,256,512,0,0,32,16,64,128,1,2,4,8]

def apply(pad, state):
    axes, values, mode = state
    if len(axes)!=4 or len(values)!=16 or mode not in ('pad','live','zoom'):
        raise ValueError()
    if not all(type(x) in (float,int) and math.isfinite(x) and abs(x)<=1 for x in axes+values):
        raise ValueError()
    if pad:
        pad.reset()
        for mask,v in zip(buttons,values):
            if mask and v>.5:
                pad.press_button(button=mask)
        pad.left_trigger_float(max(0.,values[6]))
        pad.right_trigger_float(max(0.,values[7]))
        pad.left_joystick_float(axes[0],-axes[1])
        pad.right_joystick_float(axes[2],-axes[3])
        pad.update()
    return mode

def capture():
    import mss
    from PIL import Image
    from io import BytesIO
    with mss.mss() as screen:
        frame=screen.grab(screen.monitors[1])
        img=Image.frombytes('RGB',frame.size,frame.bgra,'raw','BGRX')
        img.thumbnail((1280,800))
        out=BytesIO()
        img.save(out,'JPEG',quality=72)
        return out.getvalue()

async def connect(ws):
    global busy
    try:
        auth=await asyncio.wait_for(ws.recv(),5)
    except (ConnectionClosed,TimeoutError):
        return
    if busy or auth!=key:
        await ws.close(4001,'Check code or disconnect other Deck')
        return
    busy=True
    pad=None
    mode='pad'
    async def stream():
        while True:
            if mode!='pad':
                try:
                    frame=await asyncio.to_thread(capture)
                except Exception:
                    await ws.send('Capture unavailable')
                    await asyncio.sleep(2)
                    continue
                if mode!='pad':
                    await ws.send(frame)
            await asyncio.sleep(.083)
    task=None
    try:
        if not demo:
            import vgamepad
            pad=vgamepad.VX360Gamepad()
        await ws.send('Test only' if demo else 'Connected')
        task=asyncio.create_task(stream())
        while True:
            raw=await asyncio.wait_for(ws.recv(),.6)
            mode=apply(pad,json.loads(raw))
    except (ConnectionClosed,TimeoutError,ValueError,TypeError,OverflowError):
        pass
    finally:
        if task:
            task.cancel()
        busy=False
        if pad:
            pad.reset()
            pad.update()

async def main():
    async with serve(connect,'0.0.0.0',8765,origins=['null'],max_size=2048,compression=None):
        print('Deck-U | PC addresses:',socket.gethostbyname_ex(socket.gethostname())[2], '| Code:',key,flush=True)
        await asyncio.Future()

if __name__=='__main__':
    asyncio.run(main())
