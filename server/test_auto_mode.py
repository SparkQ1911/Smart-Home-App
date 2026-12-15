"""Test chế độ Tay/Tự động (thêm 2026-12-15): app -> server -> MQTT -> ESP32 và ngược lại."""
import json
import threading
import time
import unittest
import uuid
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from server import mqtt_bridge as bridge_module
from server.mqtt_bridge import MqttBridge
from server.smart_home_server import SmartHomeStore, create_server
from server.test_mqtt_bridge import FakeMQTTClient


class AutoModeTests(unittest.TestCase):
    def setUp(self):
        self.store = SmartHomeStore()
        self.client = FakeMQTTClient()
        self.bridge = MqttBridge(
            self.store,
            host="io.adafruit.com",
            username="adafruit-user",
            password="test-password",
            client=self.client,
        )
        self.server = create_server(
            "127.0.0.1",
            0,
            store=self.store,
            auth_secret="test-secret-with-more-than-thirty-two-characters",
            device_key="test-device-key-with-more-than-thirty-two-characters",
            mqtt_bridge=self.bridge,
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"
        _, result = self.request_json(
            "POST",
            "/api/auth/register",
            {"name": "Test", "email": f"{uuid.uuid4()}@example.com", "password": "valid-pass-123"},
        )
        self.token = result["token"]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request_json(self, method, path, payload=None, token=None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(self.base_url + path, data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8"))

    def esp32_reports(self, payload):
        self.bridge._on_message(
            self.client,
            None,
            SimpleNamespace(topic="adafruit-user/f/blue-state", payload=payload),
        )

    def test_app_sets_mode_and_esp32_confirms(self):
        self.bridge.connected.set()
        status, result = self.request_json(
            "POST", "/api/auto-mode", {"mode": "tudong", "threshold": 28.5}, self.token
        )
        self.assertEqual(status, 202)
        self.assertEqual(result["mode"], "TUDONG")
        self.assertEqual(
            self.client.published,
            [("adafruit-user/f/blue-command", "TUDONG 28.5", 1, False)],
        )
        _, state = self.request_json("GET", "/api/auto-mode", token=self.token)
        self.assertEqual(state["pending"]["mode"], "TUDONG")
        self.assertIsNone(state["mode"])

        self.esp32_reports(b"TUDONG 28.5")
        _, state = self.request_json("GET", "/api/auto-mode", token=self.token)
        self.assertTrue(state["available"])
        self.assertEqual(state["mode"], "TUDONG")
        self.assertEqual(state["threshold"], 28.5)
        self.assertIsNone(state["pending"])

    def test_mode_report_does_not_change_light_state(self):
        before = self.store.get_device("blue")["status"]
        self.esp32_reports(b"TAY 30.0")
        self.assertEqual(self.store.get_device("blue")["status"], before)
        self.esp32_reports(b"ON")
        self.assertEqual(self.store.get_device("blue")["status"], "ON")
        self.assertEqual(self.bridge.get_auto_mode()["mode"], "TAY")

    def test_rejects_bad_mode_and_threshold(self):
        self.bridge.connected.set()
        for payload in (
            {"mode": "BAT", "threshold": 30},
            {"mode": "TAY", "threshold": "30"},
            {"mode": "TAY", "threshold": 100},
            {"mode": "TAY"},
        ):
            status, _ = self.request_json("POST", "/api/auto-mode", payload, self.token)
            self.assertEqual(status, 400, payload)
        self.assertEqual(self.client.published, [])

    def test_requires_login(self):
        status, _ = self.request_json("POST", "/api/auto-mode", {"mode": "TAY", "threshold": 30})
        self.assertEqual(status, 401)
        status, _ = self.request_json("GET", "/api/auto-mode")
        self.assertEqual(status, 401)

    def test_returns_503_when_broker_disconnected(self):
        status, _ = self.request_json(
            "POST", "/api/auto-mode", {"mode": "TAY", "threshold": 30}, self.token
        )
        self.assertEqual(status, 503)

    def test_stale_pending_command_expires(self):
        self.bridge.connected.set()
        self.bridge.publish_auto_mode("TAY", 25)
        self.bridge._auto_mode_pending_at = (
            time.monotonic() - bridge_module.AUTO_MODE_PENDING_SECONDS - 1
        )
        self.assertIsNone(self.bridge.get_auto_mode()["pending"])


if __name__ == "__main__":
    unittest.main()
