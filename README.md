# ShortVideoPad 短视频辅助触控板

面向**行动不便、长期卧床、手脚活动受限**人群的便携式刷短视频辅助工具：用户只需轻触一块大面积实体触控板，手机就会自动上滑/下滑切换短视频。

## 核心特性

- 两个大面积触摸区（TTP223 电容式）：轻触 A 区 = 下一条（上滑），B 区 = 上一条（下滑），无需精准动作
- **免 App（推荐方案）**：ESP32-C3 通过 BLE HID 模拟触摸屏，手机配对一次即可；配对密钥存 NVS，**断电重启免重新配对**
- 兼容自锁型 TTP223 模块（摸一下输出保持高电平，固件按上升沿触发，每次触摸翻一条）
- 3D 打印外壳：上下分体、触摸窗口、M2 螺丝柱（见 `外壳文件/`）

## 目录结构

```
短视频辅助触控板_完整方案.md   # 历史设计方案（FSR 版；实测硬件已改用 TTP223）
firmware/
├── ShortVideoPad-Arduino/     # ★ 推荐：Arduino + NimBLE 免 App 固件（BLE HID 触摸屏）
├── ShortVideoPad-MicroPython/ # 旧方案：MicroPython + BLE HID（可用，但重启后需重新配对）
└── ShortVideoPad/             # 兜底方案：Arduino 自定义 GATT 协议 + Android App
android/
└── ShortVideoPadApp/          # 兜底方案：Android 手机端（BLE 服务 + 无障碍滑动）
外壳文件/                      # 3D 打印外壳：上下壳 STL、OpenSCAD 源文件、预览图
```

## 快速开始（推荐：Arduino + NimBLE）

### 硬件接线（每块 TTP223 模块 3 根线）

| 模块引脚 | 接到板子 |
| --- | --- |
| VCC | 3V3（**不要接 5V**） |
| GND | GND |
| OUT | 1 号模块 → A1（GPIO1）；2 号模块 → SDA4（GPIO4） |

### 烧录固件

1. 安装 Arduino CLI，添加 esp32 开发板源并安装 `esp32:esp32`（3.3.11）
2. 安装 `NimBLE-Arduino` 库
3. 编译并烧录：

```
arduino-cli compile --fqbn esp32:esp32:AirM2M_CORE_ESP32C3 firmware/ShortVideoPad-Arduino
arduino-cli upload -p COMx --fqbn esp32:esp32:AirM2M_CORE_ESP32C3 firmware/ShortVideoPad-Arduino
```

4. 手机蓝牙搜索并配对 `ShortVideoPad`；配对成功后板载 D4 红灯常亮

### 使用

- 摸 1 号模块 → 手机切下一条（上滑）
- 摸 2 号模块 → 手机切上一条（下滑）
- 模块处于自锁模式（松手后 D1 灯仍亮）不影响使用
- 若手太靠近就误触发，可在感应面上垫纸/塑料片降低灵敏度

## 已验证

- 合宙 CORE-ESP32（ESP32-C3）实测翻页正常
- 断电重启后手机自动重连，**无需重新配对**

## 归属与许可

本项目面向个人/家庭使用场景设计。`firmware/ShortVideoPad-MicroPython/ble_hid.py` 与 Arduino 版固件中的 HID 触摸屏报告描述符思路改编自 [TouchBot-ESP32](https://github.com/miaokingsoft/TouchBot-ESP32)（miaokingsoft），该仓库**未附带许可证**；个人使用、学习、改造没有问题，若用于分发或商业用途，请先联系原作者获得授权。其余代码与设计为本项目原创。
