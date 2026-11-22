// Fruit chamber sensor server.
//
// Implements the protocol from ARCHITECTURE.md sec. 10: newline-delimited
// JSON over USB-serial at 115200 baud. This firmware is deliberately a
// "dumb sensor server" — it has no autonomous logging loop of its own. Both
// the live per-capture read and the host's 30-60s background poll call the
// same {"cmd":"read"} command; the firmware doesn't know or care which.
//
// Wiring (ESP32 devkit defaults):
//   BME680 (I2C):  SDA -> GPIO21, SCL -> GPIO22
//   BH1750  (I2C):  same bus as BME680
//   MH-Z19B (UART): sensor TX -> GPIO16 (ESP32 RX2), sensor RX -> GPIO17 (ESP32 TX2)
#include <Arduino.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <Adafruit_BME680.h>
#include <BH1750.h>
#include <MHZ19.h>

#define MHZ19_RX_PIN 16
#define MHZ19_TX_PIN 17
#define MHZ19_WARMUP_MS (3UL * 60UL * 1000UL) // datasheet: several minutes after power-on

Adafruit_BME680 bme;
BH1750 lightMeter;
MHZ19 mhz19;
HardwareSerial mhzSerial(2);

bool bmeOk = false;
bool bh1750Ok = false;

void setup() {
  Serial.begin(115200);
  while (!Serial) { delay(10); }

  Wire.begin();
  bmeOk = bme.begin();
  if (bmeOk) {
    bme.setTemperatureOversampling(BME680_OS_8X);
    bme.setHumidityOversampling(BME680_OS_2X);
    bme.setPressureOversampling(BME680_OS_4X);
    bme.setIIRFilterSize(BME680_FILTER_SIZE_3);
    bme.setGasHeater(320, 150); // 320C for 150ms, standard IAQ preset
  }

  bh1750Ok = lightMeter.begin(BH1750::CONTINUOUS_HIGH_RES_MODE);

  mhzSerial.begin(9600, SERIAL_8N1, MHZ19_RX_PIN, MHZ19_TX_PIN);
  mhz19.begin(mhzSerial);
  mhz19.autoCalibration(false); // chamber conditions vary by design; calibrate manually (see sensor_calibration_date)
}

// A crude but adequate IAQ proxy from gas resistance: higher resistance
// (cleaner air) maps to a lower index. Not a substitute for a calibrated
// BME680 IAQ library (e.g. BSEC) — swap in BSEC here if better accuracy is
// needed later; the wire protocol's "iaq" field doesn't change either way.
float estimateIaq(float gasResistanceKOhm) {
  if (gasResistanceKOhm <= 0) return -1;
  float score = 100.0f - (gasResistanceKOhm / 5.0f);
  if (score < 0) score = 0;
  if (score > 100) score = 100;
  return score;
}

void writeReadResponse(JsonVariant reqId) {
  JsonDocument doc;
  doc["status"] = "ok";
  doc["req_id"] = reqId.isNull() ? nullptr : reqId.as<const char*>();
  doc["device_uptime_ms"] = millis();

  JsonObject readings = doc["readings"].to<JsonObject>();
  JsonObject sensorStatus = doc["sensor_status"].to<JsonObject>();

  if (bmeOk && bme.performReading()) {
    readings["temperature_c"] = bme.temperature;
    readings["humidity_pct"] = bme.humidity;
    readings["pressure_hpa"] = bme.pressure / 100.0f;
    float gasKOhm = bme.gas_resistance / 1000.0f;
    readings["voc_index"] = gasKOhm;
    readings["iaq"] = estimateIaq(gasKOhm);
    sensorStatus["bme680"] = "ok";
  } else {
    readings["temperature_c"] = nullptr;
    readings["humidity_pct"] = nullptr;
    readings["pressure_hpa"] = nullptr;
    readings["voc_index"] = nullptr;
    readings["iaq"] = nullptr;
    sensorStatus["bme680"] = "error";
  }

  if (bh1750Ok) {
    float lux = lightMeter.readLightLevel();
    if (lux < 0) {
      readings["light_lux"] = nullptr;
      sensorStatus["bh1750"] = "error";
    } else {
      readings["light_lux"] = lux;
      sensorStatus["bh1750"] = "ok";
    }
  } else {
    readings["light_lux"] = nullptr;
    sensorStatus["bh1750"] = "error";
  }

  if (millis() < MHZ19_WARMUP_MS) {
    readings["co2_ppm"] = nullptr;
    sensorStatus["mhz19b"] = "warming_up";
  } else {
    int co2 = mhz19.getCO2();
    if (mhz19.errorCode != RESULT_OK) {
      readings["co2_ppm"] = nullptr;
      sensorStatus["mhz19b"] = "error";
    } else {
      readings["co2_ppm"] = co2;
      sensorStatus["mhz19b"] = "ok";
    }
  }

  serializeJson(doc, Serial);
  Serial.print('\n');
}

void writePingResponse() {
  JsonDocument doc;
  doc["status"] = "ok";
  doc["device_uptime_ms"] = millis();
  serializeJson(doc, Serial);
  Serial.print('\n');
}

void handleLine(const String &line) {
  JsonDocument request;
  DeserializationError err = deserializeJson(request, line);
  if (err) {
    JsonDocument doc;
    doc["status"] = "error";
    doc["error"] = "invalid_json";
    serializeJson(doc, Serial);
    Serial.print('\n');
    return;
  }

  const char *cmd = request["cmd"] | "";
  if (strcmp(cmd, "read") == 0) {
    writeReadResponse(request["req_id"]);
  } else if (strcmp(cmd, "ping") == 0) {
    writePingResponse();
  } else {
    JsonDocument doc;
    doc["status"] = "error";
    doc["error"] = "unknown_command";
    serializeJson(doc, Serial);
    Serial.print('\n');
  }
}

void loop() {
  static String buffer;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      buffer.trim();
      if (buffer.length() > 0) {
        handleLine(buffer);
      }
      buffer = "";
    } else if (c != '\r') {
      buffer += c;
    }
  }
}
