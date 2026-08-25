import uasyncio as asyncio
from machine import Pin, I2C
from oled import Write, GFX, SSD1306_I2C
from oled.fonts import ubuntu_mono_15, ubuntu_mono_20, bookerly_20
from menu import Menu
from rfid_reader import RFIDReader
from user_manager import UserManager
import relay
import utime

FIRMWARE_VERSION = "0.3.4"

# Konfiguration
CONFIG = {
    'WIDTH': 128,
    'HEIGHT': 64,
    'SCL_PIN': 17,
    'SDA_PIN': 16,
    'UP_PIN': 12,
    'DOWN_PIN': 10,
    'ENTER_PIN': 11,
    'RFID_SCK': 2,
    'RFID_MISO': 4,
    'RFID_MOSI': 7,
    'RFID_CS': 5,
    'RFID_RST': 18
}

RFID_POLL_INTERVAL_MS = 75


def read_brew_time():
    try:
        with open('brew_time.txt', 'r') as file:
            brew_time = int(file.read().strip())
            return max(1, min(255, brew_time))
    except (FileNotFoundError, ValueError):
        return 30  # Standardwert, falls die Datei fehlt oder ungültig ist

def save_brew_time(new_brew_time):
    with open('brew_time.txt', 'w') as file:
        file.write(str(new_brew_time))

async def wait_for_rf_tag(rfid_reader, timeout=5000):  # timeout in Millisekunden
    start_time = utime.ticks_ms()
    while utime.ticks_diff(utime.ticks_ms(), start_time) < timeout:
        card_id = await rfid_reader.read_card()
        if card_id:
            return card_id
        await asyncio.sleep_ms(100)
    return None

# Tasterfilter / EMV-Schutz
#
# Active-Low mit Pin.PULL_UP.
#
# Die Taster sind gegen GND verdrahtet:
# - nicht gedrückt = HIGH
# - gedrückt       = LOW
#
# Jeder Taster wird unabhängig bewertet. Störungen auf einem anderen
# GPIO dürfen einen gültigen Tastendruck nicht blockieren.
#
# Ein Tastendruck muss 60 ms stabil LOW sein. Danach wird nur auf das
# stabile Loslassen dieses Tasters gewartet.
BUTTON_SAMPLE_MS = 5
BUTTON_PRESS_SAMPLES = 12       # 12 * 5 ms = 60 ms
BUTTON_RELEASE_SAMPLES = 10     # 10 * 5 ms = 50 ms


async def stable_button_state(button, expected_state, samples):
    """Prüft, ob ein einzelner Taster stabil im erwarteten Zustand bleibt."""
    for _ in range(samples):
        if button.value() != expected_state:
            return False

        await asyncio.sleep_ms(BUTTON_SAMPLE_MS)

    return True


async def wait_for_button_release(button):
    """Wartet auf 50 ms stabiles Loslassen nur dieses Tasters."""
    while True:
        if button.value() == 1:
            if await stable_button_state(
                button,
                1,
                BUTTON_RELEASE_SAMPLES
            ):
                return

        await asyncio.sleep_ms(BUTTON_SAMPLE_MS)


async def button_pressed(buttons):
    while True:
        for button in buttons:
            if button.value() == 0:
                if await stable_button_state(
                    button,
                    0,
                    BUTTON_PRESS_SAMPLES
                ):
                    pressed_button = button

                    # Nur der tatsächlich erkannte Taster muss sauber
                    # losgelassen werden. Andere Eingänge blockieren nicht.
                    await wait_for_button_release(pressed_button)

                    return pressed_button

        await asyncio.sleep_ms(BUTTON_SAMPLE_MS)


async def wait_for_button(buttons, timeout=5000):
    try:
        return await asyncio.wait_for(button_pressed(buttons), timeout / 1000)
    except asyncio.TimeoutError:
        return None

async def wait_for_new_tag(rfid_reader):
    while True:
        new_tag_id = await rfid_reader.read_card()
        if new_tag_id:
            return new_tag_id
        await asyncio.sleep_ms(100)

