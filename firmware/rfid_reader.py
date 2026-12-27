from utime import ticks_diff, ticks_ms

import board
from mfrc522 import MFRC522


class RFIDReader:
    REMOVAL_MS = 250

    def __init__(self):
        self.rfid = MFRC522(
            spi_id=board.RFID_SPI, sck=board.RFID_SCK, miso=board.RFID_MISO,
            mosi=board.RFID_MOSI, cs=board.RFID_CS, rst=board.RFID_RST,
        )
        self.present = None
        self.empty_since = None

    def read_card(self):
        # Wake halted tags so a tag held on the antenna remains detectable.
        status, _ = self.rfid.request(self.rfid.REQALL)
        if status == self.rfid.NOTAGERR:
            now = ticks_ms()
            if self.empty_since is None:
                self.empty_since = now
            elif ticks_diff(now, self.empty_since) >= self.REMOVAL_MS:
                self.present = None
            return None

        self.empty_since = None
        if status != self.rfid.OK:
            return None

        status, uid = self.rfid.SelectTagSN()
        if status != self.rfid.OK:
            return None

        self.rfid.halt()
        card_id = int.from_bytes(bytes(uid), "little")
        if card_id == self.present:
            return None
        self.present = card_id
        return card_id
