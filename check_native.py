"""Run with the native dependencies and a free loopback port 8765."""

import asyncio
import socket
import threading
from unittest.mock import Mock

import host
import native


async def check():
    pad = Mock()
    pad.get_axis.side_effect = [0, -32768, 32767, 0, 32767, 0]
    pad.get_button.side_effect = lambda i: i in (0, 11)
    axes, buttons = native.read_pad(pad)
    assert axes == [0, -1, 1, 0]
    assert sum(buttons) == 3 and buttons[0] and buttons[6] and buttons[12]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.setblocking(False)
        sock.sendto(b"Deck-U/1 Test", sock.getsockname())
        pcs = {}
        native.discover(sock, pcs)
        assert pcs["127.0.0.1"][0] == "Test"
    pc = host.Host(demo=True)
    async with host.serve(pc.connect, "127.0.0.1", 8765, origins=["null"]):
        native.session = ("127.0.0.1", pc.key)
        worker = threading.Thread(
            target=native.network, args=(native.session,), daemon=True
        )
        worker.start()
        await asyncio.sleep(0.4)
        assert native.online and pc.busy
        native.session = None
        await asyncio.sleep(0.4)
        assert not pc.busy
    print("Native mapping, discovery and pairing passed")


asyncio.run(check())
