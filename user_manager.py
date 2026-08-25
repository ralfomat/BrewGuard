import os


class User:
    def __init__(self, rf_id, coffee_count, privileges):
        self.rf_id = rf_id
        self.coffee_count = coffee_count
        self.privileges = privileges

    def increment_coffee_count(self):
        self.coffee_count += 1

    def reset_coffee_count(self):
        self.coffee_count = 0


class UserManager:
    users = {}
    USERS_FILE = "users.txt"
    TEMP_FILE = "users.tmp"

    @classmethod
    def is_id_in_users_file(cls, user_id):
        return user_id in cls.users

    @classmethod
    def add_user(cls, rf_id, privileges):
        if rf_id in cls.users:
            raise ValueError("Fehler: Benutzer-ID {} existiert bereits.".format(rf_id))

        new_user = User(rf_id, 0, privileges)
        cls.users[rf_id] = new_user
        cls.save_users()
        return "Benutzer-ID {} erfolgreich hinzugefügt.".format(rf_id)

    @classmethod
    def load_users(cls):
        cls.users.clear()

        try:
            with open(cls.USERS_FILE, "r") as f:
                for line_number, line in enumerate(f, 1):
                    line = line.strip()

                    if not line:
                        continue

                    try:
                        rf_id, coffee_count, privileges = line.split(",")
                        rf_id = int(rf_id)
                        coffee_count = int(coffee_count)

                        if privileges not in ("user", "admin"):
                            raise ValueError("invalid privileges")

                        cls.users[rf_id] = User(rf_id, coffee_count, privileges)

                    except (ValueError, TypeError):
                        print(
                            "Invalid users.txt entry in line {}: {}".format(
                                line_number, line
                            )
                        )

        except OSError:
            print("Error loading users file")

    @classmethod
    def save_users(cls):
        try:
            with open(cls.TEMP_FILE, "w") as f:
                for user in cls.users.values():
                    f.write(
                        "{},{},{}\n".format(
                            user.rf_id,
                            user.coffee_count,
                            user.privileges
                        )
                    )

            # Best-effort atomic-style replacement for MicroPython filesystems.
            try:
                os.remove(cls.USERS_FILE)
            except OSError:
                pass

            os.rename(cls.TEMP_FILE, cls.USERS_FILE)

        except OSError as exc:
            print("Error saving users:", exc)

            try:
                os.remove(cls.TEMP_FILE)
            except OSError:
                pass

    @classmethod
    def get_user(cls, rf_id):
        return cls.users.get(rf_id)


UserManager.load_users()
