"""Nonblocking, single-client, length-prefixed TLS. Poll only at safe UI points."""
import json
import socket
import ssl
from mobile_api import API

PORT = 8443
LIMIT = 4608
# CYW43_AUTH_WPA2_AES_PSK from cyw43_ll.h. The generic WLAN enum and
# the CYW43 driver's security bit masks are not interchangeable.
WPA2_AES = 0x00400004


def start_wifi(network, config):
    """Select exactly one interface, including after a MicroPython soft reset."""
    mode = config.get("mode", "station")
    if mode not in ("station", "ap"):
        raise ValueError("Invalid Wi-Fi mode")
    sta_id = network.WLAN.IF_STA if hasattr(network.WLAN, "IF_STA") else network.STA_IF
    ap_id = network.WLAN.IF_AP if hasattr(network.WLAN, "IF_AP") else network.AP_IF
    sta = network.WLAN(sta_id)
    ap = network.WLAN(ap_id)
    if ap.active():
        ap.active(False)
    if sta.active():
        sta.active(False)
    network.hostname(config["host"])
    if mode == "station":
        sta.active(True)
        return sta

    ssid, password = config["ssid"], config["password"]
    if (type(ssid) is not str or not 1 <= len(ssid.encode()) <= 32 or "\x00" in ssid
            or type(password) is not str or not 12 <= len(password) <= 63
            or any(ord(c) < 33 or ord(c) > 126 for c in password)):
        raise ValueError("Invalid access point configuration")
    # Configure before activation. Never start a default or open network.
    ap.config(ssid=ssid, key=password, security=WPA2_AES)
    if ap.config("security") != WPA2_AES:
        raise ValueError("WPA2 unavailable")
    try:
        ap.active(True)
        if not ap.active() or ap.config("security") != WPA2_AES:
            raise OSError("Access point unavailable")
    except Exception:
        ap.active(False)
        raise
    return ap


def parse(data):
    # Flat request objects only. Bound parser nesting even on small stacks.
    fields = 0
    quoted = escaped = False
    for byte in data[1:-1]:
        if escaped:
            escaped = False
        elif quoted and byte == 92:
            escaped = True
        elif byte == 34:
            quoted = not quoted
        elif not quoted and byte == 58:
            fields += 1
            if fields > 10:
                raise ValueError()
        elif not quoted and byte in (91, 93, 123, 125):
            raise ValueError()
    if data[:1] != b"{" or data[-1:] != b"}":
        raise ValueError()
    request = json.loads(data.decode())
    # Duplicate field names silently collapse in json.loads on RP2.
    if type(request) is not dict or len(request) != fields:
        raise ValueError()
    if len(data) > 1536 and request.get("op") != "package":
        raise ValueError()
    return request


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

    def reset_frame(self):
        self.buf = bytearray()
        self.out = None
        self.size = 2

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
            self.streaming = False
            self.reset_frame()
            return
        if api.diff(api.now(), self.started) >= 5000:
            self.drop()
            return
        if self.out is not None:
            sent = self.client.write(self.out)
            if sent:
                self.out = self.out[sent:]
                if not self.out:
                    if self.streaming:
                        self.started = api.now()
                        self.reset_frame()
                    else:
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
        # Keep the authenticated channel only between consecutive chunks.
        # Every frame still needs its token, revision, owner and exact offset.
        if self.streaming and (not request or request.get("op") not in
                               ("package", "packageCancel") or not api.upload):
            self.drop()
            return
        response = api.handle(request)
        self.streaming = bool(response["ok"] and api.upload and request["op"] == "package")
        result = json.dumps(response).encode()
        if len(result) > 8192:
            raise ValueError()
        # Final signature verification and flash writes can take longer than
        # a normal request. Give the acknowledgement its own send window.
        self.started = api.now()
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
        self.direct = self.config.get("mode") == "ap"
        self.network = network
        self.wlan = start_wifi(network, self.config)

    def address(self):
        return self.wlan.ifconfig()[0] if self.direct else "0.0.0.0"

    def close(self):
        if self.listener:
            self.listener.close()
            self.listener = None

    def poll(self):
        api = self.api
        api.expire()
        try:
            if self.direct:
                # AP isconnected() reports associated clients, not AP readiness.
                if not self.wlan.active() or self.address() == "0.0.0.0":
                    self.close()
                    if self.retry is None:
                        self.retry = api.now()
                    elif api.diff(api.now(), self.retry) >= 30000:
                        self.retry = api.now()
                        self.wlan = start_wifi(self.network, self.config)
                    return
                self.retry = None
            elif not self.wlan.isconnected():
                self.close()
                if self.retry is None or api.diff(api.now(), self.retry) >= 30000:
                    self.retry = api.now()
                    self.wlan.connect(self.config["ssid"], self.config["password"])
                return
            if not self.listener:
                self.listener = Listener(api, self.context, self.address())
            self.listener.poll()
        except Exception:
            self.close()
