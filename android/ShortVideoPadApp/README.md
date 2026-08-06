# ShortVideoPadApp（Android 手机端）

接收 ESP32 实体触控板的蓝牙命令，并通过无障碍服务在抖音 / 快手 / 微信视频号中模拟上滑 / 下滑切换视频。

## 功能

- 自动搜索并连接名为 `ShortVideoPad` 的 BLE 设备
- `NEXT` → 上滑（下一条）；`PREV` → 下滑（上一条）；`UNDO` → 反向撤销
- 断线 30 秒自动重连
- 测试按钮、无障碍设置快捷入口

## 构建

1. 安装 Android Studio。
2. 打开本目录 `ShortVideoPadApp`。
   - 若提示缺少 Gradle Wrapper：用 Android Studio 新建一个 Empty Activity 工程（包名 `com.example.shortvideopad`），再把本目录的 `app/src`、`app/build.gradle.kts`、`settings.gradle.kts`、`build.gradle.kts` 覆盖进去，重新同步即可。
3. 等待 Gradle 同步完成，连接 Android 8.0+ 手机后点击 Run。

## 使用

1. 打开 App，允许“附近的设备 / 蓝牙”权限。
2. 点击“连接触控板”，自动搜索并连接。
3. 点击“打开无障碍设置”，开启“短视频触控板”。
4. 打开短视频 App，轻触实体触控板 A/B 区即可切换。

## 通信协议（与固件一致）

- 服务 UUID：`6a3c1000-2f5a-4f1e-9a8c-1d2e3f4a5b6c`
- 特征 UUID：`6a3c1001-2f5a-4f1e-9a8c-1d2e3f4a5b6c`（Notify）
- 通知载荷：`[命令, 序号]`，`0x01`=NEXT、`0x02`=PREV、`0x03`=UNDO
