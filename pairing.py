"""Local pairing for the native apps. Only the Windows host needs cryptography."""
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import time

PORT = 8765
DISCOVERY = 8766
PREFIX = b"Deck-U/2 "
ROOT = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".config") / "Deck-U"
TRUST = ROOT / "controller.json"
CLIENT = ROOT / "computer.json"


def save(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + secrets.token_hex(6))
    with tmp.open("xb") as out:
        os.chmod(tmp, 0o600)
        out.write(data)
    os.replace(tmp, path)


def load(path):
    try:
        value = json.loads(path.read_bytes())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def server_identity(root):
    from datetime import datetime, timedelta, timezone
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    pem = root / "identity.pem"
    if not pem.exists():
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Deck-U")])
        now = datetime.now(timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(days=1))
                .not_valid_after(now + timedelta(days=3650)).sign(key, hashes.SHA256()))
        save(pem, cert.public_bytes(serialization.Encoding.PEM) + key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption()))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(pem)
    cert = x509.load_pem_x509_certificate(pem.read_bytes())
    return ctx, cert.fingerprint(hashes.SHA256()).hex()


def short(pin):
    return (pin[:5] + " " + pin[5:10]).upper()


def discover(sock, pcs):
    for _ in range(32):
        try:
            data, (ip, _) = sock.recvfrom(256)
        except OSError:
            break
        if not data.startswith(PREFIX) or not ipaddress.ip_address(ip).is_private:
            continue
        tag, _, name = data[len(PREFIX):].partition(b" ")
        if len(tag) != 16 or any(c not in b"0123456789abcdef" for c in tag):
            continue
        name = "".join(c for c in name.decode(errors="ignore") if c.isprintable())[:25]
        if len(pcs) < 16 or ip in pcs:
            pcs[ip] = (name or ip, tag.decode(), time.monotonic())
    for ip in list(pcs):
        if time.monotonic() - pcs[ip][2] > 6:
            del pcs[ip]


def beacon(pin):
    return PREFIX + pin[:16].encode() + b" " + socket.gethostname().encode()[:64]


def comparison(tls):
    # Bind the confirmation shown on both screens to this handshake.
    binding = tls.get_channel_binding("tls-unique")
    if not binding:
        raise ValueError("Missing TLS channel binding")
    return short(hashlib.sha256(binding).hexdigest())


def authorize_client(ws, saved, tag, show, active=lambda: True):
    # Compare the full TLS peer certificate before sending any saved credential.
    pin = hashlib.sha256(ws.socket.getpeercert(binary_form=True)).hexdigest()
    if tag and not pin.startswith(tag):
        raise ValueError("PC identity changed. Scan again.")
    token = saved.get("token") if pin == saved.get("pin") else None
    ws.send(token or "pair")
    reply = ws.recv(timeout=6)
    if reply == "approval":
        show(comparison(ws.socket))
        deadline = time.monotonic() + 65
        while active() and time.monotonic() < deadline:
            try:
                reply = ws.recv(timeout=.2)
                break
            except TimeoutError:
                continue
        else:
            raise ValueError("Pairing cancelled")
    if not isinstance(reply, str) or not reply.startswith("ready "):
        raise ValueError("Unexpected PC response")
    new = reply[6:]
    if new != "-":
        save(CLIENT, json.dumps({"pin": pin, "token": new}).encode())
    return pin


class Approval:
    def __init__(self, pin, request, path=TRUST):
        self.pin, self.request, self.path = pin, request, path

    async def verify(self, ws, auth):
        digest = load(self.path).get("digest")
        if isinstance(auth, str) and digest and secrets.compare_digest(
                hashlib.sha256(auth.encode()).hexdigest(), digest):
            return "-"
        await ws.send("approval")
        if not await self.request(comparison(ws.transport.get_extra_info("ssl_object")), ws):
            return None
        token = secrets.token_urlsafe(32)
        save(self.path, json.dumps({"digest": hashlib.sha256(token.encode()).hexdigest()}).encode())
        return token
