/*
 * ShortVideoPad - 免 App 蓝牙触摸翻页板（Arduino + NimBLE 版）
 *
 * 硬件：合宙 CORE-ESP32 (ESP32-C3) + 2x TTP223 自锁触摸模块
 *   A1(GPIO1) -> 下一条(上滑)
 *   SDA4(GPIO4) -> 上一条(下滑)
 *   D4(GPIO12) -> 连接指示灯
 *
 * 特性：BLE HID 触摸屏、配对密钥存 NVS、断电重启免重新配对。
 * 注：HID 触摸屏报告描述符思路改编自 TouchBot-ESP32（miaokingsoft）。
 */

#include <Arduino.h>
#include <NimBLEDevice.h>
#include <NimBLEHIDDevice.h>

// ---------------- 引脚 ----------------
#define PIN_NEXT 1   // GPIO1 / A1
#define PIN_PREV 4   // GPIO4 / SDA4
#define PIN_LED  12  // D4（红色），连接时常亮

// ---------------- 触摸判定 ----------------
#define DEBOUNCE_MS 40    // 电平稳定时间
#define COOLDOWN_MS 300   // 触发冷却，防止连击

// ---------------- 滑动参数（HID 坐标 0~32767） ----------------
#define SWIPE_STEPS        16
#define SWIPE_DURATION_MS  260
#define PRESS_SETTLE_MS    30
#define PRESS_HOLD_MS      50
#define RELEASE_SETTLE_MS  30
#define START_Y_FRAC       0.80
#define END_Y_FRAC         0.20
#define CX                 16383

// ---------------- HID 报告描述符（触摸屏，无 Report ID） ----------------
static const uint8_t HID_REPORT_DESC[] = {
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
};

volatile bool g_connected = false;

// ---------------- 服务器回调 ----------------
class ServerCallbacks : public NimBLEServerCallbacks {
    void onConnect(NimBLEServer* pServer, NimBLEConnInfo& connInfo) override {
        g_connected = true;
        digitalWrite(PIN_LED, HIGH);
        Serial.println("[BLE] connected");
    }

    void onDisconnect(NimBLEServer* pServer, NimBLEConnInfo& connInfo,
                      int reason) override {
        g_connected = false;
        digitalWrite(PIN_LED, LOW);
        Serial.println("[BLE] disconnected");
        NimBLEDevice::startAdvertising();
    }
};

// ---------------- 触摸区（适配自锁 TTP223：上升沿触发） ----------------
class Pad {
  public:
    Pad(uint8_t pin) : m_pin(pin) {}

    void begin() {
        pinMode(m_pin, INPUT_PULLDOWN);
        m_lastStable = digitalRead(m_pin) == HIGH;
        m_pressed = m_lastStable;  // 开机同步，避免自锁高电平误触发
        m_stableSince = millis();
    }

    // 返回 true 表示这次产生了一次有效触摸
    bool update() {
        bool now = digitalRead(m_pin) == HIGH;
        unsigned long t = millis();

        if (now != m_lastStable) {
            m_lastStable = now;
            m_stableSince = t;
            return false;
        }
        if ((unsigned long)(t - m_stableSince) < DEBOUNCE_MS) {
            return false;
        }

        if (now && !m_pressed) {
            m_pressed = true;
            if ((unsigned long)(t - m_lastAction) >= COOLDOWN_MS) {
                m_lastAction = t;
                return true;
            }
        } else if (!now && m_pressed) {
            m_pressed = false;
        }
        return false;
    }

  private:
    uint8_t m_pin;
    bool m_lastStable = false;
    bool m_pressed = false;
    unsigned long m_stableSince = 0;
    unsigned long m_lastAction = 0;
};

// ---------------- 滑动输出 ----------------
class Swipe {
  public:
    Swipe(NimBLECharacteristic* input) : m_input(input) {}

    void sendReport(uint8_t tip, uint16_t x, uint16_t y) {
        uint8_t report[8];
        report[0] = 1;  // contact count
        report[1] = 1;  // contact max
        report[2] = 1;  // contact id
        report[3] = tip;
        report[4] = x & 0xFF;
        report[5] = (x >> 8) & 0xFF;
        report[6] = y & 0xFF;
        report[7] = (y >> 8) & 0xFF;
        m_input->setValue(std::string((const char*)report, 8));
        m_input->notify();
    }

    bool swipe(bool up) {
        if (!g_connected) {
            return false;
        }
        int y0 = up ? (int)(32767 * START_Y_FRAC) : (int)(32767 * END_Y_FRAC);
        int y1 = up ? (int)(32767 * END_Y_FRAC) : (int)(32767 * START_Y_FRAC);

        sendReport(0, CX, y0);
        delay(PRESS_SETTLE_MS);
        sendReport(1, CX, y0);
        delay(PRESS_HOLD_MS);

        int stepDelay = max(1, SWIPE_DURATION_MS / SWIPE_STEPS);
        for (int i = 1; i <= SWIPE_STEPS; i++) {
            int y = y0 + (y1 - y0) * i / SWIPE_STEPS;
            sendReport(1, CX, y);
            delay(stepDelay);
        }

        sendReport(0, CX, y1);
        delay(RELEASE_SETTLE_MS);
        return true;
    }

  private:
    NimBLECharacteristic* m_input;
};

Pad padNext(PIN_NEXT);
Pad padPrev(PIN_PREV);
Swipe* pSwipe = nullptr;

void setup() {
    Serial.begin(115200);
    delay(200);
    Serial.println("ShortVideoPad Arduino starting...");

    pinMode(PIN_LED, OUTPUT);
    digitalWrite(PIN_LED, LOW);
    padNext.begin();
    padPrev.begin();

    // ------- BLE 初始化（绑定 + 持久化到 NVS） -------
    NimBLEDevice::init("ShortVideoPad");
    NimBLEDevice::setSecurityAuth(true, false, true);  // bond, 无MITM, 安全连接
    NimBLEDevice::setSecurityIOCap(BLE_HS_IO_NO_INPUT_OUTPUT);
    NimBLEDevice::setPower(3);  // +3dBm

    NimBLEServer* pServer = NimBLEDevice::createServer();
    pServer->setCallbacks(new ServerCallbacks());

    NimBLEHIDDevice hid(pServer);
    hid.setReportMap((uint8_t*)HID_REPORT_DESC, sizeof(HID_REPORT_DESC));
    hid.setHidInfo(0x00, 0x00);
    hid.setPnp(0x01, 0x303A, 0x1001, 0x0100);
    hid.setManufacturer("ShortVideoPad");

    NimBLECharacteristic* pInput = hid.getInputReport(0);
    pSwipe = new Swipe(pInput);

    pServer->start();

    // ------- 广播 -------
    NimBLEAdvertising* pAdv = NimBLEDevice::getAdvertising();
    pAdv->setName("ShortVideoPad");
    pAdv->setAppearance(0x03C2);
    pAdv->addServiceUUID((uint16_t)0x1812);
    pAdv->enableScanResponse(true);
    NimBLEDevice::startAdvertising();

    Serial.println("ShortVideoPad ready: pair phone to 'ShortVideoPad'");
}

void loop() {
    if (padNext.update()) {
        Serial.println("[ACTION] NEXT");
        pSwipe->swipe(true);
    }
    if (padPrev.update()) {
        Serial.println("[ACTION] PREV");
        pSwipe->swipe(false);
    }
    delay(5);
}
