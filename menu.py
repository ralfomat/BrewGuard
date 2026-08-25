from oled import Write, GFX, SSD1306_I2C
from oled.fonts import ubuntu_mono_15, ubuntu_mono_20, bookerly_20


class Menu:
    WIDTH = 128
    HEIGHT = 64

    HEADER_Y = 0
    HEADER_H = 12
    CONTENT_Y = 14
    FOOTER_Y = 51

    def __init__(self, display):
        self.display = display
        self.gfx = GFX(display.width, display.height, display.pixel)
        self.write20 = Write(display, bookerly_20)

    # ---------------------------------------------------------------------
    # Compatibility-safe drawing primitives
    # Uses only display.pixel(), which is known to be available because
    # it is already passed to GFX in the original project.
    # ---------------------------------------------------------------------

    def _hline(self, x, y, width, color=1):
        for px in range(x, x + width):
            self.display.pixel(px, y, color)

    def _vline(self, x, y, height, color=1):
        for py in range(y, y + height):
            self.display.pixel(x, py, color)

    def _rect(self, x, y, width, height, color=1):
        if width <= 0 or height <= 0:
            return

        self._hline(x, y, width, color)
        self._hline(x, y + height - 1, width, color)
        self._vline(x, y, height, color)
        self._vline(x + width - 1, y, height, color)

    def _fill_rect(self, x, y, width, height, color=1):
        if width <= 0 or height <= 0:
            return

        for py in range(y, y + height):
            self._hline(x, py, width, color)

    # ---------------------------------------------------------------------
    # Shared drawing helpers
    # ---------------------------------------------------------------------

    def clear(self):
        self.display.fill(0)

    def show(self):
        self.display.show()

    def draw_header(self, title, right_text=None):
        self.display.text(title, 0, self.HEADER_Y)

        if right_text:
            x = max(0, self.WIDTH - len(right_text) * 8)
            self.display.text(right_text, x, self.HEADER_Y)

        self._hline(0, self.HEADER_H, self.WIDTH, 1)

    def draw_centered_text(self, text, y):
        x = max(0, (self.WIDTH - len(text) * 8) // 2)
        self.display.text(text, x, y)

    def draw_centered_big(self, text, y):
        approx_width = len(text) * 11
        x = max(0, (self.WIDTH - approx_width) // 2)
        self.write20.text(text, x, y)

    def draw_selected_row(self, text, y):
        self._fill_rect(0, y - 2, self.WIDTH, 12, 1)
        self.display.text(text, 5, y, 0)

    def draw_normal_row(self, text, y):
        self.display.text(text, 5, y, 1)

    def draw_progress(self, value, maximum, x=8, y=28, width=112, height=10):
        if maximum <= 0:
            maximum = 1

        value = max(0, min(value, maximum))
        fill_width = int((width - 2) * value / maximum)

        self._rect(x, y, width, height, 1)

        if fill_width > 0:
            self._fill_rect(
                x + 1,
                y + 1,
                fill_width,
                height - 2,
                1
            )

    def draw_footer_actions(self, left=None, right=None, selected=None):
        if left:
            if selected == "left":
                w = max(36, len(left) * 8 + 8)
                self._fill_rect(0, self.FOOTER_Y - 2, w, 13, 1)
                self.display.text(left, 4, self.FOOTER_Y, 0)
            else:
                self.display.text(left, 4, self.FOOTER_Y, 1)

        if right:
            w = max(36, len(right) * 8 + 8)
            x = self.WIDTH - w

            if selected == "right":
                self._fill_rect(x, self.FOOTER_Y - 2, w, 13, 1)
                self.display.text(right, x + 4, self.FOOTER_Y, 0)
            else:
                self.display.text(right, x + 4, self.FOOTER_Y, 1)

    # ---------------------------------------------------------------------
    # Screens
    # ---------------------------------------------------------------------

    def show_main_menu(self):
        self.clear()
        self.draw_header("BrewGuard", "RFID")
        self.draw_centered_big("READY", 18)
        self.draw_centered_text("Tap card to start", 46)
        self.show()

    def show_admin_main_menu(self, selected_option, coffee_count):
        self.clear()
        self.draw_header("BrewGuard", "#{}".format(coffee_count))

        # Two symmetric action cards with safe margins.
        left_x = 4
        right_x = 66
        card_y = 30
        card_w = 58
        card_h = 24

        if selected_option == 0:
            self._fill_rect(left_x, card_y, card_w, card_h, 1)
            self.display.text("BREW", left_x + 13, card_y + 8, 0)

            self._rect(right_x, card_y, card_w, card_h, 1)
            self.display.text("ADMIN", right_x + 9, card_y + 8, 1)
        else:
            self._rect(left_x, card_y, card_w, card_h, 1)
            self.display.text("BREW", left_x + 13, card_y + 8, 1)

            self._fill_rect(right_x, card_y, card_w, card_h, 1)
            self.display.text("ADMIN", right_x + 9, card_y + 8, 0)

        self.show()

    def show_user_main_menu(self, coffee_count):
        self.clear()
        self.draw_header("BrewGuard", "#{}".format(coffee_count))

        self.draw_centered_text("Ready", 19)

        card_x = 24
        card_y = 32
        card_w = 80
        card_h = 24

        self._fill_rect(card_x, card_y, card_w, card_h, 1)
        self.display.text("BREW", card_x + 24, card_y + 8, 0)

        self.show()

    def show_incorrect_nfc(self):
        self.clear()
        self.draw_header("BrewGuard")
        self.draw_centered_big("!", 18)
        self.draw_centered_text("Unknown tag", 42)
        self.draw_centered_text("Try again", 53)
        self.show()

    def show_admin_menu(self, options, start_index, selected_index):
        self.clear()
        self.draw_header("ADMIN")

        y_positions = [17, 29, 41, 53]

        for i, y in enumerate(y_positions):
            index = start_index + i

            if index >= len(options):
                continue

            text = options[index]

            if index == selected_index:
                self.draw_selected_row(text, y)
            else:
                self.draw_normal_row(text, y)

        self.show()

    def show_brewing(self, coffee_number, remaining, total):
        self.clear()
        self.draw_header("BREWING", "#{}".format(coffee_number))

        elapsed = total - remaining
        self.draw_progress(elapsed, total, y=25)

        self.draw_centered_big("{}s".format(remaining), 39)
        self.show()

    def show_coffee_started(self, coffee_count):
        self.clear()
        self.draw_header("BREWING", "#{}".format(coffee_count))
        self.draw_centered_big("START", 22)
        self.show()

    def show_brew_complete(self, coffee_count):
        self.clear()
        self.draw_header("BrewGuard", "#{}".format(coffee_count))
        self.draw_centered_big("DONE", 20)
        self.draw_centered_text("Enjoy your coffee", 48)
        self.show()

    def show_new_user_menu(self):
        self.clear()
        self.draw_header("NEW USER")
        self.draw_centered_text("Tap new RFID tag", 25)
        self.draw_centered_text("Waiting...", 43)
        self.show()

    def show_new_user_registered(self):
        self.clear()
        self.draw_header("NEW USER")
        self.draw_centered_big("OK", 20)
        self.draw_centered_text("User registered", 48)
        self.show()

    def show_set_time_menu(self, brew_time):
        self.clear()
        self.draw_header("BREW TIME")
        self.draw_centered_big("{} s".format(brew_time), 19)
        self.draw_centered_text("UP / DOWN", 42)
        self.draw_footer_actions(right="SAVE", selected="right")
        self.show()

    def show_rf_tag_prompt(self):
        self.clear()
        self.draw_header("RESET USER")
        self.draw_centered_text("Tap RFID tag", 25)
        self.draw_centered_text("Waiting...", 43)
        self.show()

    def show_reset_counter_menu(self, coffee_count, selected_option):
        self.clear()
        self.draw_header("RESET USER", "#{}".format(coffee_count))
        self.draw_centered_text("Reset counter?", 24)

        if selected_option == 0:
            self.draw_footer_actions(
                left="RESET",
                right="BACK",
                selected="left"
            )
        else:
            self.draw_footer_actions(
                left="RESET",
                right="BACK",
                selected="right"
            )

        self.show()

    def show_timeout_message(self):
        self.clear()
        self.draw_header("TIMEOUT")
        self.draw_centered_big("...", 18)
        self.draw_centered_text("No tag detected", 47)
        self.show()

    def show_user_exists_error(self, user_id):
        self.clear()
        self.draw_header("NEW USER")
        self.draw_centered_big("!", 17)
        self.draw_centered_text("Already exists", 41)
        self.draw_centered_text(str(user_id), 52)
        self.show()

    def show_user_added_success(self, user_id):
        self.clear()
        self.draw_header("NEW USER")
        self.draw_centered_big("OK", 17)
        self.draw_centered_text("User added", 41)
        self.draw_centered_text(str(user_id), 52)
        self.show()

    def show_all_users(self, users, start_index):
        self.clear()
        self.draw_header("USERS")

        y_positions = [17, 29, 41, 53]

        for i, y in enumerate(y_positions):
            index = start_index + i

            if index >= len(users):
                continue

            user = users[index]
            text = "{}  #{}".format(user.rf_id, user.coffee_count)
            self.display.text(text[:16], 2, y)

        self.show()

    def show_reset_all_confirmation(self, selected_option):
        self.clear()
        self.draw_header("RESET COUNTERS")
        self.draw_centered_text("Reset all users?", 24)

        if selected_option == 0:
            self.draw_footer_actions(
                left="BACK",
                right="OK",
                selected="left"
            )
        else:
            self.draw_footer_actions(
                left="BACK",
                right="OK",
                selected="right"
            )

        self.show()

    def show_counter_reset(self):
        self.clear()
        self.draw_header("COUNTERS")
        self.draw_centered_big("DONE", 20)
        self.draw_centered_text("All counters reset", 48)
        self.show()

    def show_message(self, message):
        self.clear()
        self.draw_header("BrewGuard")

        lines = message.split("\n")

        for i, line in enumerate(lines[:4]):
            self.display.text(line[:16], 0, 17 + i * 11)

        self.show()
