/*
 * ShortVideoPad.ino
 * 短视频辅助触控板 - ESP32-C3 固件
 *
 * 功能：
 *   区域 A（GPIO1）轻触 -> 发送 NEXT（手机端上滑，切下一条）
 *   区域 B（GPIO4）轻触 -> 发送 PREV（手机端下滑，切上一条）
 *   按住任意区超过 REST_MS 后松开 -> 发送 UNDO（撤销）
 *
 * 接线：
 *   FSR-A : 3V3 --[FSR]-- GPIO1 --[10k]-- GND
 *   FSR-B : 3V3 --[FSR]-- GPIO4 --[10k]-- GND
 *   MOTOR : GPIO5 --[1k]-- S8050 Base; Emitter GND;
 *           Collector --[MOTOR]-- 3V3（马达两端反向并联 1N4007）
 *   LED   : GPIO8（板载 LED）或外接 330 欧限流
 *   BAT   : 可选，BAT+ --[100k]-- GPIO3 --[100k]-- GND
 *
 * 依赖：Arduino IDE 安装 esp32 by Espressif（2.x）
 * 开发板：ESP32C3 Dev Module
 */

#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>

// ---------------- 命令定义（与手机 App 协议一致） ----------------
#define CMD_NEXT  0x01
#define CMD_PREV  0x02
#define CMD_UNDO  0x03

// ---------------- 引脚 ----------------
#define PIN_SENSOR_NEXT  1   // FSR-A（下一条）
#define PIN_SENSOR_PREV  4   // FSR-B（上一条）
#define PIN_MOTOR        5   // 震动马达
#define PIN_LED          8   // 状态灯（板载）
#define PIN_BAT          3   // 电池采样（可选接线）

// ---------------- 可调参数 ----------------
const int PRESS_THRESHOLD      = 2200; // 按下阈值（0~4095）
const int RELEASE_THRESHOLD    = 1500; // 释放阈值（低于按下阈值，形成迟滞）
const unsigned long DEBOUNCE_MS = 40;  // 稳定判定时长
const unsigned long MIN_TOUCH_MS = 80; // 最短有效按压时长
const unsigned long REST_MS      = 2000; // 超过视为“倚靠/误触”
const unsigned long COOLDOWN_MS  = 300;  // 触发后冷却，防连击

// true  = 按下瞬间即触发（反应最快）
// false = 松手时触发（默认，误触更少）
const bool TRIGGER_ON_PRESS = false;

// true  = 长按超时后松手自动发送 UNDO（撤销刚才的翻页）
const bool UNDO_ON_LONG_REST = true;

// true = 串口每 500ms 打印原始 ADC 值，用于校准阈值
const bool DEBUG_RAW = false;

// true = 已接电池分压采样电路（可选功能）
const bool ENABLE_BATTERY = false;
const unsigned long BATTERY_INTERVAL_MS = 30000;

// ---------------- BLE 服务 ----------------
#define SERVICE_UUID  "6a3c1000-2f5a-4f1e-9a8c-1d2e3f4a5b6c"
#define CHAR_CMD_UUID "6a3c1001-2f5a-4f1e-9a8c-1d2e3f4a5b6c"
#define BATTERY_SERVICE_UUID "180F"
#define BATTERY_CHAR_UUID    "2A19"

BLECharacteristic* cmdCharacteristic = nullptr;
BLECharacteristic* batteryCharacteristic = nullptr;
uint8_t cmdSeq = 0;
volatile bool bleConnected = false;

// ---------------- 触控区状态 ----------------
struct Pad {
  int pin;
  uint8_t cmd;
  bool rawStable = false;   // 当前稳定电平
  bool pressed = false;     // 是否已判定为按下
  unsigned long stableSince = 0;
  unsigned long pressStart = 0;
  unsigned long lastTrigger = 0;
};

Pad padNext { PIN_SENSOR_NEXT, CMD_NEXT };
Pad padPrev { PIN_SENSOR_PREV, CMD_PREV };

unsigned long vibrateUntil = 0;
unsigned long ledUntil = 0;
unsigned long lastBatteryAt = 0;
unsigned long lastDebugAt = 0;

// ---------------- 传感器读取 ----------------
int readFiltered(int pin) {
  int sum = 0;
  for (int i = 0; i < 8; i++) {
    sum += analogRead(pin);
  }
  return sum / 8;
}

// 带迟滞的按压判定：pressed=true 时用较低的释放阈值
bool isPressing(Pad &p) {
  int v = readFiltered(p.pin);
  return p.pressed ? (v > RELEASE_THRESHOLD) : (v > PRESS_THRESHOLD);
}

// ---------------- 反馈 ----------------
void feedbackPulse() {
  digitalWrite(PIN_MOTOR, HIGH);
  digitalWrite(PIN_LED, HIGH);
  vibrateUntil = millis() + 80;
  ledUntil = millis() + 200;
}

void updateFeedback() {
  unsigned long now = millis();
  if (now >= vibrateUntil) digitalWrite(PIN_MOTOR, LOW);
  if (now >= ledUntil) digitalWrite(PIN_LED, LOW);
}

// ---------------- BLE 发送 ----------------
void sendCommand(uint8_t cmd) {
  if (!bleConnected || cmdCharacteristic == nullptr) {
    Serial.printf("[BLE] 未连接，忽略命令 0x%02X\n", cmd);
    return;
  }
  uint8_t buf[2] = { cmd, ++cmdSeq };
  cmdCharacteristic->setValue(buf, 2);
  cmdCharacteristic->notify();
  Serial.printf("[BLE] send cmd=0x%02X seq=%d\n", cmd, cmdSeq);
}

