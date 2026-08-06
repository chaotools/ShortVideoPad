"""
ShortVideoPad 免 App 版主程序。

轻触 A 区 -> 上滑（下一条）；轻触 B 区 -> 下滑（上一条）；
按住任意区 2 秒以上松手 -> 撤销。
"""

import time
import gc
from machine import Pin

from config import (
    DEVICE_NAME, PIN_MOTOR, PIN_SENSOR_NEXT, PIN_SENSOR_PREV,
    ENABLE_OLED, DEBUG_RAW, DEBUG_LOG,
)
from ble_hid import BLEHID
from touchpad import Pad, SwipeController, CMD_NEXT, CMD_PREV, CMD_UNDO

if ENABLE_OLED:
    try:
        from oled_display import StatusDisplay
    except Exception:
        StatusDisplay = None
else:
    StatusDisplay = None


def main():
    gc.collect()

    hid = BLEHID()
    swiper = SwipeController(hid)
    motor = Pin(PIN_MOTOR, Pin.OUT)
    motor.off()
    motor_until = 0

    display = StatusDisplay() if StatusDisplay is not None else None
    last_action = ""

    def feedback():
        nonlocal motor_until
        motor.on()
        motor_until = time.ticks_ms() + 120

    def do_action(label, direction):
        nonlocal last_action
        feedback()
        ok = swiper.swipe(direction)
        last_action = label if ok else "NO BT"
        if DEBUG_LOG:
            print("[ACTION] %s -> %s" % (label, "OK" if ok else "NO BT"))

    def on_trigger(cmd):
        nonlocal last_action
        if cmd == CMD_NEXT:
            do_action("NEXT", "up")
        elif cmd == CMD_PREV:
            do_action("PREV", "down")
        elif cmd == CMD_UNDO:
            feedback()
            ok = swiper.undo()
            last_action = "UNDO" if ok else "NO BT"
            if DEBUG_LOG:
                print("[ACTION] UNDO -> %s" % ("OK" if ok else "NO BT"))

    pads = [
        Pad(PIN_SENSOR_NEXT, "NEXT", CMD_NEXT, on_trigger),
        Pad(PIN_SENSOR_PREV, "PREV", CMD_PREV, on_trigger),
    ]

    print("ShortVideoPad ready: pair phone to '%s'" % DEVICE_NAME)

    last_raw = 0
    while True:
        t = time.ticks_ms()

        for i, pad in enumerate(pads):
            pad.update(pads[1 - i])

        if motor_until and time.ticks_diff(t, motor_until) >= 0:
            motor.off()
            motor_until = 0

        hid.led.value(1 if hid.is_connected() else 0)

        if display is not None:
            display.update(hid.is_connected(), last_action)

        if DEBUG_RAW and time.ticks_diff(t, last_raw) >= 500:
            last_raw = t
            print("[RAW] NEXT=%d PREV=%d" % (pads[0].read(), pads[1].read()))

        time.sleep_ms(5)


if __name__ == "__main__":
    main()
