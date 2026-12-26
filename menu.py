from oled import Write
from oled.fonts import ubuntu_20


class Menu:
    """Monochrome screens with a common header, content area and action row."""

    def __init__(self, display):
        self.display = display
        self.large = Write(display, ubuntu_20)

    def start(self, title, status=""):
        self.display.fill(0)
        if status:
            self.display.text(status, 125 - len(status) * 8, 2)
        available = 15 - len(status)
        self.display.text(title[:available], 3, 2)
        self.display.hline(0, 12, 128, 1)

    def center(self, text, y):
        text = text[:16]
        self.display.text(text, (128 - len(text) * 8) // 2, y)

    def headline(self, text, y=19):
        glyphs = self.large.font
        width = sum(glyphs.get(ord(char), glyphs[63])[0] for char in text)
        self.large.text(text, max(0, (128 - width) // 2), y, color=1)

    def footer(self, text):
        self.display.hline(0, 51, 128, 1)
        self.center(text, 55)
        self.display.show()

    def notice(self, title, heading, detail):
        self.start(title)
        self.headline(heading)
        self.center(detail, 47)
        self.display.show()

    def show_main_menu(self):
        self.start("BrewGuard", "RFID")
        self.headline("Ready")
        self.footer("Tap your tag")

    def show_user_main_menu(self, count):
        self.start("BrewGuard")
        self.headline("Brew coffee")
        self.center("Brews: {}".format(count), 42)
        self.footer("OK to start")

    def options(self, title, items, selected):
        self.start(title, "{}/{}".format(selected + 1, len(items)))
        first = max(0, min(selected - 1, len(items) - 3))
        for index in range(first, min(first + 3, len(items))):
            y = 16 + (index - first) * 11
            active = index == selected
            if active:
                self.display.fill_rect(3, y, 122, 10, 1)
            self.display.text(items[index][:14], 8, y + 1, int(not active))
        self.footer("UP DOWN    OK")

    def show_brewing(self, count, remaining, total):
        self.start("Brewing", "#{}".format(count)[-7:])
        self.headline("{} s".format(remaining))
        self.display.rect(5, 43, 118, 6, 1)
        fill = 116 * (total - remaining) // total
        if fill:
            self.display.fill_rect(6, 44, fill, 4, 1)
        self.footer("Please wait")

    def show_brew_complete(self, count):
        self.notice("BrewGuard", "Done", "Brews: {}".format(count))

    def show_set_time_menu(self, seconds):
        self.start("Brew time")
        self.headline("{} s".format(seconds))
        self.center("UP / DOWN", 42)
        self.footer("OK to save")

    def show_tag_prompt(self, title):
        self.start(title)
        self.headline("Scan tag")
        self.footer("OK to cancel")

    def show_all_users(self, users, index):
        self.start("Users", "{}/{}".format(index + 1, len(users)) if users else "")
        if users:
            user = users[index]
            uid = str(user.rf_id)
            self.center(uid[:16], 16)
            if uid[16:]:
                self.center(uid[16:], 25)
            self.center("Brews: {}".format(user.coffee_count), 35)
            self.center(user.privileges.upper(), 43)
        else:
            self.center("No users", 29)
        self.footer("UP DOWN    OK")
