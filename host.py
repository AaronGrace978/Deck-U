"""Deck-U controller and screen host for Windows."""
import argparse
import asyncio
import json
import secrets
import socket
from io import BytesIO

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

# Standard Gamepad API order. Triggers are separate analog values in XInput.
BUTTONS = (
    0x1000, 0x2000, 0x4000, 0x8000,  # A, B, X, Y
    0x0100, 0x0200, 0, 0,            # LB, RB, LT, RT
    0x0020, 0x0010, 0x0040, 0x0080,  # View, Menu, LS, RS
    1, 2, 4, 8,                      # D-pad
)


def apply(pad, state):
    if not isinstance(state, list) or len(state) != 3:
        raise ValueError("Invalid packet")
    axes, values, mode = state
    for data, count, minimum in ((axes, 4, -1), (values, 16, 0)):
        if not isinstance(data, list) or len(data) != count or not all(
            type(x) in (float, int) and minimum <= x <= 1 for x in data
        ):
            raise ValueError("Invalid controls")
    if mode not in ("pad", "live", "zoom"):
        raise ValueError("Invalid mode")
    if pad is not None:
        pad.reset()
        for mask, value in zip(BUTTONS, values):
            if mask and value > 0.5:
                pad.press_button(button=mask)
        pad.left_trigger_float(values[6])
        pad.right_trigger_float(values[7])
        pad.left_joystick_float(axes[0], -axes[1])
        pad.right_joystick_float(axes[2], -axes[3])
        pad.update()
    return mode


def capture(monitor):
    import mss
    from PIL import Image

    with mss.mss() as screen:
        frame = screen.grab(screen.monitors[monitor])
        img = Image.frombytes("RGB", frame.size, frame.bgra, "raw", "BGRX")
    img.thumbnail((1280, 800))
    out = BytesIO()
    img.save(out, "JPEG", quality=72)
    return out.getvalue()


class Host:
    def __init__(self, demo=False, monitor=1, approval=None, event=lambda msg: None):
        self.approval = approval
        self.event = event
        self.key = secrets.token_hex(5)
        self.demo = demo
        self.monitor = monitor
        self.pad = None
        self.busy = False
        self.mode = "pad"

    async def stream(self, ws):
        failed = False
        while True:
            await asyncio.sleep(0.083)
            if self.mode == "pad":
                failed = False
                continue
            try:
                frame = await asyncio.to_thread(capture, self.monitor)
            except Exception as error:
                if not failed and self.mode != "pad":
                    print("Capture error:", error)
                    await ws.send("Capture unavailable")
                    failed = True
                await asyncio.sleep(1)
                continue
            if self.mode != "pad":
                if failed:
                    await ws.send("Test only" if self.demo else "Connected")
                    failed = False
                await ws.send(frame)

    async def connect(self, ws):
        try:
            auth = await asyncio.wait_for(ws.recv(), 5)
        except (ConnectionClosed, TimeoutError):
            return
        if self.busy or (self.approval is None and auth != self.key):
            await ws.close(4001, "Check code or disconnect other Deck")
            return

        self.busy = True
        task = None
        found = False
        try:
            if self.approval:
                token = await self.approval.verify(ws, auth)
                if not token:
                    await ws.close(4001, "Pairing cancelled")
                    return
            # Keep the same XInput device across Wi-Fi drops and re-pairing.
            if not self.demo and self.pad is None:
                try:
                    import vgamepad
                    self.pad = vgamepad.VX360Gamepad()
                except Exception as error:
                    self.event("Driver unavailable")
                    print("Gamepad error:", error)
                    await ws.close(4002, "Check ViGEmBus on PC")
                    return
            if self.approval:
                await ws.send("ready " + token)
                self.event("Deck connected")
            else:
                await ws.send("Test only" if self.demo else "Connected")
            task = asyncio.create_task(self.stream(ws))
            while True:
                raw = await asyncio.wait_for(ws.recv(), 0.6)
                state = json.loads(raw)
                if self.approval:
                    if not isinstance(state, list) or len(state) != 4 or type(state[-1]) is not bool:
                        raise ValueError("Missing controller state")
                    attached = state.pop()
                self.mode = apply(self.pad, state)
                if self.approval and attached != found and self.pad is not None:
                    found = attached
                    self.event("Steam Deck Controller found" if found else "Controller detached")
        except ConnectionClosed:
            return
        except TimeoutError:
            reason = "Input timed out"
        except (ValueError, RecursionError):
            reason = "Invalid input"
        finally:
            self.mode = "pad"
            if task:
                task.cancel()
            # Neutralize before any potentially slow network cleanup.
            self.busy = False
            if self.approval and task:
                self.event("Disconnected")
            if self.pad is not None:
                self.pad.reset()
                self.pad.update()
            if task:
                await asyncio.gather(task, return_exceptions=True)
        await ws.close(4003, reason)


async def announce(message=None):
    # Only advertise the name. Never broadcast the pairing secret.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        message = message or b"Deck-U/1 " + socket.gethostname().encode()[:60]
        while True:
            try:
                sock.sendto(message, ("255.255.255.255", 8766))
            except OSError:
                pass  # Manual address entry still works.
            await asyncio.sleep(2)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="Skip virtual gamepad")
    parser.add_argument("--monitor", type=int, default=1, help="Capture display, starting at 1")
    parser.add_argument("--no-discovery", action="store_true")
    args = parser.parse_args()
    if args.monitor < 1:
        parser.error("Monitor number must be positive")
    host = Host(args.demo, args.monitor)
    async with serve(host.connect, "0.0.0.0", 8765, origins=["null"],
                     max_size=2048, compression=None):
        print("Deck-U | PC addresses:", socket.gethostbyname_ex(socket.gethostname())[2],
              "| Code:", host.key, "| Display:", host.monitor, flush=True)
        if args.no_discovery:
            await asyncio.Future()
        else:
            await announce()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
