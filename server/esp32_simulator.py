import math
import threading
import time
from datetime import datetime, timezone


LED_PINS = {
    "yellow": 19,
    "blue": 23,
    "green": 22,
    "red": 18,
}


class Esp32Simulator:
    def __init__(
        self,
        store,
        temperature=28.5,
        humidity=65.0,
        poll_interval=0.1,
        sensor_interval=5.0,
    ):
        self.store = store
        self.temperature = self._bounded_number(
            temperature, "temperature", -40.0, 80.0
        )
        self.humidity = self._bounded_number(humidity, "humidity", 0.0, 100.0)
        if poll_interval <= 0 or sensor_interval <= 0:
            raise ValueError("Các chu kỳ mô phỏng phải lớn hơn 0.")
        self.poll_interval = poll_interval
        self.sensor_interval = sensor_interval
        stored_states = {
            device["id"]: device["status"] for device in store.list_devices()
        }
        self.led_states = {
            device_id: stored_states.get(device_id, "OFF")
            for device_id in LED_PINS
        }
        self._stop_event = threading.Event()
        self._thread = None
        self._next_sensor_read = 0.0

    @staticmethod
    def _bounded_number(value, name, minimum, maximum):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} phải là số.")
        if not math.isfinite(value) or not minimum <= value <= maximum:
            raise ValueError(f"{name} phải trong khoảng {minimum} đến {maximum}.")
        return float(value)

    def start(self):
        if self._thread is not None and self._thread.is_alive():
            raise RuntimeError("ESP32 simulator đang chạy.")
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            name="esp32-simulator",
            daemon=True,
        )
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=max(1.0, self.poll_interval * 4))
            if self._thread.is_alive():
                raise RuntimeError("ESP32 simulator không dừng đúng hạn.")
            self._thread = None

    def tick(self, current_time=None):
        current_time = time.monotonic() if current_time is None else current_time
        if current_time >= self._next_sensor_read:
            updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            self.store.publish_sensors(
                [
                    {
                        "room": "Phòng khách",
                        "temperature": self.temperature,
                        "humidity": self.humidity,
                        "updatedAt": updated_at,
                    }
                ],
                updated_at,
            )
            self._next_sensor_read = current_time + self.sensor_interval

        for device_id in LED_PINS:
            command = self.store.get_pending_device_command(device_id)
            if command is None:
                continue
            state = command["desiredState"]
            if state not in {"ON", "OFF"}:
                raise ValueError(f"Lệnh mô phỏng không hợp lệ cho {device_id}.")
            previous_state = self.led_states[device_id]
            self.led_states[device_id] = state
            self.store.report_device_state(device_id, state, command["id"])
            if previous_state != state:
                print(
                    f"ESP32 giả lập: LED {device_id} GPIO "
                    f"{LED_PINS[device_id]} -> {state}.",
                    flush=True,
                )

    def _run(self):
        print(
            "ESP32 simulator đang chạy: 4 LED và DHT22 "
            f"({self.temperature:.1f}°C, {self.humidity:.1f}%).",
            flush=True,
        )
        while not self._stop_event.is_set():
            self.tick()
            self._stop_event.wait(self.poll_interval)