// ---------------- 单个触控区状态机 ----------------
void updatePad(Pad &p, Pad &other) {
  bool now = isPressing(p);
  unsigned long t = millis();

  // 电平刚变化：先进入稳定计时
  if (now != p.rawStable) {
    p.rawStable = now;
    p.stableSince = t;
    return;
  }
  if (t - p.stableSince < DEBOUNCE_MS) return;

  if (now && !p.pressed) {
    // ---- 按下稳定 ----
    p.pressed = true;
    p.pressStart = t;
    feedbackPulse();
    Serial.printf("[PAD] %s 按下\n", p.cmd == CMD_NEXT ? "NEXT" : "PREV");

    if (TRIGGER_ON_PRESS) {
      if (t - p.lastTrigger >= COOLDOWN_MS && !other.pressed) {
        sendCommand(p.cmd);
        p.lastTrigger = t;
      }
    }

  } else if (!now && p.pressed) {
    // ---- 松开 ----
    unsigned long held = t - p.pressStart;
    p.pressed = false;
    Serial.printf("[PAD] %s 松开 held=%lums\n",
                  p.cmd == CMD_NEXT ? "NEXT" : "PREV", held);

    if (t - p.lastTrigger < COOLDOWN_MS) return;
    if (TRIGGER_ON_PRESS) return;

    if (held >= MIN_TOUCH_MS && held <= REST_MS) {
      // 正常轻触：发送对应命令
      if (!other.pressed) {
        sendCommand(p.cmd);
        p.lastTrigger = t;
      }
    } else if (held > REST_MS && UNDO_ON_LONG_REST && !other.pressed) {
      // 长时间倚靠：松手时撤销
      sendCommand(CMD_UNDO);
      p.lastTrigger = t;
    }
  }
}

// ---------------- 电池（可选） ----------------
float readBatteryVolts() {
  int v = analogRead(PIN_BAT);
  float volts = v * 3.1f / 4095.0f; // ADC_11db 量程约 0~3.1V
  return volts * 2.0f;              // 1:1 分压还原
}

void maybeSendBattery() {
  if (!ENABLE_BATTERY || batteryCharacteristic == nullptr) return;
  unsigned long t = millis();
  if (t - lastBatteryAt < BATTERY_INTERVAL_MS) return;
  lastBatteryAt = t;

  float v = readBatteryVolts();
  uint8_t pct = (uint8_t)constrain(map((int)(v * 100.0f), 330, 420, 0, 100), 0, 100);
  batteryCharacteristic->setValue(&pct, 1);
  batteryCharacteristic->notify();
  Serial.printf("[BAT] %.2fV %d%%\n", v, pct);
}

// ---------------- BLE 回调 ----------------
class ServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer* server) override {
    bleConnected = true;
    digitalWrite(PIN_LED, HIGH);
    Serial.println("[BLE] 已连接");
  }

  void onDisconnect(BLEServer* server) override {
    bleConnected = false;
    digitalWrite(PIN_LED, LOW);
    Serial.println("[BLE] 已断开，重新广播");
    BLEDevice::startAdvertising();
  }
};

// ---------------- 初始化 ----------------
void setup() {
  Serial.begin(115200);

  pinMode(PIN_MOTOR, OUTPUT);
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_MOTOR, LOW);
  digitalWrite(PIN_LED, LOW);

  // ADC 量程扩展到 0~3.1V（FSR 分压最高 3.3V 会轻微饱和，不影响判定）
  analogSetPinAttenuation(PIN_SENSOR_NEXT, ADC_11db);
  analogSetPinAttenuation(PIN_SENSOR_PREV, ADC_11db);
  if (ENABLE_BATTERY) analogSetPinAttenuation(PIN_BAT, ADC_11db);

  BLEDevice::init("ShortVideoPad");
  BLEServer* server = BLEDevice::createServer();
  server->setCallbacks(new ServerCallbacks());

  // 命令服务
  BLEService* svc = server->createService(SERVICE_UUID);
  cmdCharacteristic = svc->createCharacteristic(
    CHAR_CMD_UUID,
    BLECharacteristic::PROPERTY_NOTIFY
  );
  cmdCharacteristic->addDescriptor(new BLE2902());
  svc->start();

  // 电池服务（可选）
  if (ENABLE_BATTERY) {
    BLEService* bsvc = server->createService(BATTERY_SERVICE_UUID);
    batteryCharacteristic = bsvc->createCharacteristic(
      BATTERY_CHAR_UUID,
      BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY
    );
    batteryCharacteristic->addDescriptor(new BLE2902());
    bsvc->start();
  }

  // 广播
  BLEAdvertising* adv = server->getAdvertising();
  adv->addServiceUUID(SERVICE_UUID);
  adv->setScanResponse(true);
  adv->setMinPreferred(0x06);  // 约 15ms，降低通知延迟
  adv->setMaxPreferred(0x20);
  BLEDevice::startAdvertising();

  Serial.println("[SYS] ShortVideoPad 启动完成");
}

// ---------------- 主循环 ----------------
void loop() {
  updatePad(padNext, padPrev);
  updatePad(padPrev, padNext);
  updateFeedback();
  maybeSendBattery();

  if (DEBUG_RAW) {
    unsigned long t = millis();
    if (t - lastDebugAt >= 500) {
      lastDebugAt = t;
      Serial.printf("[RAW] A=%d B=%d\n", readFiltered(PIN_SENSOR_NEXT),
                    readFiltered(PIN_SENSOR_PREV));
    }
  }

  delay(5);
}
