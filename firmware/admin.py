"""Local and mobile administrators share the same validated mutations."""
from storage import write_snapshot
from user_manager import validate_name


class Invalid(ValueError):
    pass


class Admin:
    def __init__(self, app):
        self.app = app

    def change(self, actor, op, uid=None, name="", role="user", seconds=None, confirm=False):
        if actor != "admin":
            raise Invalid("forbidden")
        users = self.app.users
        if op == "duration":
            if type(seconds) is not int or not 1 <= seconds <= 255:
                raise Invalid("duration")
            write_snapshot("brew_time.txt", (str(seconds),))
            self.app.brew_time = seconds
            return
        if op in ("reset", "resetAll", "delete") and confirm is not True:
            raise Invalid("confirmation")
        if op == "resetAll":
            users.reset_counts(users.users.values())
            return
        if type(uid) is not int or not 0 <= uid < (1 << 80):
            raise Invalid("id")
        user = users.get_user(uid)
        if op in ("create", "edit"):
            if role not in ("admin", "user"):
                raise Invalid("role")
            try:
                validate_name(name)
            except ValueError:
                raise Invalid("name")
        if op == "create":
            if user:
                raise Invalid("duplicate")
            users.add_user(uid, role, name)
            return
        if not user:
            raise Invalid("missing")
        if op == "reset":
            users.reset_counts((user,))
            return
        if op not in ("delete", "edit"):
            raise Invalid("unknown")
        if user.privileges == "admin" and (op == "delete" or role != "admin"):
            if sum(u.privileges == "admin" for u in users.users.values()) <= 1:
                raise Invalid("last_admin")
        users.replace_user(user, name, role, op == "delete")
