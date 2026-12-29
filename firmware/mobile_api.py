"""One authenticated command per TLS socket. No hardware drivers here."""
import os
import json
from binascii import hexlify, unhexlify
from hashlib import sha256
from admin import Admin, Invalid
from storage import write_snapshot, commit_restore, exists
import module_update
import slots
from user_manager import validate_name
from restore import Restore, MAX_TAGS

CLIENTS = "phones.json"
PAGE = 8
FIELDS = {
    "status": (), "users": ("offset",), "start": (), "cancel": (),
    "create": ("id", "name", "role"), "edit": ("id", "name", "role"),
    "delete": ("id", "confirm"), "reset": ("id", "confirm"),
    "resetAll": ("confirm",), "duration": ("seconds",), "revoke": (),
    "phoneName": ("phone", "name"), "removePhone": ("phone", "confirm"),
    "restoreStart": ("count", "seconds"), "restoreCancel": (),
    "restoreRow": ("offset", "id", "count", "name", "role"),
    "restoreCommit": ("confirm",),
    "package": ("offset", "chunk", "digest", "size", "confirm"),
    "packageCancel": (),
}


def require(value, code="invalid"):
    if not value:
        raise Invalid(code)


def digest(data):
    return hexlify(sha256(data).digest()).decode()


def phone_id(key):
    return digest(key.encode())[:24]


def load_clients():
    try:
        with open(CLIENTS) as file:
            data = json.load(file)
    except OSError as exc:
        if exc.args[0] != 2:
            raise
        return {}
    if type(data) is list:
        data = {item: "" for item in data}
    require(type(data) is dict and len(data) <= 8)
    for key, name in data.items():
        require(type(key) is str and len(key) == 64 and
                all(c in "0123456789abcdef" for c in key))
        data[key] = unhexlify(name).decode()
        validate_name(data[key])
    return data


class API:
    def __init__(self, app, name, version, now, diff):
        self.app, self.admin = app, Admin(app)
        self.name, self.version = name, version
        self.now, self.diff = now, diff
        self.clients = load_clients()
        self.pin = self.scan = self.upload = None
        self.restore = None
        self.update_key = exists(slots.PUBLIC_KEY)
        pending = slots.read_marker(slots.PENDING)
        self.pending = pending[1] if pending else None
        self.recovery_required = False
        self.local = False
        self.failures = 0
        self.epoch = hexlify(os.urandom(16)).decode()
        self.counter = 0
        self.changed()

    def changed(self):
        self.counter += 1
        self.rev = self.epoch + "-" + str(self.counter)

    def save_clients(self, updated):
        # Encode non-ASCII aliases explicitly to keep snapshot length in bytes.
        encoded = {k: hexlify(v.encode()).decode() for k, v in updated.items()}
        write_snapshot(CLIENTS, (json.dumps(encoded),))
        self.clients = updated
        self.scan = self.upload = self.pin = self.restore = None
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
            self.cancel_upload()
        if self.restore and self.diff(now, self.restore_time) >= 60000:
            self.restore = None
            self.changed()
        if self.failures and self.diff(now, self.failed_at) >= 10000:
            self.failures = 0

    def cancel_upload(self):
        self.upload = None
        self.changed()
        module_update.discard()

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
        except MemoryError:
            self.restore = None
            self.changed()
            code = "capacity"
        except OSError:
            code = "storage"
        except (ValueError, KeyError, TypeError, OverflowError):
            code = "invalid"
        return {"v": 1, "ok": False, "error": code}

    def dispatch(self, r):
        require(not self.recovery_required, "storage")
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
            updated = self.clients.copy()
            updated[owner] = ""
            self.save_clients(updated)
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
                        phones=[dict(id=phone_id(k), name=v, current=k == owner)
                                for k, v in self.clients.items()],
                        restoreLimit=MAX_TAGS, packageFormat=1,
                        updateKey=self.update_key, pendingFirmware=self.pending,
                        busy=self.local or self.restore is not None or self.upload is not None
                        or bool(scan and scan["owner"] != owner),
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
        if self.upload:
            require(self.upload[0] == owner and op in ("package", "packageCancel"), "busy")
        if self.restore:
            require(self.restore.owner == owner and op in
                    ("restoreRow", "restoreCommit", "restoreCancel"), "busy")
        if op == "restoreStart":
            self.restore = Restore(owner, r)
            self.restore_time = self.now()
        elif op in ("restoreRow", "restoreCommit", "restoreCancel"):
            stage = self.restore
            require(stage, "expired")
            if op == "restoreRow":
                stage.add(r)
                self.restore_time = self.now()
            elif op == "restoreCancel":
                self.restore = None
            else:
                require(r["confirm"] is True, "confirmation")
                stage.validate(users)
                # If flash fails after the marker, reload before any local or
                # remote operation. Boot completes committed renames first.
                self.recovery_required = True
                commit_restore(stage.rows, stage.seconds)
                self.app.users.users = stage.rows
                self.app.brew_time = stage.seconds
                self.restore = None
                self.recovery_required = False
        elif op == "start":
            self.scan = {"owner": owner, "time": self.now(), "state": "waiting"}
        elif op == "cancel":
            require(self.scan, "expired")
            self.scan = None
        elif op in ("revoke", "removePhone", "phoneName"):
            updated = self.clients.copy()
            key = owner
            if op != "revoke":
                keys = [k for k in updated if phone_id(k) == r["phone"]]
                require(len(keys) == 1, "missing")
                key = keys[0]
            if op == "phoneName":
                validate_name(r["name"])
                updated[key] = r["name"]
            else:
                require(op == "revoke" or (key != owner and r["confirm"] is True), "confirmation")
                del updated[key]
            self.save_clients(updated)
            return
        elif op == "packageCancel":
            require(self.upload, "expired")
            self.cancel_upload()
            return
        elif op == "package":
            require(r["confirm"] is True, "confirmation")
            require(not self.pending, "busy")
            try:
                self.upload, self.pending = module_update.receive(self.upload, owner, r, self.version)
            except Exception:
                self.cancel_upload()
                raise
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
        if op == "package":
            return {"next": self.upload[1] if self.upload else r["size"],
                    "pendingFirmware": self.pending}
