"""Nonblocking, single-client, length-prefixed TLS. Poll only at safe UI points."""
import json
import socket
import ssl
from mobile_api import API

PORT = 8443
LIMIT = 1536


def parse(data):
    # Flat request objects only. Bound parser nesting even on small stacks.
    quoted = escaped = False
    for byte in data[1:-1]:
        if escaped:
            escaped = False
        elif quoted and byte == 92:
            escaped = True
        elif byte == 34:
            quoted = not quoted
        elif not quoted and byte in (91, 93, 123, 125):
            raise ValueError()
    if data[:1] != b"{" or data[-1:] != b"}":
        raise ValueError()
    return json.loads(data.decode())


class Listener:
    def __init__(self, api, context, address="0.0.0.0", port=PORT):
        self.api, self.context = api, context
        self.client = None
        self.server = socket.socket()
        try:
            if hasattr(socket, "SO_REUSEADDR"):
                self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server.bind((address, port))
            self.server.listen(1)
            self.server.setblocking(False)
        except Exception:
            self.server.close()
            raise

    def drop(self):
        client, self.client = self.client, None
        if client:
            try:
                client.close()
            except OSError:
                pass

    def close(self):
        self.drop()
        self.server.close()

    def poll(self):
        try:
            self.step()
        except OSError as exc:
            if (exc.args and exc.args[0] in (11, 35, 10035) or
                    type(exc).__name__ in ("SSLWantReadError", "SSLWantWriteError")):
                return
            self.drop()
        except Exception:
            self.drop()

    def step(self):
        api = self.api
        api.expire()
        if self.client is None:
            raw, _ = self.server.accept()
            self.client = raw
            raw.setblocking(False)
            self.client = self.context.wrap_socket(raw, server_side=True,
                                                   do_handshake_on_connect=False)
            self.started = api.now()
            self.buf = bytearray()
            self.out = None
            self.size = 2
            return
        if api.diff(api.now(), self.started) >= 5000:
            self.drop()
            return
        if self.out is not None:
            sent = self.client.write(self.out)
            if sent:
                self.out = self.out[sent:]
                if not self.out:
                    self.drop()
            return
        chunk = self.client.read(self.size - len(self.buf))
        if chunk is None:
            return
        if not chunk:
            self.drop()
            return
        self.buf.extend(chunk)
        if len(self.buf) < self.size:
            return
        if self.size == 2:
            length = int.from_bytes(self.buf, "big")
            if not 2 <= length <= LIMIT:
                self.drop()
                return
            self.size += length
            return
        try:
            request = parse(bytes(self.buf[2:]))
        except ValueError:
            request = None
        result = json.dumps(api.handle(request)).encode()
        if len(result) > 8192:
            raise ValueError()
        self.out = len(result).to_bytes(2, "big") + result


class Wireless:
    def __init__(self, app, version):
        import network
        from time import ticks_ms, ticks_diff
        with open("wifi.json") as file:
            self.config = json.load(file)
        self.api = API(app, self.config["name"], version, ticks_ms, ticks_diff)
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.load_cert_chain("device.der", "device.key")
        self.listener = None
        self.retry = None
        network.hostname(self.config["host"])
        station = network.WLAN.IF_STA if hasattr(network.WLAN, "IF_STA") else network.STA_IF
        self.wlan = network.WLAN(station)
        self.wlan.active(True)

    def close(self):
        if self.listener:
            self.listener.close()
            self.listener = None

    def poll(self):
        api = self.api
        api.expire()
        try:
            if not self.wlan.isconnected():
                self.close()
                if self.retry is None or api.diff(api.now(), self.retry) >= 30000:
                    self.retry = api.now()
                    self.wlan.connect(self.config["ssid"], self.config["password"])
                return
            if not self.listener:
                self.listener = Listener(api, self.context)
            self.listener.poll()
        except Exception:
            self.close()
