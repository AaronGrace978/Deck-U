"""Secure Deck-U SDL client, sized for 1280 x 800 landscape."""
import io
import ipaddress
import json
import socket
import ssl
import sys
import threading
import time
from functools import lru_cache

import pygame as pg
from pygame._sdl2 import controller
from websockets.sync.client import connect
from websockets.exceptions import ConnectionClosed, WebSocketException

import pairing

neutral = [[0]*4, [0]*16, "pad", False]
report, updated = neutral, 0
frame = session = None
status = "Ready to scan"
online = False
approval = ""
names = "A B X Y LB RB LT RT View Menu LS RS Up Down Left Right".split()


def network(target):
    global status, online, frame, session, approval
    ip, tag = target
    # First use is verified by comparing the TLS confirmation on the PC and Deck.
    # On later connections authorize_client pins the full certificate.
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    def show(code):
        global approval, status
        approval, status = code, "Approve on PC"

    retries = 0
    while session is target:
        status = "Connecting" if not retries else "Reconnecting"
        try:
            with connect(f"wss://{ip}:{pairing.PORT}", ssl=ctx, proxy=None,
                         open_timeout=4, close_timeout=.4, ping_interval=3,
                         ping_timeout=3, max_size=2097152) as ws:
                if session is not target:
                    return
                pin = pairing.authorize_client(ws, pairing.load(pairing.CLIENT), tag, show, lambda: session is target)
                if session is not target:
                    return
                tag = pin
                retries = 0
                approval = ""
                status, online = "Connected", True
                while session is target:
                    ws.send(json.dumps(report if time.monotonic()-updated < .25 else neutral))
                    try:
                        msg = ws.recv(timeout=.012)
                        if isinstance(msg, bytes):
                            frame = msg
                        else:
                            status = msg
                    except TimeoutError:
                        pass
                    time.sleep(.004)
        except ConnectionClosed as exc:
            if exc.rcvd and exc.rcvd.code in (4001,4002,4004):
                if session is target:
                    status, session = exc.rcvd.reason, None
                return
        except ValueError as exc:
            if session is target:
                status, session = str(exc)[:42], None
            return
        except (OSError, TimeoutError, WebSocketException):
            pass
        finally:
            online = False
            frame, approval = None, ""
        if session is target:
            retries += 1
            if retries >= 4:
                status, session = "PC unreachable. Scan again.", None
                return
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



BG, CARD, EDGE = "#081016", "#12212a", "#263943"
INK, DIM, MINT, BLUE = "#f1f7f8", "#9bb1bf", "#72f6ca", "#75bfff"
GOLD = "#ffd495"


@lru_cache(None)
def font(size):
    return pg.font.Font(None, size)


