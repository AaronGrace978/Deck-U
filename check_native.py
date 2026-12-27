"""Simulated controller, secure discovery, pairing, reconnect, and Windows event tests."""
import asyncio
import socket
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import Mock

import host
import native
import pairing


async def wait_for(test):
    async with asyncio.timeout(8):
        while not test():
            await asyncio.sleep(.025)


async def check(root):
    pad = Mock()
    pad.get_axis.side_effect = [0,-32768,32767,0,32767,0]
    pad.get_button.side_effect = lambda i: i in (0,11)
    axes, buttons = native.read_pad(pad)
    assert axes == [0,-1,1,0]
    assert sum(buttons)==3 and buttons[0] and buttons[6] and buttons[12]
    ctx, pin = pairing.server_identity(root)
    pairing.CLIENT = root / "client"
    assert pairing.server_identity(root)[1] == pin
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1",0))
        sock.setblocking(False)
        sock.sendto(pairing.beacon(pin),sock.getsockname())
        pcs = {}
        pairing.discover(sock,pcs)
        assert pcs["127.0.0.1"][1]==pin[:16]
    prompts,events = [],[]
    async def request(code,ws):
        prompts.append(code)
        await wait_for(lambda: native.approval==code)
        return len(prompts)==1
    trust = root / "trust"
    pc = host.Host(approval=pairing.Approval(pin, request, trust),event=events.append)
    pc.pad = Mock()
    async with host.serve(pc.connect,"127.0.0.1",pairing.PORT,ssl=ctx,origins=[None]):
        for i in range(3):
            native.report = [axes,buttons,"pad",True]
            native.updated = time.monotonic()+5
            native.session = ("127.0.0.1",pin[:16])
            worker = threading.Thread(target=native.network,args=(native.session,),daemon=True)
            worker.start()
            if i==2:
                await wait_for(lambda: native.session is None)
                assert not native.online and len(prompts)==2
                break
            await wait_for(lambda: native.online and events.count("Steam Deck Controller found")==i+1)
            assert len(prompts)==1 and pairing.load(pairing.CLIENT)["pin"]==pin
            native.session=None
            await wait_for(lambda: not pc.busy and not worker.is_alive())
            assert events[-1]=="Disconnected"
            if i==1:
                trust.unlink()
    print("Secure pairing, one-time approval, revocation and notification passed")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(check(Path(tmp)))
