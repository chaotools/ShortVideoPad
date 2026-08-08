# ShortVideoPad-Arduino（推荐：免 App 固件）

Arduino + NimBLE 实现的 BLE HID 触摸屏固件，手机无需安装任何 App。

## 特性

- BLE HID 单点触摸屏，Android 手机配对后直接作为触摸输入设备
- 配对密钥存 NVS：**断电重启后手机自动重连，无需重新配对**
- 适配自锁型 TTP223 模块：上升沿触发，每次触摸翻一条
- 连接状态由板载 D4 红灯指示（GPIO12）

## 接线

| TTP223 模块 | ESP32-C3 |
| --- | --- |
| VCC | 3V3 |
| GND | GND |
| OUT（1 号，下一条） | A1 / GPIO1 |
| OUT（2 号，上一条） | SDA4 / GPIO4 |

## 编译与烧录

```bash
arduino-cli compile --fqbn esp32:esp32:AirM2M_CORE_ESP32C3 .
arduino-cli upload -p COMx --fqbn esp32:esp32:AirM2M_CORE_ESP32C3 .
```

串口日志波特率 115200。

## 注意

- HID 触摸屏报告描述符思路改编自 TouchBot-ESP32（miaokingsoft），商用请先获取授权
