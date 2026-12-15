#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include <DHT.h>
#include <time.h>

#include "machine_config.h"

static const char MQTT_HOST[] = "io.adafruit.com";
static const uint16_t MQTT_PORT = 8883;

static const uint8_t LED_KHACH = 19;
static const uint8_t LED_XANH_DUONG = 23;
static const uint8_t LED_NGU = 22;
static const uint8_t LED_TAM = 18;
static const uint8_t DHT_PIN = 15;

DHT dht(DHT_PIN, DHT22);
WiFiClientSecure wifiClient;
PubSubClient mqtt(wifiClient);

static unsigned long lastSensorReadMs = 0;
static unsigned long reconnectDelayMs = 5000;

String commandTopic(const char* feed) {
  return String(MQTT_USERNAME) + "/f/" + feed;
}

void publishState(const char* feed, bool on) {
  mqtt.publish(commandTopic(feed).c_str(), on ? "ON" : "OFF", true);
}

void setOutput(uint8_t pin, bool on) {
  digitalWrite(pin, on ? HIGH : LOW);
}

bool outputIsOn(uint8_t pin) {
  return digitalRead(pin) == HIGH;
}

void handleCommand(const char* topic, uint8_t* payload, unsigned int length) {
  String topicString(topic);
  String value;
  for (unsigned int i = 0; i < length; i++) {
    value += static_cast<char>(payload[i]);
  }
  value.trim();
  value.toUpperCase();
  if (value != "ON" && value != "OFF") return;

  const bool on = value == "ON";
  struct OutputControl {
    const char* commandFeed;
    const char* stateFeed;
    uint8_t pin;
  };
  const OutputControl outputs[] = {
    {"yellow-command", "yellow-state", LED_KHACH},
    {"blue-command", "blue-state", LED_XANH_DUONG},
    {"green-command", "green-state", LED_NGU},
    {"red-command", "red-state", LED_TAM},
  };

  for (const OutputControl& output : outputs) {
    if (topicString == commandTopic(output.commandFeed)) {
      setOutput(output.pin, on);
      publishState(output.stateFeed, on);
      Serial.printf("%s -> %s\n", output.commandFeed, on ? "ON" : "OFF");
      return;
    }
  }
}

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;

  Serial.printf("Dang ket noi WiFi: %s\n", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  unsigned long started = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - started < 15000) {
    delay(300);
    Serial.print(".");
  }
  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("WiFi OK, IP: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("Khong ket noi duoc WiFi");
  }
}

void publishAllStates() {
  publishState("yellow-state", outputIsOn(LED_KHACH));
  publishState("blue-state", outputIsOn(LED_XANH_DUONG));
  publishState("green-state", outputIsOn(LED_NGU));
  publishState("red-state", outputIsOn(LED_TAM));
}

void subscribeCommands() {
  mqtt.subscribe(commandTopic("yellow-command").c_str(), 1);
  mqtt.subscribe(commandTopic("blue-command").c_str(), 1);
  mqtt.subscribe(commandTopic("green-command").c_str(), 1);
  mqtt.subscribe(commandTopic("red-command").c_str(), 1);
}

bool connectMQTT() {
  if (mqtt.connected()) return true;

  String clientId = "esp32-arduino-" + String((uint32_t)ESP.getEfuseMac(), HEX);
  Serial.print("Dang ket noi MQTT... ");
  if (!mqtt.connect(clientId.c_str(), MQTT_USERNAME, MQTT_PASSWORD)) {
    Serial.printf("that bai, rc=%d\n", mqtt.state());
    return false;
  }

  Serial.println("OK");
  subscribeCommands();
  publishAllStates();
  return true;
}

void readAndPublishSensor() {
  const float humidity = dht.readHumidity();
  const float temperature = dht.readTemperature();
  if (isnan(humidity) || isnan(temperature)) {
    Serial.println("Khong doc duoc DHT22");
    return;
  }

  char value[16];
  snprintf(value, sizeof(value), "%.2f", temperature);
  mqtt.publish(commandTopic("sensor-temperature").c_str(), value);
  snprintf(value, sizeof(value), "%.2f", humidity);
  mqtt.publish(commandTopic("sensor-humidity").c_str(), value);
  Serial.printf("Cam bien: %.1f C, %.1f%%\n", temperature, humidity);
}

void setup() {
  Serial.begin(115200);

  pinMode(LED_KHACH, OUTPUT);
  pinMode(LED_XANH_DUONG, OUTPUT);
  pinMode(LED_NGU, OUTPUT);
  pinMode(LED_TAM, OUTPUT);
  setOutput(LED_KHACH, false);
  setOutput(LED_XANH_DUONG, false);
  setOutput(LED_NGU, false);
  setOutput(LED_TAM, false);

  dht.begin();
  wifiClient.setInsecure();
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(handleCommand);

  connectWiFi();
  configTzTime("ICT-7", "pool.ntp.org", "time.cloudflare.com");
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    connectWiFi();
    reconnectDelayMs = 5000;
  } else if (!mqtt.connected()) {
    if (connectMQTT()) {
      reconnectDelayMs = 5000;
    } else {
      reconnectDelayMs = min(reconnectDelayMs * 2, 60000UL);
      delay(reconnectDelayMs);
    }
  } else {
    mqtt.loop();
    if (millis() - lastSensorReadMs >= 10000) {
      lastSensorReadMs = millis();
      readAndPublishSensor();
    }
  }

  delay(100);
}