async def run_brew(user, menu, brew_time):
    """Run one brew cycle with progress UI and relay fail-safe."""
    relay.relay_on()

    try:
        coffee_number = user.coffee_count + 1

        # Update the OLED once per second during brewing.
        for remaining in range(brew_time, 0, -1):
            menu.show_brewing(
                coffee_number=coffee_number,
                remaining=remaining,
                total=brew_time
            )
            await asyncio.sleep(1)

        # Count only successfully completed brew cycles.
        user.increment_coffee_count()
        UserManager.save_users()

        menu.show_brew_complete(user.coffee_count)
        await asyncio.sleep(1)

    finally:
        # Always return the output to the safe state if an exception occurs.
        relay.relay_off()


async def main():
    i2c = I2C(0, scl=Pin(CONFIG['SCL_PIN']), sda=Pin(CONFIG['SDA_PIN']), freq=400000)
    display = SSD1306_I2C(CONFIG['WIDTH'], CONFIG['HEIGHT'], i2c)
    
    menu = Menu(display)
    rfid_reader = RFIDReader(CONFIG)
    user_manager = UserManager()

    up = Pin(CONFIG['UP_PIN'], Pin.IN, Pin.PULL_UP)
    down = Pin(CONFIG['DOWN_PIN'], Pin.IN, Pin.PULL_UP)
    enter = Pin(CONFIG['ENTER_PIN'], Pin.IN, Pin.PULL_UP)

    current_menu = "main"
    admin_main_selected = 0
    
    brew_time = read_brew_time()
    
    admin_menu_options = ["New User", "Reset User", "Show all Users", "Reset Counters", "Set Brew Time", "Back"]
    admin_menu_start = 0
    admin_menu_selected = 0

    while True:
        if current_menu == "main":
            menu.show_main_menu()
            card_id = await rfid_reader.read_card()
            
            if card_id:
                user = user_manager.get_user(card_id)
                if user:
                    if user.privileges == 'admin':
                        current_menu = "admin_main"
                    else:
                        current_menu = "user_main"
                else:
                    menu.show_incorrect_nfc()
                    await asyncio.sleep(2)
            else:
                await asyncio.sleep_ms(RFID_POLL_INTERVAL_MS)
        
        elif current_menu == "admin_main":
            menu.show_admin_main_menu(admin_main_selected, user.coffee_count)
            button = await wait_for_button([up, down, enter])
            
            if button is None:
                current_menu = "main"
                continue
            
            if button == up:
                admin_main_selected = (admin_main_selected - 1) % 2
            elif button == down:
                admin_main_selected = (admin_main_selected + 1) % 2
            elif button == enter:
                if admin_main_selected == 0:  # Start
                    await run_brew(user, menu, brew_time)
                    current_menu = "main"
                else:  # Admin
                    current_menu = "admin_menu"
        
        elif current_menu == "user_main":
            menu.show_user_main_menu(user.coffee_count)
            button = await wait_for_button([enter])
            
            if button is None:
                current_menu = "main"
                continue
            
            if button == enter:
                await run_brew(user, menu, brew_time)
                current_menu = "main"
            
        elif current_menu == "admin_menu":
            menu.show_admin_menu(admin_menu_options, admin_menu_start, admin_menu_selected)
            button = await wait_for_button([up, down, enter])
            
            if button is None:
                current_menu = "main"
                continue
                        
            if button == up:
                admin_menu_selected = (admin_menu_selected - 1) % len(admin_menu_options)
                if admin_menu_selected < admin_menu_start:
                    admin_menu_start = admin_menu_selected
                elif admin_menu_selected >= admin_menu_start + 4:
                    admin_menu_start = admin_menu_selected - 3
            elif button == down:
                admin_menu_selected = (admin_menu_selected + 1) % len(admin_menu_options)
                if admin_menu_selected >= admin_menu_start + 4:
                    admin_menu_start = admin_menu_selected - 3
                elif admin_menu_selected < admin_menu_start:
                    admin_menu_start = admin_menu_selected
                    
            elif button == enter:
                if admin_menu_options[admin_menu_selected] == "New User":
                    menu.show_new_user_menu()
                    new_tag_id = await wait_for_new_tag(rfid_reader)
                    try:
                        result = user_manager.add_user(new_tag_id, 'user')
                        menu.show_user_added_success(new_tag_id)
                    except ValueError as e:
                        menu.show_user_exists_error(new_tag_id)
                    await asyncio.sleep(2)
                    
                elif admin_menu_options[admin_menu_selected] == "Reset User":
                    menu.show_rf_tag_prompt()
                    card_id = await wait_for_rf_tag(rfid_reader)
                    if card_id:
                        current_menu = "reset_counter"
                    else:
                        menu.show_timeout_message()
                        await asyncio.sleep(2)
                        current_menu = "admin_menu"
                
                elif admin_menu_options[admin_menu_selected] == "Show all Users":
                    current_menu = "show_all_users"
                    
                elif admin_menu_options[admin_menu_selected] == "Reset Counters":
                    current_menu = "reset_all_confirmation"
                
                elif admin_menu_options[admin_menu_selected] == "Set Brew Time":
                    current_menu = "set_time"
                
                elif admin_menu_options[admin_menu_selected] == "Back":
                    current_menu = "admin_main"
                    
            
        elif current_menu == "set_time":
            menu.show_set_time_menu(brew_time)
            button = await wait_for_button([up, down, enter])

            if button is None:
                current_menu = "admin_menu"
                continue

            if button == up:
                brew_time = min(255, brew_time + 1)
            elif button == down:
                brew_time = max(1, brew_time - 1)
            elif button == enter:
                save_brew_time(brew_time)
                current_menu = "admin_menu"
                
        elif current_menu == "reset_counter":
            user = user_manager.get_user(card_id)
            if user:
                selected_option = 0  # 0 für "Reset", 1 für "Back"
                while True:
                    menu.show_reset_counter_menu(user.coffee_count, selected_option)
                    button = await wait_for_button([up, down, enter])
                    
                    if button is None:
                        current_menu = "admin_menu"
                        break
                    elif button == up or button == down:
                        selected_option = 1 - selected_option  # Wechselt zwischen 0 und 1
                    elif button == enter:
                        if selected_option == 0:  # Reset
                            user.reset_coffee_count()
                            user_manager.save_users()
                            menu.show_reset_counter_menu(0, selected_option)
                            await asyncio.sleep(1)
                        current_menu = "admin_menu"
                        break
            else:
                menu.show_incorrect_nfc()
                await asyncio.sleep(2)
                current_menu = "admin_menu"
                
                await asyncio.sleep_ms(100)
        
        elif current_menu == "show_all_users":
            users = list(user_manager.users.values())
            start_index = 0
            while True:
                menu.show_all_users(users, start_index)
                button = await wait_for_button([up, down, enter])

                if button is None:
                    current_menu = "admin_menu"
                    break
                elif button == up and start_index > 0:
                    start_index -= 1
                elif button == down and start_index < len(users) - 4:
                    start_index += 1
                elif button == enter:
                    current_menu = "admin_menu"
                    break

        elif current_menu == "reset_all_confirmation":
            selected_option = 0
            while True:
                menu.show_reset_all_confirmation(selected_option)
                button = await wait_for_button([up, down, enter])

                if button is None:
                    current_menu = "admin_menu"
                    break
                elif button == up or button == down:
                    selected_option = 1 - selected_option
                elif button == enter:
                    if selected_option == 0:  # Back
                        current_menu = "admin_menu"
                    else:  # OK
                        for user in user_manager.users.values():
                            user.reset_coffee_count()
                        user_manager.save_users()
                        menu.show_counter_reset()
                        await asyncio.sleep(2)
                        current_menu = "admin_menu"
                    break
        

if __name__ == "__main__":
    asyncio.run(main())

