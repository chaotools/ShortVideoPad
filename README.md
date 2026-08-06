# ShortVideoPad 短视频辅助触控板

面向**行动不便、长期卧床、手脚活动受限**人群的便携式刷短视频辅助工具：用户只需轻触一块大面积实体触控板，手机就会自动上滑/下滑切换短视频。

## 核心特性

- 两块大面积压感区（FSR）：轻触 A 区 = 下一条，B 区 = 上一条，无需精准动作
- 防误触设计：双阈值迟滞 + 去抖 + 触发冷却 + 双区同触忽略 + 长按 2 秒撤销
- **方案 A（推荐，免 App）**：ESP32-C3 通过 BLE HID 伪装成触摸屏，手机配对一次即可，无需安装任何软件
- **方案 B（兜底）**：BLE GATT 命令 + Android 无障碍服务模拟滑动，兼容性最强
- 3D 打印外壳：上下分体、FSR 按压膜窗口、OLED 窗口、M2 螺丝柱

## 目录结构

```
├── 短视频辅助触控板_完整方案.md   # 完整设计文档（硬件/固件/协议/验收）
├── firmware/
│   ├── ShortVideoPad/             # 方案 B：Arduino 固件（自定义 GATT 协议）
│   └── ShortVideoPad-MicroPython/ # 方案 A：MicroPython + BLE HID 触摸屏（推荐）
├── android/
│   └── ShortVideoPadApp/          # 方案 B：Android 手机端（BLE 服务 + 无障碍滑动）
└── 外壳文件/                      # 3D 打印外壳：上下壳 STL、OpenSCAD 源文件、预览图
```

## 快速开始（方案 A，推荐）

1. 给 ESP32-C3 刷入 MicroPython，把 `firmware/ShortVideoPad-MicroPython/` 内文件复制到板子根目录。
2. 按 `外壳文件/README.md` 打印外壳，按主文档接线（FSR-A/B、马达、LED、可选 OLED）。
3. 手机蓝牙搜索并配对 `ShortVideoPad`，打开抖音/快手/视频号即可使用。

## 通信协议（方案 B）

| 项目 | 值 |
| --- | --- |
| 广播名称 | `ShortVideoPad` |
| 服务 UUID | `6a3c1000-2f5a-4f1e-9a8c-1d2e3f4a5b6c` |
| 命令特征 UUID | `6a3c1001-2f5a-4f1e-9a8c-1d2e3f4a5b6c`（Notify） |
| 载荷 | `[命令, 序号]`：`0x01`=NEXT、`0x02`=PREV、`0x03`=UNDO |

## 验证与注意

- 外壳 STL 已验证为单个连通闭合体，尺寸 190×110×22mm，可直接上传嘉立创 3D 打印。
- BLE HID 触摸屏能否被手机识别取决于厂商支持，个别机型需退回方案 B。
- EasyEDA 专业版工程（`短视频触控板外壳.eprj2`）体积较大未包含在本仓库，可按主文档重新生成。

## 归属与许可

本项目由个人/家庭使用场景出发设计。`firmware/ShortVideoPad-MicroPython/ble_hid.py` 的 HID 触摸屏思路改编自 [TouchBot-ESP32](https://github.com/miaokingsoft/TouchBot-ESP32)（miaokingsoft），该仓库**未附带许可证**；个人使用、学习、改造没有问题，若用于分发或商业用途，请先联系原作者获得授权。其余代码与设计为本项目原创。
