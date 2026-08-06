# ShortVideoPad 免 App 版固件（MicroPython + BLE HID 触摸屏）

合并自两个方案：

- **TouchBot-ESP32**（miaokingsoft）：ESP32 通过 BLE HID 伪装成单点触摸屏，手机系统直接识别为触摸输入设备，**无需安装任何 App**。
- 本项目上一版触控板固件：FSR 双大区压感、防误触状态机、长按撤销。

## 文件

| 文件 | 作用 |
| --- | --- |
| `main.py` | 主循环：双区状态机、滑动执行、LED/马达/OLED 反馈 |
| `ble_hid.py` | BLE HID 触摸屏服务（HID 报告 + 8 字节触摸报告） |
| `touchpad.py` | FSR 防误触状态机 + 上滑/下滑/撤销序列 |
| `config.py` | 所有可调参数（阈值、滑动时长、引脚、OLED） |
| `oled_display.py` | 可选 0.96" OLED 状态显示（不装也能运行） |

## 硬件接线

| 器件 | ESP32-C3 引脚 |
| --- | --- |
| FSR-A（下一条） | GPIO1（3V3—FSR—GPIO1—10kΩ—GND） |
| FSR-B（上一条） | GPIO4（同上） |
| 震动马达 | GPIO5（经 1kΩ + S8050 驱动） |
| 状态 LED | GPIO8（板载） |
| OLED（可选） | SCL=GPIO6，SDA=GPIO7，地址 0x3C |

## 烧录与上传

1. 给 ESP32-C3 刷入 MicroPython 固件（Thonny 菜单“运行 → 安装 MicroPython”，或 esptool 烧录官方 ESP32-C3 通用固件）。
2. 把 `config.py`、`ble_hid.py`、`touchpad.py`、`main.py`、`oled_display.py` 全部上传到板子根目录。
3. 复位后串口会打印 `ShortVideoPad ready`。

## 手机配对（一次性）

1. 手机打开蓝牙，搜索并配对 `ShortVideoPad`。
2. 配对成功后触控板 LED 常亮。
3. 打开抖音/快手/微信视频号，轻触 A 区 = 下一条，B 区 = 上一条。

## 校准

1. `config.py` 里把 `DEBUG_RAW` 改为 `True`，复位后打开串口监视器。
2. 记录三组读数：无接触、最轻有效按压、无意识倚靠。
3. 把 `PRESS_THRESHOLD` 设为“最轻按压”的 0.6 倍，`RELEASE_THRESHOLD` 设为其 0.65 倍。
4. 实测 10 次轻触 + 5 次倚靠 30 秒，无误触后把 `DEBUG_RAW` 改回 `False`。

## 兼容性说明

BLE HID 触摸屏能否被识别取决于手机厂商支持。TouchBot 作者已在安卓上验证，但**换手机必须实测**。若手机“已连接但触碰无效”，请退回 Arduino + Android App 方案（见主方案文档）。

## 注意

TouchBot-ESP32 仓库未附 LICENSE，默认版权保留。本项目为个人/家庭使用场景的参考实现；若用于分发或商业用途，请先联系原作者获得授权。
