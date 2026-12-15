import json
import threading
import tempfile
import unittest
from pathlib import Path
from urllib.request import Request, urlopen

from server.esp32_simulator import Esp32Simulator, LED_PINS
from server.smart_home_server import SQLiteStore, SmartHomeStore, create_server


AUTH_SECRET = "test-secret-with-more-than-thirty-two-characters"
DEVICE_KEY = "test-device-key-with-more-than-thirty-two-characters"


class Esp32SimulatorTests(unittest.TestCase):
    def setUp(self):
        self.store = SmartHomeStore()
        self.server = create_server(
            "127.0.0.1",
            0,
            store=self.store,
            auth_secret=AUTH_SECRET,
            device_key=DEVICE_KEY,
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"
        self.simulator = Esp32Simulator(
            self.store,
            temperature=29.5,
            humidity=61,
        )

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request_json(self, method, path, payload=None, token=None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(
            self.base_url + path,
            data=body,
            headers=headers,
            method=method,
        )
        with urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))

    def test_simulates_app_commands_led_states_history_and_dht22(self):
        _, registration = self.request_json(
            "POST",
            "/api/auth/register",
            {
                "name": "Simulator test",
                "email": "simulator@example.com",
                "password": "valid-pass-123",
            },
        )
        token = registration["token"]
        desired_states = {
            "yellow": "OFF",
            "blue": "ON",
            "green": "ON",
            "red": "ON",
        }
        commands = {}
        for device_id, state in desired_states.items():
            _, command = self.request_json(
                "POST",
                f"/api/devices/{device_id}/control",
                {"state": state},
                token=token,
            )
            commands[device_id] = command["commandId"]

        self.simulator.tick(current_time=100)

        self.assertEqual(set(LED_PINS), set(desired_states))
        self.assertEqual(self.simulator.led_states, desired_states)
        for device_id, command_id in commands.items():
            _, result = self.request_json(
                "GET",
                f"/api/devices/{device_id}/commands/{command_id}",
                token=token,
            )
            self.assertEqual(result["status"], "completed")
            self.assertEqual(result["reportedState"], desired_states[device_id])

        _, sensors = self.request_json(
            "GET",
            "/api/sensors/latest",
            token=token,
        )
        self.assertEqual(sensors["rooms"][0]["temperature"], 29.5)
        self.assertEqual(sensors["rooms"][0]["humidity"], 61.0)

        _, history = self.request_json(
            "GET",
            "/api/history",
            token=token,
        )
        changed_devices = {
            item["deviceId"]
            for item in history["history"]
            if item["action"] == "reported_on"
        }
        self.assertEqual(changed_devices, {"blue", "green", "red"})

    def test_rejects_sensor_values_outside_dht22_range(self):
        with self.assertRaises(ValueError):
            Esp32Simulator(self.store, temperature=81)
        with self.assertRaises(ValueError):
            Esp32Simulator(self.store, humidity=101)

    def test_sqlite_persists_account_led_history_and_sensor_across_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "simulation.sqlite3"
            store = SQLiteStore(database_path)
            email = "persistent@example.com"
            password = "valid-pass-123"
            store.create_user("Persistent Test", email, password)
            store.enqueue_device_command("yellow", "OFF")

            simulator = Esp32Simulator(store, temperature=29.5, humidity=61)
            simulator.tick(current_time=100)

            restored_store = SQLiteStore(database_path)
            self.assertEqual(restored_store.health()["storage"], "sqlite")
            self.assertIsNotNone(
                restored_store.authenticate_user(email, password)
            )
            self.assertEqual(restored_store.get_device("yellow")["status"], "OFF")
            self.assertEqual(
                restored_store.list_history()[0]["action"], "reported_off"
            )
            self.assertEqual(
                restored_store.get_latest_sensors()["rooms"][0]["temperature"],
                29.5,
            )


if __name__ == "__main__":
    unittest.main()