def main():
    global report, session, status, updated
    pg.display.init()
    pg.font.init()
    pg.joystick.init()
    controller.init()
    pg.display.set_caption("Deck-U")
    screen = pg.display.set_mode((1120, 700), pg.RESIZABLE)
    ui = pg.Surface((1280, 800))
    clock = pg.time.Clock()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setblocking(False)
    try:
        sock.bind(("",pairing.DISCOVERY))
    except OSError:
        status = "Discovery busy. Use IP address."
    pcs = {}
    actions = []
    pad = worker = last = image = None
    mode = "home"
    address = ""
    scan_end = toast_end = 0
    aim = live = was_ready = False
    previous = [0]*16
    selected = 0
    highlighted = False
    active_ip = ""
    saved = pairing.load(pairing.CLIENT)
    test = "--self-test" in sys.argv
    ticks = 0

    def text(x,y,s,size=34,color=INK,limit=1150):
        f = font(size)
        while size>18 and f.size(s)[0]>limit:
            size -= 2
            f = font(size)
        ui.blit(f.render(s,True,color),(x,y))

    def box(rect, color=CARD, radius=22):
        pg.draw.rect(ui,color,rect,border_radius=radius)

    def button(x,y,w,h,title,action,primary=False):
        r = pg.Rect(x,y,w,h)
        box(r,MINT if primary else EDGE,17)
        if len(actions)==selected and not online and highlighted:
            pg.draw.rect(ui,INK,r.inflate(8,8),2,border_radius=20)
        size = 37 if primary else 31
        while size>18 and font(size).size(title)[0]>w-24:
            size-=2
        glyph = font(size).render(title,True,BG if primary else INK)
        ui.blit(glyph,glyph.get_rect(center=r.center))
        actions.append((r, action))

    def diagram(x,y):
        # Stick markers show actual axis positions. Face and D-pad lights follow SDL.
        box((x,y,468,236),EDGE,76)
        box((x+96,y+15,276,206),BG,18)
        box((x+104,y+23,260,190),"#0b191f",12)
        for off,idx in [(50,0),(418,2)]:
            center = x+off,y+101
            pg.draw.circle(ui,BG,center,29)
            pg.draw.circle(ui,MINT if values[10+idx//2] else DIM,
                           (center[0]+int(axes[idx]*14),center[1]+int(axes[idx+1]*14)),14)
            box((x+off-26,y+151,52,51),BG,9)
        for i,(dx1,dy1) in enumerate([(0,1),(1,0),(-1,0),(0,-1)]):
            pg.draw.circle(ui,MINT if values[i] else DIM,(x+418+dx1*18,y+45+dy1*18),7)
            box((x+42+dx1*14,y+38+dy1*14,15,15),
                MINT if values[[13,15,14,12][i]] else DIM,3)
        for i in range(2):
            box((x+121+i*122,y+180,104,6),EDGE,3)
            box((x+121+i*122,y+180,int(values[6+i]*104),6),MINT,3)
        text(x+160,y+74,"DECK-U",48,MINT)
        label = " ".join(n for n,v in zip(names,values) if v>.25)
        text(x+124,y+133,label or ("Gamepad ready" if pad else "Waiting for input"),28,INK,217)

    def start(ip,tag):
        nonlocal worker,active_ip,mode,selected,live,aim
        global session,status
        if worker and worker.is_alive():
            status = "Finishing previous connection"
            return
        active_ip = ip
        session = (ip,tag)
        mode,selected,live,aim = "home",0,False,False
        worker = threading.Thread(target=network,args=(session,),daemon=True)
        worker.start()

    while True:
        now = time.monotonic()
        pairing.discover(sock,pcs)
        if pad is None or not pad.attached():
            pad = next((controller.Controller(i) for i in range(controller.get_count())
                        if controller.is_controller(i)),None)
        axes, values = read_pad(pad)
        todo = []
        dx = dy = 0
        for e in pg.event.get():
            if e.type==pg.QUIT:
                return
            if e.type==pg.WINDOWFOCUSLOST:
                aim = False
                report = neutral
            if e.type==pg.KEYDOWN:
                if e.key==pg.K_ESCAPE:
                    todo.append("back")
                elif mode=="ip":
                    todo.append({pg.K_BACKSPACE:"erase",pg.K_RETURN:"connect"}.get(e.key,e.unicode))
            if aim and e.type==pg.MOUSEMOTION and not e.touch:
                dx += e.rel[0]
                dy += e.rel[1]
            if e.type==pg.MOUSEBUTTONDOWN and e.button==1 and (not aim or e.touch):
                pos = (e.pos[0]*1280/screen.get_width(),e.pos[1]*800/screen.get_height())
                todo.extend(a for r,a in actions if r.collidepoint(pos))
        if not online and actions:
            for idx,step in ((12,-1),(13,1),(14,-1),(15,1)):
                if values[idx] and not previous[idx]:
                    highlighted = True
                    selected = (selected+step)%len(actions)
            if values[0] and not previous[0]:
                todo.append(actions[selected%len(actions)][1])
            if values[1] and not previous[1]:
                todo.append("back")
        previous = values
        if values[8] and values[9]:
            aim = False
        for action in todo:
            selected = 0
            if action=="quit":
                session = None
                return
            if action=="min":
                aim = False
                pg.display.iconify()
            if action=="back":
                if aim:
                    aim = False
                else:
                    session = None
                    mode,live,status = "home",False,"Ready to scan"
            if action=="scan" and not session:
                mode,scan_end = "scan",now+2.6
                status = "Searching Wi-Fi"
            if action=="ip" and not session:
                mode,address = "ip",""
            if mode=="ip":
                if action=="erase":
                    address = address[:-1]
                elif action=="connect":
                    try:
                        addr = ipaddress.IPv4Address(address)
                        if not addr.is_private:
                            raise ValueError
                    except ValueError:
                        status = "Enter a local IPv4 address"
                    else:
                        start(address,"")
                elif len(action)==1 and action in "0123456789.":
                    address = (address+action)[:15]
            if action.startswith("pc:") and action[3:] in pcs:
                start(action[3:],pcs[action[3:]][1])
            if action=="view":
                live = not live
            if action=="aim":
                aim = not aim
        if mode=="scan":
            matches = [ip for ip,(_,tag,_) in pcs.items() if saved.get("pin","").startswith(tag)]
            if len(matches)==1:
                start(matches[0],pcs[matches[0]][1])
            elif now>=scan_end:
                mode = "home"
                if len(pcs)==1:
                    ip = next(iter(pcs))
                    start(ip,pcs[ip][1])
                else:
                    status = "Choose a PC" if pcs else "No PC found. Check Wi-Fi."
        if not online:
            live = aim = False
        if pg.event.get_grab()!=aim:
            pg.event.set_grab(aim)
            pg.mouse.set_visible(not aim)
        if aim and (dx or dy):
            axes[2:] = [max(-1,min(1,d/16)) for d in (dx,dy)]
        report = [axes,values,"live" if live else "pad",pad is not None] if pg.key.get_focused() else neutral
        updated = now
        ready = online and pad is not None
        if ready and not was_ready:
            toast_end = now+3
            saved = pairing.load(pairing.CLIENT)
        was_ready = ready
        actions.clear()
        ui.fill(BG)
        box((44,37,43,33),MINT,10)
        box((52,44,27,19),BG,5)
        text(102,34,"DECK-U",42)
        text(265,42,"STEAM DECK",25,DIM)
        pg.draw.circle(ui,MINT if online else GOLD,(535,54),6)
        text(555,42,status,29,INK,355)
        pg.draw.line(ui,EDGE,(44,104),(1236,104),2)

        if online:
            if live:
                data = frame
                if data and status!="Capture unavailable":
                    if last is not data:
                        image = pg.image.load(io.BytesIO(data),"frame.jpg")
                        last = data
                    rect = image.get_rect().fit(pg.Rect(44,114,1192,555))
                    ui.blit(pg.transform.scale(image,rect.size),rect)
                else:
                    text(445,355,"Waiting for display...",42,DIM)
            else:
                text(58,175,"PLAYING ON",28,MINT)
                text(54,230,active_ip,70)
                text(58,348,"Steam Input ready" if pad else "Gamepad missing",44)
                text(58,409,"Launch a game on your PC." if pad else "Enable Steam Input and select Gamepad.",32,DIM)
                text(58,540,"View + Menu releases trackpad aim.",28,BLUE)
                diagram(715,252)
            button(44,694,380,74,"Controller" if live else "Live view","view",True)
            button(448,694,380,74,"Aim on" if aim else "Trackpad aim","aim",aim)
            button(852,694,384,74,"Disconnect","back")
            if now<toast_end:
                box((666,130,568,80),MINT,16)
                text(694,155,"Steam Deck Controller found",38,BG)
        elif session:
            text(60,205,"SECURE PAIRING",30,MINT)
            text(55,267,approval or "Connecting...",94)
            text(60,400,"Match this code on the PC, then choose Allow." if approval else active_ip,38,DIM)
            button(60,588,330,80,"Cancel","back")
        elif mode=="ip":
            text(60,156,"PC address",55)
            text(60,254,address or "192.168.x.x",51,MINT)
            for i,c in enumerate("1234567890."):
                button(600+i%3*207,146+i//3*111,186,88,c,c)
            button(1014,479,186,88,"Delete","erase")
            button(60,622,465,91,"Connect","connect",True)
            button(600,622,600,91,"Back","back")
        else:
            text(54,174,"WIRELESS CONTROLLER",27,MINT)
            text(50,224,"Ready to play?",79)
            text(56,320,"Open Deck-U on your Windows PC.",34,DIM)
            text(56,364,"Keep both devices on the same network.",32,DIM)
            searching = mode=="scan"
            button(56,452,523,92,"Cancel search" if searching else "Scan & play   >",
                   "back" if searching else "scan",True)
            button(56,571,523,72,"Enter PC address","ip")
            diagram(729,170)
            text(706,470,"NEARBY COMPUTERS",26,BLUE)
            for i,(ip,(name,tag,_)) in enumerate(list(pcs.items())[:3]):
                title = name+"   /   "+ip
                if saved.get("pin","").startswith(tag):
                    title = "Paired   /   "+name
                button(705,511+i*73,528,60,title,"pc:"+ip)
            if not pcs:
                text(706,529,"Listening for Deck-U hosts...",31,DIM)
            text(56,730,"A   Select      B   Back      D-pad   Navigate" if pad else
                 "No gamepad detected. Enable Steam Input in Gaming Mode.",27,DIM)
        button(935,23,168,60,"Minimize","min")
        button(1120,23,116,60,"Quit","quit")
        selected %= len(actions)
        pg.transform.scale(ui,screen.get_size(),screen)
        pg.display.flip()
        ticks += 1
        if test and ticks==3:
            pg.image.save(ui,"Deck-U-home.png")
            return
        clock.tick(60)


if __name__=="__main__":
    main()
