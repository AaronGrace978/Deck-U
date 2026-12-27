"""SteamOS SDL client. Only the main thread touches SDL."""

import io
import ipaddress
import json
import socket
import threading
import time

import pygame as pg
from pygame._sdl2 import controller
from websockets.sync.client import connect
from websockets.exceptions import ConnectionClosed

neutral = [[0] * 4, [0] * 16, "pad"]
updated = 0
report = neutral
frame = None
status = "Offline"
session = None
online = False
names = "A B X Y LB RB LT RT View Menu LS RS Up Down Left Right".split()


def network(target):
    global status, online, frame, session
    ip, code = target
    while session is target:
        status = "Connecting"
        try:
            with connect(
                "ws://" + ip + ":8765",
                origin="null",
                proxy=None,
                open_timeout=3,
                close_timeout=0.3,
                ping_interval=3,
                ping_timeout=3,
            ) as ws:
                if session is not target:
                    return
                ws.send(code)
                status = ws.recv(timeout=5)
                online = True
                while session is target:
                    ws.send(
                        json.dumps(
                            report if time.monotonic() - updated < 0.2 else neutral
                        )
                    )
                    try:
                        msg = ws.recv(timeout=0.012)
                        if isinstance(msg, bytes):
                            frame = msg
                        else:
                            status = msg
                    except TimeoutError:
                        pass
                    time.sleep(0.004)
        except ConnectionClosed as error:
            if error.rcvd and error.rcvd.code in (4001, 4002):
                status = error.rcvd.reason
                session = None
                return
        except (OSError, TimeoutError, ValueError):
            pass
        finally:
            online = False
            frame = None
        if session is target:
            status = "Reconnecting"
            time.sleep(1)


def read_pad(pad):
    if pad is None:
        return [0] * 4, [0] * 16
    axes = [max(-1, pad.get_axis(i) / 32767) for i in range(4)]
    buttons = [
        int(pad.get_button(i)) for i in (0, 1, 2, 3, 9, 10, 4, 6, 7, 8, 11, 12, 13, 14)
    ]
    buttons[6:6] = [max(0, pad.get_axis(i) / 32767) for i in (4, 5)]
    return axes, buttons


def discover(sock, pcs):
    for _ in range(32):
        try:
            data, (addr, _) = sock.recvfrom(128)
        except BlockingIOError:
            break
        if data.startswith(b"Deck-U/1 ") and ipaddress.ip_address(addr).is_private:
            name = "".join(
                c for c in data[9:].decode(errors="ignore") if c.isprintable()
            )
            if len(pcs) < 16 or addr in pcs:
                pcs[addr] = (name[:22], time.monotonic())
    for addr in list(pcs):
        if time.monotonic() - pcs[addr][1] > 7:
            del pcs[addr]


