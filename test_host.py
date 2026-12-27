import asyncio
import json
import unittest
from unittest.mock import Mock, call, patch

from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

import host


def packet():
    return [[0.25, -1, 0, 1], [1, 0, 1, 0, 0, 0, 0.4, 0.8] + [0] * 8, "pad"]


class MappingTests(unittest.TestCase):
    def test_mapping(self):
        pad = Mock()
        host.apply(pad, packet())
        self.assertEqual(pad.method_calls, [
            call.reset(),
            call.press_button(button=0x1000),
            call.press_button(button=0x4000),
            call.left_trigger_float(0.4),
            call.right_trigger_float(0.8),
            call.left_joystick_float(0.25, 1),
            call.right_joystick_float(0, -1),
            call.update(),
        ])

    def test_invalid_values_cannot_mutate_controller(self):
        pad = Mock()
        for index, value in [(0, [True]*4), (0, [float('nan')]*4), (0, [2]*4),
                             (1, [-1]*16), (1, []), (2, 'unknown')]:
            state = packet()
            state[index] = value
            with self.assertRaises(ValueError):
                host.apply(pad, state)
        self.assertEqual(pad.method_calls, [])


class ConnectionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.host = host.Host(monitor=2)
        self.driver = Mock()
        self.pad = self.driver.VX360Gamepad.return_value
        self.enterContext(patch.dict('sys.modules', vgamepad=self.driver))
        server = await self.enterAsyncContext(serve(self.host.connect, '127.0.0.1', 0,
                                                    origins=['null']))
        self.url = 'ws://127.0.0.1:' + str(server.sockets[0].getsockname()[1])

    async def pair(self, code=None):
        ws = await self.enterAsyncContext(connect(self.url, origin='null', proxy=None))
        await ws.send(code or self.host.key)
        return ws

    async def test_wrong_code_and_second_client(self):
        wrong = await self.pair("bad")
        with self.assertRaises(ConnectionClosed):
            await wrong.recv()
        self.driver.VX360Gamepad.assert_not_called()
        first = await self.pair()
        self.assertEqual(await first.recv(), 'Connected')
        second = await self.pair()
        with self.assertRaises(ConnectionClosed):
            await second.recv()
        self.assertTrue(self.host.busy)

    async def test_release_on_timeout_and_reuse(self):
        first = await self.pair()
        await first.recv()
        await first.send(json.dumps(packet()))
        await asyncio.wait_for(first.wait_closed(), 3)
        self.assertEqual(first.close_code, 4003)
        self.pad.press_button.assert_any_call(button=0x1000)
        self.assertEqual(self.pad.method_calls[-2:], [call.reset(), call.update()])
        self.assertFalse(self.host.busy)
        second = await self.pair()
        self.assertEqual(await second.recv(), 'Connected')
        self.driver.VX360Gamepad.assert_called_once()

    async def test_display_selection_and_invalid_packet(self):
        with patch.object(host, 'capture', return_value=b'frame') as capture:
            ws = await self.pair()
            await ws.recv()
            state = packet()
            state[2] = 'live'
            await ws.send(json.dumps(state))
            self.assertEqual(await asyncio.wait_for(ws.recv(), 2), b'frame')
            capture.assert_called_with(2)
            await ws.send('[]')
            await asyncio.wait_for(ws.wait_closed(), 2)
            self.assertEqual(ws.close_reason, 'Invalid input')
            self.assertEqual(self.pad.method_calls[-2:], [call.reset(), call.update()])


if __name__ == '__main__':
    unittest.main()
