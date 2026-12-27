"""One authenticated command per TLS socket. No hardware drivers here."""
import os
import json
from binascii import hexlify
from hashlib import sha256
from admin import Admin, Invalid
from storage import write_snapshot

CLIENTS = "phones.json"
PAGE = 8
FIELDS = {
    "status": (), "users": ("offset",), "start": (), "cancel": (),
    "create": ("id", "name", "role"), "edit": ("id", "name", "role"),
    "delete": ("id", "confirm"), "reset": ("id", "confirm"),
    "resetAll": ("confirm",), "duration": ("seconds",), "revoke": (),
    "upload": ("offset", "chunk", "digest", "confirm"),
}


def require(value, code="invalid"):
    if not value:
        raise Invalid(code)


def digest(data):
    return hexlify(sha256(data).digest()).decode()


def load_clients():
    try:
        with open(CLIENTS) as file:
            data = json.load(file)
    except OSError as exc:
        if exc.args[0] != 2:
            raise
        return []
    require(type(data) is list and len(data) <= 8 and
            all(type(item) is str and len(item) == 64 for item in data))
    return data


class API:
    def __init__(self, app, name, version, now, diff):
        self.app, self.admin = app, Admin(app)
        self.name, self.version = name, version
        self.now, self.diff = now, diff
        self.clients = load_clients()
        self.pin = self.scan = self.upload = None
        self.local = False
        self.failures = 0
        self.epoch = hexlify(os.urandom(16)).decode()
        self.counter = 0
        self.changed()

    def changed(self):
        self.counter += 1
        self.rev = self.epoch + "-" + str(self.counter)

    def save_clients(self, updated):
        write_snapshot(CLIENTS, (json.dumps(updated),))
        self.clients = updated
        self.scan = self.upload = self.pin = None
        self.changed()

    def open_pairing(self):
        self.pin = "%06d" % (int.from_bytes(os.urandom(4), "big") % 1000000)
        self.pin_time = self.now()
        self.tries = 3
        return self.pin

    def expire(self):
        now = self.now()
        if self.pin and self.diff(now, self.pin_time) >= 60000:
            self.pin = None
        if self.scan and self.diff(now, self.scan["time"]) >= 60000:
            self.cancel()
        if self.upload and self.diff(now, self.upload_time) >= 60000:
            self.upload = None
            self.changed()
        if self.failures and self.diff(now, self.failed_at) >= 10000:
            self.failures = 0

    def cancel(self):
        self.scan = None
        self.changed()

    def card(self, uid):
        self.expire()
        if self.scan and self.scan["state"] == "waiting":
            self.scan["id"] = str(uid)
            self.scan["state"] = "duplicate" if self.app.users.get_user(uid) else "ready"
            self.changed()

    def handle(self, request):
        try:
            self.expire()
            result = self.dispatch(request)
            return {"v": 1, "ok": True, "rev": self.rev, "data": result or {}}
        except Invalid as exc:
            code = exc.args[0]
            if code == "auth":
                self.failures += 1
                self.failed_at = self.now()
        except OSError:
            code = "storage"
        except (ValueError, KeyError, TypeError, OverflowError):
            code = "invalid"
        return {"v": 1, "ok": False, "error": code}

    def dispatch(self, r):
        require(type(r) is dict)
        require(type(r.get("v")) is int and r["v"] == 1, "version")
        require(self.failures < 5, "limited")
        token = r.get("token")
        require(type(token) is str and len(token) == 64 and
                all(c in "0123456789abcdef" for c in token), "auth")
        owner = digest(token.encode())
        op = r.get("op")
        if op == "pair":
            require(set(r) == {"v", "op", "token", "code"})
            require(self.pin is not None, "auth")
            self.tries -= 1
            if type(r["code"]) is not str or r["code"] != self.pin:
                if not self.tries:
                    self.pin = None
                raise Invalid("auth")
            require(len(self.clients) < 8 and owner not in self.clients, "capacity")
            self.save_clients(self.clients + [owner])
            return {"name": self.name}
        require(owner in self.clients, "auth")
        require(type(op) is str and op in FIELDS, "unknown")
        expected = {"v", "op", "token"}
        if op != "status":
            expected.add("rev")
        expected.update(FIELDS[op])
        require(set(r) == expected)
        users = self.app.users.users
        if op == "status":
            scan = self.scan
            return dict(name=self.name, firmware=self.version, seconds=self.app.brew_time,
                        count=len(users), total=sum(u.coffee_count for u in users.values()),
                        admins=sum(u.privileges == "admin" for u in users.values()),
                        busy=self.local or bool(scan and scan["owner"] != owner),
                        enrollment=scan["state"] if scan and scan["owner"] == owner else "idle",
                        id=scan.get("id") if scan and scan["owner"] == owner else None)
        require(r["rev"] == self.rev, "conflict")
        if op == "users":
            offset = r["offset"]
            require(type(offset) is int and 0 <= offset <= len(users))
            rows = []
            for index, user in enumerate(users.values()):
                if index >= offset:
                    rows.append(dict(id=str(user.rf_id), name=user.name,
                                     count=user.coffee_count, role=user.privileges))
                    if len(rows) == PAGE:
                        break
            return {"items": rows}
        require(not self.local and not self.pin, "busy")
        if self.scan:
            require(self.scan["owner"] == owner and op in ("cancel", "create"), "busy")
        if op == "start":
            self.scan = {"owner": owner, "time": self.now(), "state": "waiting"}
        elif op == "cancel":
            require(self.scan, "expired")
            self.scan = None
        elif op == "revoke":
            self.save_clients([item for item in self.clients if item != owner])
            return
        elif op == "upload":
            require(r["confirm"] is True, "confirmation")
            from module_update import receive
            self.upload = receive(self.upload, owner, r)
            self.upload_time = self.now()
        else:
            uid = r.get("id")
            if "id" in r:
                require(type(uid) is str and 1 <= len(uid) <= 25 and str(int(uid)) == uid)
            if op == "create":
                require(self.scan and self.scan["state"] == "ready" and
                        uid == self.scan["id"], "expired")
            self.admin.change("admin", op, int(uid) if uid else None,
                              r.get("name", ""), r.get("role", "user"),
                              r.get("seconds"), r.get("confirm"))
            if op == "create":
                self.scan = None
        self.changed()
        if op == "upload":
            return {"installed": self.upload is None}