def main():
    global report, session, status, updated
    pg.display.init()
    pg.font.init()
    pg.joystick.init()
    controller.init()
    pg.display.set_caption("Deck-U Native")
    screen = pg.display.set_mode((1120, 680), pg.RESIZABLE)
    canvas = pg.Surface((1280, 800))
    font = pg.font.Font(None, 36)
    clock = pg.time.Clock()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setblocking(False)
    try:
        sock.bind(("", 8766))
    except OSError:
        status = "Manual IP only"
    pcs = {}
    ip = code = ""
    field = "code"
    live = aim = False
    pad = worker = last = image = None
    actions = []
    mint = "#71fbd0"

    def text(x, y, label, color="white"):
        canvas.blit(font.render(label, True, color), (x, y))

    def button(x, y, w, label, action, selected=False):
        rect = pg.Rect(x, y, w, 68)
        pg.draw.rect(canvas, mint if selected else "#20272e", rect, border_radius=15)
        glyph = font.render(label, True, "black" if selected else "white")
        canvas.blit(glyph, glyph.get_rect(center=rect.center))
        actions.append((rect, action))

    while True:
        discover(sock, pcs)
        if pad is None or not pad.attached():
            pad = next(
                (
                    controller.Controller(i)
                    for i in range(controller.get_count())
                    if controller.is_controller(i)
                ),
                None,
            )
        dx = dy = 0
        for e in pg.event.get():
            action = ""
            if e.type == pg.QUIT:
                return
            if e.type == pg.WINDOWFOCUSLOST:
                aim = False
                report = neutral
            if e.type == pg.KEYDOWN:
                if e.key == pg.K_ESCAPE:
                    aim = False
                elif not session:
                    action = {pg.K_BACKSPACE: "erase", pg.K_RETURN: "pair"}.get(
                        e.key, e.unicode.lower()
                    )
            if aim and e.type == pg.MOUSEMOTION and not e.touch:
                dx += e.rel[0]
                dy += e.rel[1]
            if e.type == pg.MOUSEBUTTONDOWN and e.button == 1 and (not aim or e.touch):
                pos = (
                    e.pos[0] * 1280 / screen.get_width(),
                    e.pos[1] * 800 / screen.get_height(),
                )
                action = next((a for r, a in actions if r.collidepoint(pos)), "")
            if action == "quit":
                return
            if action == "min":
                aim = False
                pg.display.iconify()
            if action == "stop":
                session = None
                status = "Offline"
                aim = live = False
                code = ""
            if action == "view":
                live = not live
            if action == "aim":
                aim = not aim
            if not session:
                if action.startswith("pc:"):
                    ip, code, field = action[3:], "", "code"
                elif action in ("ip", "code"):
                    field = action
                elif action == "pair" and (not worker or not worker.is_alive()):
                    try:
                        ipaddress.IPv4Address(ip)
                        if len(code) != 10:
                            raise ValueError
                    except ValueError:
                        status = "Check IP and 10-digit code"
                    else:
                        session = (ip, code)
                        worker = threading.Thread(
                            target=network, args=(session,), daemon=True
                        )
                        worker.start()
                elif action == "erase" or (
                    len(action) == 1 and action in "0123456789abcdef."
                ):
                    if field == "code":
                        code = code[:-1] if action == "erase" else (code + action)[:10]
                    else:
                        ip = ip[:-1] if action == "erase" else (ip + action)[:15]

        axes, values = read_pad(pad)
        if not session:
            aim = live = False
        if values[8] and values[9]:
            aim = False
        if pg.event.get_grab() != aim:
            pg.event.set_grab(aim)
            pg.mouse.set_visible(not aim)
        if aim and (dx or dy):
            axes[2:] = [max(-1, min(1, d / 16)) for d in (dx, dy)]
        report = (
            [axes, values, "live" if live else "pad"]
            if pg.key.get_focused()
            else neutral
        )
        updated = time.monotonic()
        actions.clear()
        canvas.fill("#06090d")
        text(32, 34, "DECK-U   /   NATIVE", mint)
        text(330, 34, status)
        button(943, 14, 178, "Minimize", "min")
        button(1134, 14, 114, "Quit", "quit")
        text(
            32,
            108,
            pad.name[:40] if pad else "No controller - use Steam's Gamepad template",
            mint,
        )
        text(
            680,
            108,
            " ".join(n for n, v in zip(names, values) if v > 0.2)
            or "Sticks   " + "   ".join("%.2f" % v for v in axes),
        )
        if session:
            if live and online and frame:
                data = frame
                if last is not data:
                    image = pg.image.load(io.BytesIO(data), "frame.jpg")
                    last = data
                rect = image.get_rect().fit(pg.Rect(0, 155, 1280, 520))
                canvas.blit(pg.transform.scale(image, rect.size), rect)
            else:
                text(410, 340, "Controller   /   " + ip, mint)
                text(300, 410, "View + Menu releases mouse capture for trackpad aim.")
            button(32, 700, 380, "Controller" if live else "Live view", "view", live)
            button(440, 700, 380, "Trackpad aim", "aim", aim)
            button(848, 700, 400, "Disconnect", "stop")
        else:
            text(32, 180, "Nearby PCs   /   Select your PC or type its address")
            for i, (addr, (name, _)) in enumerate(list(pcs.items())[:3]):
                button(
                    32 + i * 408,
                    230,
                    398,
                    name[:12] + "  " + addr,
                    "pc:" + addr,
                    ip == addr,
                )
            if not pcs:
                text(32, 254, "Listening for Deck-U on your Wi-Fi...", mint)
            button(32, 330, 430, ip or "PC address", "ip", field == "ip")
            button(478, 330, 384, code or "Session code", "code", field == "code")
            button(878, 330, 370, "Connect", "pair", True)
            for i, c in enumerate("1234567890abcdef."):
                button(32 + i % 6 * 204, 440 + i // 6 * 90, 190, c, c)
            button(1052, 620, 190, "Delete", "erase")
            text(
                32,
                734,
                "Start the Windows host first. Check the address before entering its code.",
            )
        pg.transform.scale(canvas, screen.get_size(), screen)
        pg.display.flip()
        clock.tick(60)


if __name__ == "__main__":
    main()
