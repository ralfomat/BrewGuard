from storage import write_snapshot


class User:
    def __init__(self, rf_id, coffee_count, privileges):
        self.rf_id = rf_id
        self.coffee_count = coffee_count
        self.privileges = privileges


class UserManager:
    USERS_FILE = "users.txt"

    def __init__(self):
        self.users = {}

    def add_user(self, rf_id, privileges):
        if rf_id in self.users:
            raise ValueError("User already exists")
        if privileges not in ("admin", "user"):
            raise ValueError("Invalid user role")

        user = User(rf_id, 0, privileges)
        self.users[rf_id] = user
        try:
            self.save_users()
        except OSError:
            del self.users[rf_id]
            raise
        return user

    def load_users(self):
        users = {}
        try:
            with open(self.USERS_FILE) as file:
                for line_number, line in enumerate(file, 1):
                    if not line.strip():
                        continue
                    try:
                        rf_id, count, role = line.strip().split(",")
                        rf_id, count = int(rf_id), int(count)
                        if rf_id < 0 or rf_id in users or count < 0 or role not in ("user", "admin"):
                            raise ValueError("Invalid user record")
                    except ValueError:
                        # A partial load would erase rejected records at the next save.
                        raise OSError("Invalid users.txt entry in line {}".format(line_number))
                    users[rf_id] = User(rf_id, count, role)
        except OSError as exc:
            if not exc.args or exc.args[0] != 2:  # ENOENT on CPython and MicroPython
                raise
        self.users = users

    def save_users(self):
        write_snapshot(
            self.USERS_FILE,
            ("{},{},{}\n".format(user.rf_id, user.coffee_count, user.privileges)
             for user in self.users.values()),
        )

    def get_user(self, rf_id):
        return self.users.get(rf_id)

    def record_brew(self, user):
        user.coffee_count += 1
        try:
            self.save_users()
        except OSError:
            user.coffee_count -= 1
            raise

    def reset_counts(self, users):
        old_counts = [(user, user.coffee_count) for user in users]
        for user, _ in old_counts:
            user.coffee_count = 0
        try:
            self.save_users()
        except OSError:
            for user, count in old_counts:
                user.coffee_count = count
            raise
