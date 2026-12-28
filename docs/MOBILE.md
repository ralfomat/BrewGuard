# Mobile management on Pico 2 W

Firmware 0.5.1 is a hardware acceptance candidate. Operate on a test bench with the machine disconnected until physical validation is complete. Use a current official Pico 2 W MicroPython build with network, mbedTLS server sockets, SHA-256, os.urandom and LittleFS. Local-only setups need no keys. The target board has Wi-Fi and Bluetooth, this interface uses Wi-Fi only.

## Direct Wi-Fi without a router

The Pico 2 W can host an independent password-protected network. No home SSID or internet service is required. Only one Wi-Fi mode runs at a time. Existing wifi.json files without a mode still select station mode. Failed station connections never open a hotspot.

Start with BrewGuard 0.5.0 or later already installed. For a fresh install follow steps 1 and 2 below first. Stop brewing, disconnect the machine, back up the filesystem privately and close any USB console. Use the private directory that holds this board's device.der and device.key. For a new identity use a path that does not exist. Install cryptography and mpremote on the PC if missing. From the firmware repository in PowerShell run

```powershell
mpremote connect list
$dir = "$HOME\BrewGuardPrivate"
py tools/mobile/provision.py "$dir" --ap
```

Choose a unique hotspot password twice (12–63 printable ASCII characters without spaces). Record the printed network name and certificate fingerprint. Keep wifi-ap.json private. The utility reuses a matching key pair and leaves the original wifi.json untouched on the PC. An existing wifi-ap.json is never overwritten. To rotate the hotspot password, move the previous wifi-ap.json to a private backup first.

Check the USB port and replace COM4 below as needed. Only proceed after successful provisioning. This replaces the two firmware modules and network files on the Pico, keeping users.txt, brew_time.txt and phones.json. Make sure the identity matches this device. The device reads the selected configuration under the name wifi.json.

```powershell
mpremote connect COM4 cp firmware/wireless.py firmware/main.py "$dir\device.der" "$dir\device.key" : + cp "$dir\wifi-ap.json" :wifi.json + reset
```

1. Select the printed BrewGuard-XXXXXX SSID in phone Wi-Fi settings. Enter the hotspot password and stay connected even if the OS reports no internet. The AP remains active while the device is powered. It does not provide internet routing.
2. In the app select Device → Pair device and enter the Pico IP (normally 192.168.4.1) and fingerprint. On the controller scan the admin tag and choose Admin tools → Pair phone. The OLED shows the actual address and a separate one-time pairing code. Enter the code within 60 seconds. If already paired with this certificate, use the saved device's Change address action instead.
3. Check that the SSID is password protected, incorrect passwords fail, DHCP works, and the app reconnects after a power cycle. Verify local operation with the phone disconnected. Host tests use radio doubles. RF, DHCP and TLS on a physical Pico still need acceptance.

To switch back to an existing LAN, restore the original wifi.json by USB and reset. To disable wireless management, remove wifi.json from the board and power cycle. Replacing a file is not a secure erase of flash. Preserve the private key and use a trusted USB connection.

## Upgrade without losing counts

1. Stop brewing and use a trusted USB console. Copy the full filesystem, including users.txt, brew_time.txt, existing keys and phones.json if present, to private storage. Save the original UF2 version. Verify the backup by reading it back. Record total and admin counts. Never upload example user files.
2. Upload firmware/ contents to the device root, preserving runtime files and lib/oled. Do not format flash. Boot without wifi.json first. Confirm the local admin list, first tag and brew time. Unnamed decimal UID,count,role records upgrade to an empty name in RAM, with no flash rewrite. A name adds a fourth field v2: followed by lowercase hexadecimal UTF-8, max 64 bytes before encoding. This keeps ASCII writes and one atomic rename per snapshot. Bad or duplicate rows stop loading. Correct the original file offline before retrying. A .tmp file alone never replaces the authoritative file.
3. On a private workstation install Python 3.12 and run `py -m pip install -U cryptography`. Use a new directory outside Git and cloud sync, accessible only to your account. From this checkout run `py tools/mobile/provision.py "$HOME\BrewGuardPrivate"`. Enter the Wi-Fi network and password locally. For multiple devices set distinct --host and --name values. Save the printed certificate fingerprint for secure transfer to the phone.
4. Via USB copy device.der and device.key, then wifi.json last, to the Pico root. Reset. These files contain private data. Never print them to logs. Use the same secured LAN and allow TCP 8443 only there. Do not forward the port.
5. On the phone select Device → Pair device. Use brewguard.local, a custom hostname or the DHCP IPv4 address. Enter the complete SHA-256 fingerprint from USB setup. Scan the admin tag and choose Admin tools → Pair phone (below Back). Enter the six-digit OLED code within 60 seconds. Three wrong guesses close the window. OK cancels. Pairing grants full administrator access. Use Device → Revoke access to remove one phone or Admin tools → Revoke phones on the device to revoke all. Local removal alone leaves the credential valid.
6. Verify counts, roles and duration, add a spare tag and confirm a local brew with the machine disconnected. Remote management pauses during local interaction and brewing. The app can show offline until the reader returns to Ready.

## Recovery and maintenance

The provisioned certificate lasts two years. To rotate or recover from compromise revoke phones, replace identity files over USB, reset and pair again. Protect physical access to flash and REPL. Keep secrets out of ordinary backups. Removing wifi.json and resetting disables wireless management.

To downgrade, first back up the latest filesystem. Legacy firmware cannot read v2. Convert a **copy** of each current row by retaining the first three comma-separated fields, preserving order and decimal text. Check line counts, each UID, count, role and overall totals against the current snapshot before transferring the copy. Keep the original with names. Restore compatible firmware and current brew_time.txt. Restoring an old data backup directly would discard later coffees.

## Approved module update

Back up the active module and data. Review a single compatible .py file under 64 KiB. Only main, menu, buttons, rfid_reader, admin, mobile_api, wireless and user_manager are eligible. On the trusted workstation run `py tools/mobile/provision.py "$HOME\BrewGuardPrivate" --approve firmware/menu.py` for example. Copy only approved.json by USB. Transfer the exact file unchanged to the phone. Select Device → Send firmware module, choose the file and confirm. The Pico checks the SHA-256 digest of the staged data against the offline grant, consumes the grant and atomically replaces one module. Restart manually. A failed transfer can be restarted from offset zero. Check the installed file over USB after an ambiguous response. Reissue a grant only after checking the active version. Restore a known good module over USB if startup fails. Keep multi-file migrations and UF2 flashing on USB. There is no remote reboot or autonomous OTA installer.

## Tests

Run `py -B -m unittest discover -s tests -v` with cryptography installed. To exercise the API without hardware run `py -B tools/mobile/simulator.py`. The process listens only on 127.0.0.1:8443, prints a disposable fingerprint and code, and synthesizes a tag on enrollment. Stop with Ctrl+C. See the app repository's docs/API.md, SECURITY_MODEL.md and HARDWARE_TEST_PLAN.md.
