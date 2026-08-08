"""
双区 FSR 触控状态机 + HID 滑动序列。
"""

import time
from machine import ADC, Pin

from config import (
    PRESS_THRESHOLD, RELEASE_THRESHOLD, DEBOUNCE_MS,
    MIN_TOUCH_MS, REST_MS, COOLDOWN_MS,
    TRIGGER_ON_PRESS, UNDO_ON_LONG_REST, TTP223_LATCH_MODE,
    SWIPE_STEPS, SWIPE_DURATION_MS, PRESS_SETTLE_MS,
    PRESS_HOLD_MS, RELEASE_SETTLE_MS, START_Y_FRAC, END_Y_FRAC,
    DEBUG_LOG,
)

CMD_NEXT = 1
CMD_PREV = 2
CMD_UNDO = 3


class Pad:
    """单个触控区：滤波（ADC 采样自带） + 双阈值迟滞 + 去抖 + 冷却。"""

    def __init__(self, pin, name, cmd, on_trigger):
        self.name = name
        self.cmd = cmd
        self.on_trigger = on_trigger
        self.adc = ADC(Pin(pin))
        self.adc.atten(ADC.ATTN_11DB)

        self.raw_stable = False
        self.pressed = False
        self.stable_since = 0
        self.press_start = 0
        self.last_trigger = 0
        if TTP223_LATCH_MODE:
            # 自锁模式下开机可能处于高电平，先同步状态，避免一开机就误触发
            self.pressed = self.is_pressing()
            self.raw_stable = self.pressed

    def read(self):
        return self.adc.read_u16()

    def is_pressing(self):
        v = self.read()
        threshold = RELEASE_THRESHOLD if self.pressed else PRESS_THRESHOLD
        return v > threshold

    def update(self, other):
        now = self.is_pressing()
        t = time.ticks_ms()

        # 电平变化：进入稳定计时
        if now != self.raw_stable:
            self.raw_stable = now
            self.stable_since = t
            return
        if time.ticks_diff(t, self.stable_since) < DEBOUNCE_MS:
            return

        if TTP223_LATCH_MODE:
            # 自锁模块：每次触摸（上升沿）立即触发，不依赖松手
            if now and not self.pressed:
                self.pressed = True
                self.press_start = t
                if DEBUG_LOG:
                    print("[PAD] %s press (latch)" % self.name)
                if time.ticks_diff(t, self.last_trigger) >= COOLDOWN_MS:
                    self.on_trigger(self.cmd)
                    self.last_trigger = t
            elif not now and self.pressed:
                self.pressed = False
                if DEBUG_LOG:
                    print("[PAD] %s release (latch)" % self.name)
            return

        if now and not self.pressed:
            # 按下稳定
            self.pressed = True
            self.press_start = t
            if DEBUG_LOG:
                print("[PAD] %s pressed" % self.name)
            if (TRIGGER_ON_PRESS and not other.pressed and
                    time.ticks_diff(t, self.last_trigger) >= COOLDOWN_MS):
                self.on_trigger(self.cmd)
                self.last_trigger = t

        elif not now and self.pressed:
            # 松开
            held = time.ticks_diff(t, self.press_start)
            self.pressed = False
            if DEBUG_LOG:
                print("[PAD] %s released held=%dms" % (self.name, held))

            if time.ticks_diff(t, self.last_trigger) < COOLDOWN_MS:
                return
            if TRIGGER_ON_PRESS:
                return
            if MIN_TOUCH_MS <= held <= REST_MS and not other.pressed:
                self.on_trigger(self.cmd)
                self.last_trigger = t
            elif held > REST_MS and UNDO_ON_LONG_REST and not other.pressed:
                self.on_trigger(CMD_UNDO)
                self.last_trigger = t


class SwipeController:
    """把命令转换成 HID 触摸序列：落点 -> 按下 -> 分段移动 -> 抬起。"""

    def __init__(self, hid):
        self.hid = hid
        self.last_direction = None
        self.cx = 32767 // 2

    def swipe(self, direction):
        if not self.hid.is_connected():
            return False
        if direction == "up":
            y0, y1 = int(32767 * START_Y_FRAC), int(32767 * END_Y_FRAC)
        elif direction == "down":
            y0, y1 = int(32767 * END_Y_FRAC), int(32767 * START_Y_FRAC)
        else:
            return False

        try:
            self.hid.send_report(0, self.cx, y0)
            time.sleep_ms(PRESS_SETTLE_MS)
            self.hid.send_report(1, self.cx, y0)
            time.sleep_ms(PRESS_HOLD_MS)

            step_delay = max(1, SWIPE_DURATION_MS // SWIPE_STEPS)
            for i in range(1, SWIPE_STEPS + 1):
                y = int(y0 + (y1 - y0) * i / SWIPE_STEPS)
                if not self.hid.send_report(1, self.cx, y):
                    return False
                time.sleep_ms(step_delay)

            self.hid.send_report(0, self.cx, y1)
            time.sleep_ms(RELEASE_SETTLE_MS)
            self.last_direction = direction
            return True
        except Exception as e:
            if DEBUG_LOG:
                print("[SWIPE] error:", e)
            return False

    def undo(self):
        return self.swipe("down" if self.last_direction == "up" else "up")
