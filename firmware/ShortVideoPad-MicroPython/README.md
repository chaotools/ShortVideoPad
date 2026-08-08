# ShortVideoPad-MicroPython（旧方案）

MicroPython + BLE HID 触摸屏固件。功能可用，但**断电重启后手机需要重新配对**（MicroPython 蓝牙协议栈无法把手机隐私地址还原为配对身份），正式使用建议改用 `../ShortVideoPad-Arduino/`。

## 硬件接线（TTP223 自锁模块）

| 模块引脚 | 接到板子 |
| --- | --- |
| VCC | 3V3（不要接 5V） |
| GND | GND |
| OUT | 1 号模块 → A1（GPIO1）；2 号模块 → SDA4（GPIO4） |

`config.py` 中 `TTP223_LATCH_MODE = True` 已适配自锁模块（上升沿触发）；若换成点动模块，改为 `False`。

## 文件

| 文件 | 作用 |
| --- | --- |
| `main.py` | 主循环：双区状态机、滑动执行、LED/OLED 反馈 |
| `ble_hid.py` | BLE HID 触摸屏服务 + 配对密钥 JSON 持久化 |
| `touchpad.py` | 触摸状态机（自锁/点动两模式） |
| `config.py` | 所有可调参数（阈值、滑动时长、引脚、OLED） |
| `oled_display.py` | 可选 0.96" OLED 状态显示（不装也能运行） |

## 烧录与上传

1. 给 ESP32-C3 烧入 MicroPython 官方通用固件（v1.28.0 已实测）
2. 把本目录 5 个 `.py` 文件上传到板子根目录（Thonny 文件面板或 `mpremote cp`）
3. 复位后串口打印 `ShortVideoPad ready`

## 校准

1. `config.py` 里把 `DEBUG_RAW` 改为 `True`，复位后打开串口监视器
2. 记录无接触 / 轻触时的读数
3. 按读数设置 `PRESS_THRESHOLD`，确认无误后把 `DEBUG_RAW` 改回 `False`

## 兼容性说明

BLE HID 触摸屏能否被识别取决于手机厂商支持。若手机“已连接但触摸无效”，请退回 Arduino + Android App 方案（见主 README）。

## 注意

`ble_hid.py` 的 HID 报告描述符思路改编自 TouchBot-ESP32（miaokingsoft），该仓库未附带 LICENSE；个人使用、学习、改造没有问题，商用请先获取授权。
