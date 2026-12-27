from binascii import hexlify, unhexlify
from storage import write_snapshot


def validate_name(name):
    if (type(name) is not str or len(name.encode()) > 64 or name.strip() != name
            or any(ord(c) < 32 or 127 <= ord(c) <= 159 or
                   0x202a <= ord(c) <= 0x202e or 0x2066 <= ord(c) <= 0x2069
                   for c in name)):
        raise ValueError("Invalid name")


class User:
    def __init__(self, rf_id, coffee_count, privileges, name=""):
        self.rf_id = rf_id
        self.coffee_count = coffee_count
        self.privileges = privileges
        self.name = name

    def line(self):
        suffix = ",v2:" + hexlify(self.name.encode()).decode() if self.name else ""
        return "{},{},{}{}\n".format(self.rf_id, self.coffee_count, self.privileges, suffix)


class UserManager:
    USERS_FILE = "users.txt"

    def __init__(self):
        self.users = {}

    def add_user(self, rf_id, privileges, name=""):
        if rf_id in self.users:
            raise ValueError("User already exists")
        if privileges not in ("admin", "user"):
            raise ValueError("Invalid user role")
        validate_name(name)
        user = User(rf_id, 0, privileges, name)
        self.users[rf_id] = user
        try:
            self.save_users()
        except Exception:
            del self.users[rf_id]
            raise
        return user

    def replace_user(self, user, name, role, remove):
        # Commit a replacement map, keeping the complete old map for rollback.
        old = self.users
        updated = old.copy()
        if remove:
            del updated[user.rf_id]
        else:
            updated[user.rf_id] = User(user.rf_id, user.coffee_count, role, name)
        self.users = updated
        try:
            self.save_users()
        except Exception:
            self.users = old
            raise

    def load_users(self):
        users = {}
        try:
            with open(self.USERS_FILE) as file:
                for number, line in enumerate(file, 1):
                    if not line.strip():
                        continue
                    try:
                        fields = line.strip().split(",")
                        name = ""
                        if len(fields) == 4:
                            field = fields.pop()
                            if not field.startswith("v2:") or not 3 < len(field) <= 131:
                                raise ValueError()
                            name = unhexlify(field[3:]).decode()
                            validate_name(name)
                            if hexlify(name.encode()).decode() != field[3:]:
                                raise ValueError()
                        rf_id, count, role = fields
                        rf_id, count = int(rf_id), int(count)
                        if rf_id < 0 or rf_id in users or count < 0 or role not in ("user", "admin"):
                            raise ValueError()
                    except (ValueError, TypeError):
                        raise OSError("Invalid users.txt entry in line {}".format(number))
                    users[rf_id] = User(rf_id, count, role, name)
        except OSError as exc:
            if not exc.args or exc.args[0] != 2:
                raise
        self.users = users

    def save_users(self):
        write_snapshot(self.USERS_FILE, (user.line() for user in self.users.values()))

    def get_user(self, rf_id):
        return self.users.get(rf_id)

    def record_brew(self, user):
        user.coffee_count += 1
        try:
            self.save_users()
        except Exception:
            user.coffee_count -= 1
            raise

    def reset_counts(self, users):
        old_counts = [(user, user.coffee_count) for user in users]
        for user, _ in old_counts:
            user.coffee_count = 0
        try:
            self.save_users()
        except Exception:
            for user, count in old_counts:
                user.coffee_count = count
            raise
