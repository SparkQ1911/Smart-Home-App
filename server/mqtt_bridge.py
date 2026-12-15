import math
import os
import threading
import time

from mysql.connector import Error as MySQLError


DEVICE_TOPICS = {
    "yellow": ("yellow-command", "yellow-state"),
    "blue": ("blue-command", "blue-state"),
    "green": ("green-command", "green-state"),
    "red": ("red-command", "red-state"),
}
TEMPERATURE_FEED = "sensor-temperature"
HUMIDITY_FEED = "sensor-humidity"
# Chế độ Tay/Tự động của đèn nhà bếp (blue). Adafruit IO miễn phí chỉ cho 10 feed
# nên lệnh chế độ đi chung feed của đèn blue: lệnh "TUDONG 28.5" vào blue-command,
# ESP32 báo lại "TUDONG 28.5" ở blue-state (khác với "ON"/"OFF" của đèn).
AUTO_MODE_DEVICE = "blue"
AUTO_MODES = {"TAY", "TUDONG"}
THRESHOLD_MIN = 0.0
THRESHOLD_MAX = 80.0
AUTO_MODE_PENDING_SECONDS = 120


class BridgeUnavailableError(RuntimeError):
    pass


class MqttBridge:
    def __init__(
        self,
        store,
        host,
        username,
        password,
        port=8883,
        client=None,
    ):
        if not host or not username or not password:
            raise ValueError("MQTT_HOST, MQTT_USERNAME và MQTT_PASSWORD là bắt buộc.")
        self.store = store
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.topic_prefix = f"{username}/f/"
        self.connected = threading.Event()
        self._sensor_values = {}
        self._received_sensor_feeds = set()
        self._lock = threading.Lock()
        self._command_publish_lock = threading.Lock()
        self._last_command_published_at = 0.0
        # Chế độ do ESP32 báo về (mode/threshold) và lệnh app vừa gửi đang chờ ESP32 xác nhận
        self._auto_mode = {"mode": None, "threshold": None, "updatedAt": None}
        self._auto_mode_pending = None
        self._auto_mode_pending_at = 0.0

        if client is None:
            try:
                import paho.mqtt.client as mqtt
            except ImportError as error:
                raise RuntimeError("Cài paho-mqtt để bật MQTT bridge.") from error
            client = mqtt.Client(
                mqtt.CallbackAPIVersion.VERSION2,
                client_id="smart-home-api-bridge",
            )
        self.client = client
        self.client.username_pw_set(username, password)
        self.client.tls_set()
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

    @classmethod
    def from_environment(cls, store):
        username = os.environ.get("MQTT_USERNAME", "").strip()
        password = os.environ.get("MQTT_PASSWORD", "")
        if not username and not password:
            return None
        if not username or not password:
            raise ValueError(
                "MQTT_USERNAME và MQTT_PASSWORD phải được cấu hình cùng nhau."
            )
        return cls(
            store=store,
            host=os.environ.get("MQTT_HOST", "").strip() or "io.adafruit.com",
            port=int(os.environ.get("MQTT_PORT", "8883")),
            username=username,
            password=password,
        )

    def start(self):
        self.client.connect_async(self.host, self.port, keepalive=60)
        self.client.loop_start()

    def stop(self):
        self.client.loop_stop()
        self.client.disconnect()

    def publish_command(self, device_id, state):
        topic_name = DEVICE_TOPICS.get(device_id)
        if topic_name is None:
            raise ValueError("Không tìm thấy thiết bị.")
        if not self.connected.is_set():
            raise BridgeUnavailableError("MQTT broker chưa kết nối.")
        with self._command_publish_lock:
            elapsed = time.monotonic() - self._last_command_published_at
            if elapsed < 1.1:
                time.sleep(1.1 - elapsed)
            result = self.client.publish(
                self._feed_topic(topic_name[0]),
                state,
                qos=1,
                retain=False,
            )
            if result.rc == 0:
                self._last_command_published_at = time.monotonic()
        if result.rc != 0:
            raise BridgeUnavailableError("Không gửi được lệnh tới MQTT broker.")

    @staticmethod
    def validate_auto_mode(mode, threshold):
        if not isinstance(mode, str) or mode.strip().upper() not in AUTO_MODES:
            raise ValueError("mode phải là TAY hoặc TUDONG.")
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
            raise ValueError("threshold phải là số.")
        if not math.isfinite(threshold) or not (
            THRESHOLD_MIN <= threshold <= THRESHOLD_MAX
        ):
            raise ValueError("threshold phải từ 0 đến 80 độ C.")
        return mode.strip().upper(), round(float(threshold), 1)

    def publish_auto_mode(self, mode, threshold):
        mode, threshold = self.validate_auto_mode(mode, threshold)
        if not self.connected.is_set():
            raise BridgeUnavailableError("MQTT broker chưa kết nối.")
        with self._command_publish_lock:
            elapsed = time.monotonic() - self._last_command_published_at
            if elapsed < 1.1:
                time.sleep(1.1 - elapsed)
            result = self.client.publish(
                self._feed_topic(DEVICE_TOPICS[AUTO_MODE_DEVICE][0]),
                f"{mode} {threshold:.1f}",
                qos=1,
                retain=False,
            )
            if result.rc == 0:
                self._last_command_published_at = time.monotonic()
        if result.rc != 0:
            raise BridgeUnavailableError("Không gửi được lệnh tới MQTT broker.")
        pending = {"mode": mode, "threshold": threshold, "sentAt": self._now_iso()}
        with self._lock:
            self._auto_mode_pending = pending
            self._auto_mode_pending_at = time.monotonic()
        return dict(pending)

    def get_auto_mode(self):
        with self._lock:
            # Lệnh chờ quá lâu mà ESP32 không xác nhận thì bỏ, app hiện lại chế độ thật
            if (
                self._auto_mode_pending is not None
                and time.monotonic() - self._auto_mode_pending_at
                > AUTO_MODE_PENDING_SECONDS
            ):
                self._auto_mode_pending = None
            result = dict(self._auto_mode)
            result["pending"] = (
                dict(self._auto_mode_pending) if self._auto_mode_pending else None
            )
        result["connected"] = self.connected.is_set()
        return result

    def _handle_auto_mode_state(self, payload):
        parts = payload.decode("utf-8").strip().upper().replace(",", ".").split()
        if len(parts) != 2 or parts[0] not in AUTO_MODES:
            raise ValueError("Mode state must look like 'TUDONG 30.0'.")
        mode, threshold = self.validate_auto_mode(parts[0], float(parts[1]))
        with self._lock:
            self._auto_mode = {
                "mode": mode,
                "threshold": threshold,
                "updatedAt": self._now_iso(),
            }
            pending = self._auto_mode_pending
            if (
                pending is not None
                and pending["mode"] == mode
                and pending["threshold"] == threshold
            ):
                self._auto_mode_pending = None

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        reason_code_value = getattr(reason_code, "value", reason_code)
        if reason_code_value != 0:
            print(f"MQTT connection rejected: {reason_code}", flush=True)
            self.connected.clear()
            return

        with self._lock:
            self._received_sensor_feeds.clear()
        topics = [
            (self._feed_topic(TEMPERATURE_FEED), 1),
            (self._feed_topic(HUMIDITY_FEED), 1),
        ]
        topics.extend(
            (self._feed_topic(feeds[1]), 1)
            for feeds in DEVICE_TOPICS.values()
        )
        client.subscribe(topics)
        self.connected.set()
        print("MQTT bridge connected with TLS.", flush=True)

    def _on_disconnect(
        self, client, userdata, disconnect_flags, reason_code, properties=None
    ):
        self.connected.clear()
        with self._lock:
            self._received_sensor_feeds.clear()
        reason_code_value = getattr(reason_code, "value", reason_code)
        if reason_code_value != 0:
            print(f"MQTT connection lost: {reason_code}", flush=True)

    def _on_message(self, client, userdata, message):
        try:
            feed = message.topic.removeprefix(self.topic_prefix)
            if feed in {TEMPERATURE_FEED, HUMIDITY_FEED}:
                self._handle_sensor(feed, message.payload)
                return
            device_id = next(
                (
                    device_id
                    for device_id, feeds in DEVICE_TOPICS.items()
                    if feed == feeds[1]
                ),
                None,
            )
            if device_id == AUTO_MODE_DEVICE and message.payload.decode(
                "utf-8"
            ).strip().upper().split()[:1] in (["TAY"], ["TUDONG"]):
                self._handle_auto_mode_state(message.payload)
                return
            if device_id is not None:
                self._handle_device_state(device_id, message.payload)
                return
        except (UnicodeDecodeError, ValueError) as error:
            print(
                f"Ignored invalid MQTT message on {message.topic}: {error}",
                flush=True,
            )
        except MySQLError as error:
            print(
                f"Could not process MQTT message on {message.topic}: {error}",
                flush=True,
            )

    def _handle_sensor(self, feed, payload):
        value = self._finite_number(
            float(payload.decode("utf-8")),
            feed,
        )
        with self._lock:
            self._sensor_values[feed] = value
            self._received_sensor_feeds.add(feed)
            if len(self._received_sensor_feeds) < 2:
                return
            temperature = self._sensor_values[TEMPERATURE_FEED]
            humidity = self._sensor_values[HUMIDITY_FEED]
            self._received_sensor_feeds.clear()
        self.store.publish_sensors(
            [
                {
                    "room": "Phòng khách",
                    "temperature": temperature,
                    "humidity": humidity,
                }
            ],
            self._now_iso(),
        )

    def _handle_device_state(self, device_id, payload):
        state = payload.decode("utf-8").strip().upper()
        if state not in {"ON", "OFF"}:
            raise ValueError("Device state must be ON or OFF.")
        pending = self.store.get_pending_device_command(device_id)
        command_id = (
            pending["id"]
            if pending is not None and pending["desiredState"] == state
            else None
        )
        self.store.report_device_state(device_id, state, command_id)

    def _feed_topic(self, feed):
        return f"{self.topic_prefix}{feed}"

    @staticmethod
    def _finite_number(value, field):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{field} must be a number.")
        if not math.isfinite(value):
            raise ValueError(f"{field} must be finite.")
        return value

    @staticmethod
    def _now_iso():
        from datetime import datetime, timezone

        return datetime.now(timezone.utc).isoformat(timespec="seconds")
