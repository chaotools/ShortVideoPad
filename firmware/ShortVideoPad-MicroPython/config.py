# ============================================================
# ShortVideoPad 免 App 版配置（MicroPython / ESP32-C3）
# 基于 TouchBot-ESP32 的 BLE HID 触摸屏方案 + 双区压感触控
# ============================================================

# ---------- 蓝牙 ----------
DEVICE_NAME = "ShortVideoPad"
# HID 外观（与 TouchBot 实测相同，Android 兼容性优先）
APPEARANCE = 0x03C2

# ---------- 引脚 ----------
PIN_SENSOR_NEXT = 1   # FSR-A：下一条
PIN_SENSOR_PREV = 4   # FSR-B：上一条
PIN_MOTOR       = 5   # 震动马达
PIN_LED         = 12  # 连接指示灯（板载）

# 可选 0.96" OLED（I2C 地址 0x3C，不装也能运行）
ENABLE_OLED = True
OLED_WIDTH  = 128
OLED_HEIGHT = 64
OLED_SCL    = 6
OLED_SDA    = 7

# ---------- TTP223 模块模式 ----------
TTP223_LATCH_MODE = True  # True=自锁模块（摸一下输出保持高电平）；False=点动模块

# ---------- 触摸判定（ADC read_u16：0~65535） ----------
PRESS_THRESHOLD   = 20000  # 按下阈值（需按你的 FSR 校准）
RELEASE_THRESHOLD = 12000  # 释放阈值（低于按下阈值，形成迟滞）
DEBOUNCE_MS       = 40     # 稳定判定时间
MIN_TOUCH_MS      = 80     # 最短有效按压
REST_MS           = 2000   # 超过视为倚靠/误触
COOLDOWN_MS       = 300    # 触发冷却，防连击
TRIGGER_ON_PRESS  = False  # True=按下即触发；False=松手触发（推荐）
UNDO_ON_LONG_REST = True   # 长按后松手自动撤销

# ---------- 滑动参数（HID 坐标 0~32767，与手机分辨率无关） ----------
SWIPE_STEPS       = 16     # 滑动插值步数
SWIPE_DURATION_MS = 260    # 整段滑动时长
PRESS_SETTLE_MS   = 30     # 落点稳定时间
PRESS_HOLD_MS     = 50     # 按下停顿
RELEASE_SETTLE_MS = 30     # 抬起停顿
START_Y_FRAC      = 0.80   # 起始 Y（0~1，屏幕比例）
END_Y_FRAC        = 0.20   # 结束 Y

# ---------- 调试 ----------
DEBUG_RAW = False  # True：串口每 500ms 打印两个传感器原始值（校准时临时打开）
DEBUG_LOG = True   # True：打印按压/触发日志
