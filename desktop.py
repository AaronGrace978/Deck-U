"""Deck-U Windows host. The UI runs on Tk's thread and never blocks input."""
import asyncio
import queue
import socket
import sys
import threading
import tkinter as tk
import webbrowser

import host
import pairing

BG, PANEL, MINT, SUB = "#091219", "#152530", "#72f6ca", "#a3bac8"
DRIVER = "https://github.com/nefarius/ViGEmBus/releases/tag/v1.22.0"
events = queue.SimpleQueue()
controls = queue.SimpleQueue()


async def request(number, ws):
    result = queue.SimpleQueue()
    events.put(("Allow this Deck?", number, result))
    try:
        for _ in range(600):
            if ws.close_code is not None:
                return False
            if not result.empty():
                return result.get()
            await asyncio.sleep(.1)
        return False
    finally:
        events.put("Waiting for Deck")


async def run():
    context, pin = pairing.server_identity(pairing.ROOT)
    approval = pairing.Approval(pin, request)
    pc = host.Host(approval=approval, event=events.put)
    async with host.serve(pc.connect, "0.0.0.0", pairing.PORT, ssl=context,
                          origins=[None], max_size=2048, compression=None) as server:
        events.put("Waiting for Deck")
        broadcast = asyncio.create_task(host.announce(pairing.beacon(pin)))
        try:
            while True:
                if not controls.empty():
                    cmd = controls.get()
                    if cmd == "stop":
                        return
                    if cmd == "forget":
                        for ws in list(server.connections):
                            await ws.close(4004, "PC removed pairing")
                        pairing.TRUST.unlink(missing_ok=True)
                        events.put("Pairing removed")
                    if isinstance(cmd, int):
                        pc.monitor = cmd
                await asyncio.sleep(.1)
        finally:
            broadcast.cancel()
            await asyncio.gather(broadcast, return_exceptions=True)


def worker():
    try:
        asyncio.run(run())
    except Exception as exc:
        events.put("Host stopped: " + str(exc)[:95])


def main():
    root = tk.Tk()
    root.title("Deck-U  /  Windows")
    root.geometry("580x560")
    root.minsize(560, 540)
    root.configure(bg=BG)

    def label(parent, text, size, color="white", bg=BG):
        return tk.Label(parent, text=text, font=("Segoe UI", size, "bold"),
                        fg=color, bg=bg, wraplength=490, justify="left", anchor="w")

    def button(parent, title, command, accent=False):
        return tk.Button(parent, text=title, command=command, bg=MINT if accent else PANEL,
                         fg=BG if accent else "white", bd=0, cursor="hand2", padx=14,
                         pady=10, font=("Segoe UI", 11, "bold"))

    label(root, "DECK-U     /     PC HOST", 13, MINT).pack(fill="x", padx=30, pady=(26,10))
    title = label(root, "Starting…", 21)
    title.pack(fill="x", padx=30)
    try:
        addrs = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        addrs = []
    label(root, socket.gethostname()+"   •   "+"   ".join(addrs[:3]), 11, SUB).pack(
        fill="x", padx=30, pady=(6,16))
    card = tk.Frame(root, bg=PANEL)
    card.pack(fill="both", expand=True, padx=30)
    hint = label(card, "On your Deck, open Deck-U and choose Scan & play.", 13, "white", PANEL)
    hint.pack(fill="x", padx=20, pady=16)
    number = label(card, "", 23, MINT, PANEL)
    number.pack(fill="x", padx=20)
    row = tk.Frame(card, bg=PANEL)
    pending = None

    def decide(allow):
        if pending is not None:
            pending.put(allow)
        row.pack_forget()

    button(row, "Allow this Deck", lambda: decide(True), True).pack(side="left", padx=6)
    button(row, "Decline", lambda: decide(False)).pack(side="left")
    footer = tk.Frame(root, bg=BG)
    footer.pack(fill="x", padx=30, pady=16)
    display = tk.IntVar(value=1)
    label(footer, "Live display", 10, SUB).pack(side="left")
    tk.Spinbox(footer, from_=1, to=8, width=3, textvariable=display,
               state="readonly", font=("Segoe UI", 13),
               command=lambda: controls.put(display.get())).pack(side="left", padx=8)
    button(footer, "Forget Deck", lambda: controls.put("forget")).pack(side="right")
    button(footer, "Driver page", lambda: webbrowser.open(DRIVER)).pack(side="right", padx=8)
    label(root, "Private networks only. Minimize to keep the host running.", 10, SUB).pack(
        fill="x", padx=30, pady=(0,16))

    def toast():
        popup = tk.Toplevel(root)
        popup.overrideredirect(True)
        popup.configure(bg=PANEL)
        popup.attributes("-topmost", True)
        popup.geometry("390x110+%d+%d" % (root.winfo_screenwidth()-410,
                                         root.winfo_screenheight()-185))
        label(popup, "DECK-U    /    CONNECTED", 10, MINT, PANEL).pack(fill="x", padx=18, pady=(16,6))
        label(popup, "Steam Deck Controller found", 15, "white", PANEL).pack(fill="x", padx=18)
        popup.after(3600, popup.destroy)

    def update():
        nonlocal pending
        while not events.empty():
            msg = events.get()
            row.pack_forget()
            number.config(text="")
            pending = None
            if isinstance(msg, tuple):
                msg, code, pending = msg
                root.deiconify()
                root.lift()
                hint.config(text="Allow only if you see this same code on your Deck. This replaces the previous pairing.")
                number.config(text=code)
                row.pack(anchor="w", padx=14, pady=10)
            elif msg == "Steam Deck Controller found":
                toast()
                hint.config(text="Launch a game in Steam. Keep this host open while playing.")
            elif msg == "Driver unavailable":
                hint.config(text="Install the retired ViGEmBus driver from the official Driver page if you accept it. Restart Deck-U and scan again.")
            elif msg == "Controller detached":
                hint.config(text="Enable Steam Input and apply the Gamepad layout.")
            elif msg == "Deck connected":
                hint.config(text="Waiting for gamepad input. Check Steam Input on the Deck.")
            else:
                hint.config(text="Open Deck-U on the same private Wi-Fi and choose Scan & play.")
            title.config(text=msg)
        root.after(80, update)

    if "--self-test" in sys.argv:
        # Importing vgamepad opens the kernel bus immediately. CI has no bus.
        import ctypes
        from pathlib import Path
        client = Path(__file__).resolve().parent / "vgamepad/win/vigem/client/x64/ViGEmClient.dll"
        ctypes.CDLL(str(client)).vigem_connect
        import mss
        from PIL import Image
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as temp:
            pairing.server_identity(Path(temp))
        events.put("Steam Deck Controller found")
        update()
        root.update()
        root.destroy()
        return
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    update()
    root.mainloop()
    controls.put("stop")
    thread.join(1.5)


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        try:
            main()
        except Exception:
            import traceback
            with open("windows-error.log", "w") as out:
                traceback.print_exc(file=out)
            sys.exit(1)
    else:
        main()
