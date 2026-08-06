"""可选 0.96" SSD1306 OLED 状态显示（不装 OLED 也能运行）。"""

import time
from machine import Pin, SoftI2C
import framebuf

from config import OLED_WIDTH, OLED_HEIGHT, OLED_SCL, OLED_SDA


class SSD1306:
    def __init__(self, i2c, addr=0x3C):
        self.i2c = i2c
        self.addr = addr
        self.width = OLED_WIDTH
        self.height = OLED_HEIGHT
        self.buffer = bytearray(self.width * self.height // 8)
        self.fb = framebuf.FrameBuffer(
            self.buffer, self.width, self.height, framebuf.MONO_VLSB)
        self._init_display()

    def _cmd(self, cmd):
        self.i2c.writeto(self.addr, b'\x00' + bytes([cmd]))

    def _init_display(self):
        for cmd in (0xAE, 0xD5, 0x80, 0xA8, 0x3F, 0xD3, 0x00, 0x40,
                    0x8D, 0x14, 0x20, 0x00, 0xA1, 0xC8, 0xDA, 0x12,
                    0x81, 0xCF, 0xD9, 0xF1, 0xDB, 0x40, 0xA4, 0xA6, 0xAF):
            self._cmd(cmd)
        self.fill(0)
        self.show()

    def fill(self, color):
        self.fb.fill(color)

    def text(self, s, x, y):
        self.fb.text(s, x, y, 1)

    def show(self):
        for page in range(self.height // 8):
            self._cmd(0xB0 + page)
            self._cmd(0x00)
            self._cmd(0x10)
            start = page * self.width
            self.i2c.writeto(
                self.addr, b'\x40' + self.buffer[start:start + self.width])


class StatusDisplay:
    def __init__(self):
        self.available = False
        try:
            self.i2c = SoftI2C(scl=Pin(OLED_SCL), sda=Pin(OLED_SDA), freq=400000)
            if 0x3C in self.i2c.scan():
                self.oled = SSD1306(self.i2c)
                self.available = True
        except Exception:
            self.available = False
        self._last = None
        self._last_at = 0

    def update(self, bt_ok, action):
        if not self.available:
            return
        now = time.ticks_ms()
        line2 = action or ""
        if line2 == self._last and time.ticks_diff(now, self._last_at) < 200:
            return
        self._last = line2
        self._last_at = now
        try:
            self.oled.fill(0)
            self.oled.text("BT:" + ("OK" if bt_ok else "OFF"), 0, 0)
            self.oled.text(line2, 0, 20)
            self.oled.show()
        except Exception:
            self.available = False
