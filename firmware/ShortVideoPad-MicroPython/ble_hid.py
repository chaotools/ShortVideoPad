"""
BLE HID 触摸屏服务。

报告描述符与 8 字节触摸报告结构来自 TouchBot-ESP32
(github.com/miaokingsoft/TouchBot-ESP32)，已在安卓上验证可用。
"""

import bluetooth
import json
import struct
from machine import Pin

from config import DEVICE_NAME, APPEARANCE, PIN_LED

# HID 报告描述符：单点绝对坐标触摸屏
_HID_REPORT_DESCRIPTOR = bytes([
    0x05, 0x0D, 0x09, 0x04, 0xA1, 0x01, 0x09, 0x54, 0x15, 0x00, 0x25, 0x01,
    0x75, 0x08, 0x95, 0x01, 0x81, 0x02, 0x09, 0x55, 0x15, 0x00, 0x25, 0x01,
    0x75, 0x08, 0x95, 0x01, 0x81, 0x02, 0x05, 0x0D, 0x09, 0x22, 0xA1, 0x02,
    0x09, 0x51, 0x15, 0x00, 0x25, 0x01, 0x75, 0x08, 0x95, 0x01, 0x81, 0x02,
    0x09, 0x42, 0x15, 0x00, 0x25, 0x01, 0x75, 0x01, 0x95, 0x01, 0x81, 0x02,
    0x75, 0x07, 0x95, 0x01, 0x81, 0x03, 0x05, 0x01, 0x09, 0x30, 0x15, 0x00,
    0x26, 0xFF, 0x7F, 0x35, 0x00, 0x46, 0xFF, 0x7F, 0x65, 0x11, 0x55, 0x00,
    0x75, 0x10, 0x95, 0x01, 0x81, 0x02, 0x09, 0x31, 0x15, 0x00, 0x26, 0xFF,
    0x7F, 0x35, 0x00, 0x46, 0xFF, 0x7F, 0x65, 0x11, 0x55, 0x00, 0x75, 0x10,
    0x95, 0x01, 0x81, 0x02, 0xC0, 0xC0
])


class SecretStore:
    """把 BLE 配对密钥存到板载 Flash，断电重启后仍能识别手机。"""

    FILE = "/ble_secrets.json"

    def __init__(self):
        self.secrets = []  # [(sec_type, key_bytes, value_bytes)]
        self.load()

    def load(self):
        try:
            with open(self.FILE) as f:
                data = json.load(f)
            self.secrets = [
                (int(t), bytes.fromhex(k), bytes(v)) for t, k, v in data
            ]
        except Exception:
            self.secrets = []

    def save(self):
        try:
            with open(self.FILE, "w") as f:
                json.dump(
                    [(t, k.hex(), list(v)) for t, k, v in self.secrets], f
                )
        except Exception:
            pass

    def get(self, sec_type, index, key):
        if key is None:
            matches = [v for (t, _, v) in self.secrets if t == sec_type]
            if 0 <= index < len(matches):
                return matches[index]
            return None
        for t, k, v in self.secrets:
            if t == sec_type and k == key:
                return v
        return None

    def set(self, sec_type, key, value):
        key = bytes(key)
        value = bytes(value)
        for i, (t, k, _v) in enumerate(self.secrets):
            if t == sec_type and k == key:
                self.secrets[i] = (sec_type, key, value)
                self.save()
                return
        self.secrets.append((sec_type, key, value))
        self.save()


class BLEHID:
    def __init__(self):
        self._ble = bluetooth.BLE()
        self._ble.active(True)
        # 启用配对/绑定（密钥持久化），并统一广播名与 GAP 服务名
        self._ble.config(
            gap_name=DEVICE_NAME,
            bond=True,
            le_secure=True,
            mitm=False,
            io=3,
        )
        self._ble.irq(self._irq)

        self._connected = False
        self._conn_handle = None
        self._secrets = SecretStore()

        self.led = Pin(PIN_LED, Pin.OUT)
        self.led.off()

        # HID 服务（0x1812）
        self._services = self._ble.gatts_register_services([
            (
                bluetooth.UUID(0x1812),
                [
                    (bluetooth.UUID(0x2A4A), bluetooth.FLAG_READ),          # HID Information
                    (bluetooth.UUID(0x2A4B), bluetooth.FLAG_READ),          # Report Map
                    (bluetooth.UUID(0x2A4C), bluetooth.FLAG_WRITE),         # HID Control Point
                    (bluetooth.UUID(0x2A4D), bluetooth.FLAG_READ
                     | bluetooth.FLAG_NOTIFY),                              # Report
                    (bluetooth.UUID(0x2A4E), bluetooth.FLAG_READ
                     | bluetooth.FLAG_WRITE_NO_RESPONSE),                   # Protocol Mode
                ],
            )
        ])
        self._hid_service = self._services[0]

        self._ble.gatts_write(self._hid_service[1], _HID_REPORT_DESCRIPTOR)
        self._ble.gatts_write(
            self._hid_service[0], struct.pack('<HBB', 0x0111, 0x00, 0x00))
        self._ble.gatts_write(self._hid_service[4], b'\x01')  # 报告模式

        self._input_handle = self._hid_service[3]
        self._ble.gatts_write(self._input_handle, bytearray(8))

        # 广告数据：标志 + 设备名 + HID UUID + 外观
        adv_data = bytearray(b'\x02\x01\x06')
        name_bytes = DEVICE_NAME.encode()
        adv_data += bytes([len(name_bytes) + 1, 0x09]) + name_bytes
        adv_data += b'\x03\x03\x12\x18'  # 16 位 UUID：0x1812
        adv_data += bytes([0x03, 0x19, APPEARANCE & 0xFF, (APPEARANCE >> 8) & 0xFF])
        self._ble.gap_advertise(100, adv_data)

    def _irq(self, event, data):
        if event == 1:  # _IRQ_CENTRAL_CONNECT
            self._conn_handle = data[0]
            self._connected = True
            self.led.on()
            print("[BLE] connected")
        elif event == 2:  # _IRQ_CENTRAL_DISCONNECT
            self._conn_handle = None
            self._connected = False
            self.led.off()
            print("[BLE] disconnected")
            self._ble.gap_advertise(100)
        elif event == 28:  # _IRQ_ENCRYPTION_UPDATE
            _ch, encrypted, authenticated, bonded, _ks = data
            print("[BLE] enc update enc=%d auth=%d bond=%d"
                  % (encrypted, authenticated, bonded))
        elif event == 29:  # _IRQ_GET_SECRET
            sec_type, index, key = data
            val = self._secrets.get(sec_type, index, key)
            print("[BLE] get secret type=%d idx=%d key=%s -> %s"
                  % (sec_type, index,
                     bytes(key).hex() if key is not None else None,
                     "FOUND" if val is not None else "NONE"))
            return val
        elif event == 30:  # _IRQ_SET_SECRET
            sec_type, key, value = data
            self._secrets.set(sec_type, key, value)
            print("[BLE] set secret type=%d key=%s len=%d"
                  % (sec_type, bytes(key).hex(), len(value)))
            return True

    def is_connected(self):
        return self._connected

    def send_report(self, tip, x, y):
        """发送 8 字节触摸报告：contact_count, contact_max, contact_id, tip, x, y"""
        if not self._connected or self._conn_handle is None:
            return False
        try:
            report = struct.pack('<BBBBHH', 1, 1, 1, tip, x, y)
            self._ble.gatts_write(self._input_handle, report)
            self._ble.gatts_notify(self._conn_handle, self._input_handle)
            return True
        except Exception:
            self._connected = False
            self._conn_handle = None
            return False
