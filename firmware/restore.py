"""Bounded restore session. No live changes until the explicit commit."""
from admin import Invalid
from user_manager import User, validate_name

MAX_TAGS = 256


class Restore:
    def __init__(self, owner, request):
        self.owner = owner
        self.count = request["count"]
        self.seconds = request["seconds"]
        self.rows = {}
        if type(self.count) is not int or not 1 <= self.count <= MAX_TAGS:
            raise Invalid("capacity")
        if type(self.seconds) is not int or not 1 <= self.seconds <= 255:
            raise Invalid("duration")

    def add(self, r):
        if (type(r["offset"]) is not int or r["offset"] != len(self.rows)
                or len(self.rows) >= self.count):
            raise Invalid("conflict")
        uid, count = r["id"], r["count"]
        if (type(uid) is not str or not 1 <= len(uid) <= 25
                or str(int(uid)) != uid or not 0 <= int(uid) < (1 << 80)):
            raise Invalid("id")
        if int(uid) in self.rows:
            raise Invalid("duplicate")
        if (r["role"] not in ("admin", "user") or type(count) is not int
                or not 0 <= count <= 0x7fffffff):
            raise Invalid("invalid")
        validate_name(r["name"])
        self.rows[int(uid)] = User(int(uid), count, r["role"], r["name"])

    def validate(self, current):
        if len(self.rows) != self.count:
            raise Invalid("conflict")
        # A known physical admin tag must remain usable after the import.
        if not any(u.privileges == "admin" and uid in current and
                   current[uid].privileges == "admin" for uid, u in self.rows.items()):
            raise Invalid("last_admin")
