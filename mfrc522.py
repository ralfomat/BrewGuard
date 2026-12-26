from machine import Pin, SPI
from os import uname
from utime import sleep_ms, ticks_add, ticks_diff, ticks_ms
 
 
class MFRC522:
 
    DEBUG = False
    OK = 0
    NOTAGERR = 1
    ERR = 2
 
    REQIDL = 0x26
    REQALL = 0x52
    AUTHENT1A = 0x60
    AUTHENT1B = 0x61
  
    PICC_ANTICOLL1 = 0x93
    PICC_ANTICOLL2 = 0x95
    PICC_ANTICOLL3 = 0x97
  
 
    def __init__(self, sck, mosi, miso, rst, cs,baudrate=1000000,spi_id=0):
 
        self.sck = Pin(sck, Pin.OUT)
        self.mosi = Pin(mosi, Pin.OUT)
        self.miso = Pin(miso)
        self.rst = Pin(rst, Pin.OUT, value=0)
        self.cs = Pin(cs, Pin.OUT, value=1)
 
        self._tx = bytearray(2)
        self._address = memoryview(self._tx)[:1]
        self._rx = bytearray(1)
        
        board = uname()[0]
 
        if board == 'WiPy' or board == 'LoPy' or board == 'FiPy':
            self.spi = SPI(0)
            self.spi.init(SPI.MASTER, baudrate=1000000, pins=(self.sck, self.mosi, self.miso))
        elif (board == 'esp8266') or (board == 'esp32'):
            self.spi = SPI(baudrate=100000, polarity=0, phase=0, sck=self.sck, mosi=self.mosi, miso=self.miso)
            self.spi.init()
        elif board == 'rp2':
            self.spi = SPI(spi_id,baudrate=baudrate,sck=self.sck, mosi= self.mosi, miso= self.miso)
        else:
            raise RuntimeError("Unsupported platform")
 
        sleep_ms(1)
        self.rst.value(1)
        sleep_ms(10)
        self.init()
 
    def _wreg(self, reg, val):
 
        self._tx[0] = (reg << 1) & 0x7e
        self._tx[1] = val & 0xff
        self.cs.value(0)
        try:
            self.spi.write(self._tx)
        finally:
            self.cs.value(1)
 
    def _rreg(self, reg):
 
        self._tx[0] = ((reg << 1) & 0x7e) | 0x80
        self.cs.value(0)
        try:
            self.spi.write(self._address)
            self.spi.readinto(self._rx)
        finally:
            self.cs.value(1)
        return self._rx[0]
 
    def _sflags(self, reg, mask):
        self._wreg(reg, self._rreg(reg) | mask)
 
    def _cflags(self, reg, mask):
        self._wreg(reg, self._rreg(reg) & (~mask))
 
    def _tocard(self, cmd, send):
        if cmd == 0x0E:
            irq_en = 0x12
            wait_irq = 0x10
        elif cmd == 0x0C:
            irq_en = 0x77
            wait_irq = 0x30
        else:
            return self.ERR, [], 0
 
        self._wreg(0x02, irq_en | 0x80)
        self._wreg(0x01, 0x00)
        self._wreg(0x04, 0x7F)
        self._wreg(0x0A, 0x80)
 
        for c in send:
            self._wreg(0x09, c)
        self._wreg(0x01, cmd)
 
        if cmd == 0x0C:
            self._sflags(0x0D, 0x80)
 
        deadline = ticks_add(ticks_ms(), 35)
        try:
            while True:
                irq = self._rreg(0x04)
                if irq & (wait_irq | 0x03):
                    break
                if ticks_diff(deadline, ticks_ms()) <= 0:
                    raise OSError("MFRC522 command timeout")
        finally:
            if cmd == 0x0C:
                self._cflags(0x0D, 0x80)

        errors = self._rreg(0x06)
        # A floating MISO can read as all ones, including TimerIRq.
        if irq == 0xFF or errors & 0xC0:
            raise OSError("MFRC522 hardware error")
        if irq & 0x02 or errors & 0x1F:
            return self.ERR, [], 0
        if irq & 0x01:
            return self.NOTAGERR, [], 0
        if cmd == 0x0E:
            return self.OK, [], 0

        count = self._rreg(0x0A)
        if not 1 <= count <= 64:
            return self.ERR, [], 0
        last_bits = self._rreg(0x0C) & 0x07
        bits = (count - 1) * 8 + (last_bits or 8)
        data = [self._rreg(0x09) for _ in range(min(count, 16))]
        return self.OK, data, bits
 
    def _crc(self, data):
 
        self._wreg(0x01, 0x00)
        self._wreg(0x05, 0x04)
        self._wreg(0x0A, 0x80)
 
        for c in data:
            self._wreg(0x09, c)
 
        self._wreg(0x01, 0x03)
 
        deadline = ticks_add(ticks_ms(), 15)
        while not self._rreg(0x05) & 0x04:
            if ticks_diff(deadline, ticks_ms()) <= 0:
                self._wreg(0x01, 0x00)
                raise OSError("MFRC522 CRC timeout")
        self._wreg(0x01, 0x00)
 
        return [self._rreg(0x22), self._rreg(0x21)]
 
    def init(self):
 
        self.reset()
        self._wreg(0x2A, 0x8D)
        self._wreg(0x2B, 0x3E)
        self._wreg(0x2D, 30)
        self._wreg(0x2C, 0)
        self._wreg(0x15, 0x40)
        self._wreg(0x11, 0x3D)
        self.antenna_on()
 
    def reset(self):
        self._wreg(0x01, 0x0F)
        sleep_ms(2)
        deadline = ticks_add(ticks_ms(), 50)
        while self._rreg(0x01) & 0x10:
            if ticks_diff(deadline, ticks_ms()) <= 0:
                raise OSError("MFRC522 reset timeout")
            sleep_ms(1)
        if self._rreg(0x37) in (0x00, 0xFF):
            raise OSError("MFRC522 did not respond")
 
    def antenna_on(self, on=True):
 
        if on:
            self._sflags(0x14, 0x03)
        else:
            self._cflags(0x14, 0x03)
 
    def request(self, mode):
 
        self._wreg(0x0D, 0x07)
        (stat, recv, bits) = self._tocard(0x0C, [mode])
 
        if stat == self.OK and bits != 0x10:
            stat = self.ERR
 
        return stat, bits

    def halt(self):
        self._wreg(0x0D, 0)
        frame = [0x50, 0x00]
        self._tocard(0x0C, frame + self._crc(frame))
  
    def anticoll(self,anticolN):
 
        ser_chk = 0
        ser = [anticolN, 0x20]
 
        self._wreg(0x0D, 0x00)
        (stat, recv, bits) = self._tocard(0x0C, ser)
 
        if stat == self.OK:
            if len(recv) == 5 and bits == 40:
                for i in range(4):
                    ser_chk = ser_chk ^ recv[i]
                if ser_chk != recv[4]:
                    stat = self.ERR
            else:
                stat = self.ERR
 
        return stat, recv
 
    
    def _select_sak(self, serial, cascade):
        frame = [cascade, 0x70] + serial
        status, response, bits = self._tocard(0x0C, frame + self._crc(frame))
        if status == self.OK and bits == 24 and len(response) == 3:
            if response[1:] == self._crc(response[:1]):
                return response[0]
        return None

    def PcdSelect(self, serNum, anticolN):
        return int(self._select_sak(serNum, anticolN) is not None)

    def SelectTag(self, uid):
        byte5 = 0
        
        #(status,puid)= self.anticoll(self.PICC_ANTICOLL1)
        #print("uid",uid,"puid",puid)
        for i in uid:
            byte5 = byte5 ^ i
        puid = uid + [byte5]
        
        if self.PcdSelect(puid,self.PICC_ANTICOLL1) == 0:
            return (self.ERR,[])
        return (self.OK , uid)
        
    def tohexstring(self,v):
        s="["
        for i in v:
            if i != v[0]:
                s = s+ ", "
            s=s+ "0x{:02X}".format(i)
        s= s+ "]"
        return s
        
  
            
    
    def SelectTagSN(self):
        uid = []
        for cascade in (self.PICC_ANTICOLL1, self.PICC_ANTICOLL2, self.PICC_ANTICOLL3):
            status, serial = self.anticoll(cascade)
            if status != self.OK:
                return self.ERR, []
            sak = self._select_sak(serial, cascade)
            if sak is None:
                return self.ERR, []
            if not sak & 0x04:
                return self.OK, uid + serial[:4]
            if serial[0] != 0x88:
                return self.ERR, []
            uid.extend(serial[1:4])
        return self.ERR, []

    def auth(self, mode, addr, sect, ser):
        return self._tocard(0x0E, [mode, addr] + sect + ser[:4])[0]
    
    def authKeys(self,uid,addr,keyA=None, keyB=None):
        status = self.ERR
        if keyA is not None:
            status = self.auth(self.AUTHENT1A, addr, keyA, uid)
        elif keyB is not None:
            status = self.auth(self.AUTHENT1B, addr, keyB, uid)
        return status
       
 
    def stop_crypto1(self):
        self._cflags(0x08, 0x08)
 
    def read(self, addr):
 
        data = [0x30, addr]
        data += self._crc(data)
        (stat, recv, _) = self._tocard(0x0C, data)
        return stat, recv
 
    def write(self, addr, data):
 
        buf = [0xA0, addr]
        buf += self._crc(buf)
        (stat, recv, bits) = self._tocard(0x0C, buf)
 
        if not (stat == self.OK) or not (bits == 4) or not ((recv[0] & 0x0F) == 0x0A):
            stat = self.ERR
        else:
            buf = []
            for i in range(16):
                buf.append(data[i])
            buf += self._crc(buf)
            (stat, recv, bits) = self._tocard(0x0C, buf)
            if not (stat == self.OK) or not (bits == 4) or not ((recv[0] & 0x0F) == 0x0A):
                stat = self.ERR
        return stat
 
 
    def writeSectorBlock(self,uid, sector, block, data, keyA=None, keyB = None):
        absoluteBlock =  sector * 4 + (block % 4)
        if absoluteBlock > 63 :
            return self.ERR
        if len(data) != 16:
            return self.ERR
        if self.authKeys(uid,absoluteBlock,keyA,keyB) == self.OK:
            return self.write(absoluteBlock, data)
        return self.ERR
 
    def readSectorBlock(self,uid ,sector, block, keyA=None, keyB = None):
        absoluteBlock =  sector * 4 + (block % 4)
        if absoluteBlock > 63 :
            return self.ERR, None
        if self.authKeys(uid,absoluteBlock,keyA,keyB) == self.OK:
            return self.read(absoluteBlock)
        return self.ERR, None
 
    def MFRC522_DumpClassic1K(self,uid, Start=0, End=64, keyA=None, keyB=None):
        for absoluteBlock in range(Start,End):
            status = self.authKeys(uid,absoluteBlock,keyA,keyB)
            # Check if authenticated
            print("{:02d} S{:02d} B{:1d}: ".format(absoluteBlock, absoluteBlock//4 , absoluteBlock % 4),end="")
            if status == self.OK:                    
                status, block = self.read(absoluteBlock)
                if status == self.ERR:
                    break
                else:
                    for value in block:
                        print("{:02X} ".format(value),end="")
                    print("  ",end="")
                    for value in block:
                        if (value > 0x20) and (value < 0x7f):
                            print(chr(value),end="")
                        else:
                            print('.',end="")
                    print("")
            else:
                break
        if status == self.ERR:
            print("Authentication error")
            return self.ERR
        return self.OK
