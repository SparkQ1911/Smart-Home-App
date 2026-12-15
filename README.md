# Smart Home App

Ứng dụng Flutter bằng tiếng Việt để giám sát cảm biến và điều khiển thiết bị
IoT thông qua REST API và MQTT bridge. Người dùng đăng ký/đăng nhập bằng email và mật khẩu;
app gọi REST API Python trên laptop; server nối API với cloud MQTT Adafruit IO.
Địa chỉ REST API được cấu hình khi chạy/build app và không hiển thị trong
**Cài đặt**.

## Yêu cầu

- Flutter SDK 3.27 trở lên và Dart SDK 3.6 trở lên.
- Edge/Chrome để chạy thử trên Web; Android Studio/Android SDK hoặc thiết bị
  Android đã bật USB debugging để chạy trên Android.
- Server REST API có thể truy cập từ thiết bị chạy ứng dụng.

## Cài đặt và chạy

Từ thư mục dự án:

```powershell
flutter pub get
flutter run
```

Chạy trên trình duyệt Edge:

```powershell
flutter run -d edge
```

Chạy trên Android: bật USB debugging và kết nối điện thoại, hoặc mở Android
Studio để tạo Android Emulator; sau đó kiểm tra thiết bị và chạy:

```powershell
flutter devices
flutter run -d <device-id>
```

Lần đầu Flutter mới tạo cấu hình Web, có thể thêm nền tảng Web bằng:

```powershell
flutter create --platforms=web .
```

Phân tích mã nguồn:

```powershell
flutter analyze
```

Nếu thư mục `android/` chưa được tạo bởi Flutter SDK, tạo cấu hình nền tảng
Android trước khi chạy:

```powershell
flutter create --platforms=android .
```

## Tài khoản và kết nối API

Màn hình đầu tiên cho phép tạo tài khoản hoặc đăng nhập. Ở chế độ MySQL, tài
khoản được lưu trong bảng `nguoi_dung`; ở chế độ mô phỏng, tài khoản được lưu
trong SQLite. Mật khẩu được băm ở server và access token được lưu trong vùng
lưu trữ an toàn của Android. Trong **Cài đặt**, người dùng xem tên/email,
vai trò (`vai_tro`), đăng xuất hoặc xóa tài khoản. Xóa tài khoản yêu cầu nhập
lại mật khẩu và chỉ xóa hồ sơ đăng nhập, không xóa dữ liệu cảm biến/thiết bị
dùng chung. Vai trò được trả về trong hồ sơ tài khoản; chính sách hạn chế thao
tác theo từng vai trò cần được định nghĩa riêng.

API gốc được cấu hình qua `SMART_HOME_SERVER_URL` khi build; người dùng không
thể chỉnh sửa nó trong giao diện. Không nhúng AIO Key vào Flutter. Ví dụ chạy
app trên điện thoại cùng Wi-Fi với laptop:

```powershell
flutter run --dart-define=SMART_HOME_SERVER_URL=http://192.168.1.10:8080
```

Thay `192.168.1.10` bằng IPv4 của máy đang chạy server. Điện thoại Android
thật phải cùng mạng LAN với máy server; Android Emulator dùng
`http://10.0.2.2:8080` để truy cập máy host. HTTP chỉ được bật trong bản
Android debug để thử server LAN; bản release cần API HTTPS.

### Server và ESP32 thật qua MQTT

Server mẫu chạy bằng Python 3 và cần cài thư viện trong `server\requirements.txt`.
Bridge dùng [Adafruit IO MQTT](https://io.adafruit.com/api/docs/mqtt) qua TLS.
Tạo tài khoản Adafruit IO, lấy username và AIO Key trong dashboard, rồi tạo
các feed có đúng key sau:

`sensor-temperature`, `sensor-humidity`, `yellow-command`, `yellow-state`,
`blue-command`, `blue-state`, `green-command`, `green-state`, `red-command`,
`red-state`. Adafruit IO free account có giới hạn tốc độ publish theo tài
khoản; xem [tài liệu MQTT chính thức](https://io.adafruit.com/api/docs/mqtt)
để biết giới hạn hiện hành.

```powershell
$env:MQTT_HOST = "io.adafruit.com"
$env:MQTT_PORT = "8883"
$env:MQTT_USERNAME = "<adafruit-io-username>"
$env:MQTT_PASSWORD = "<adafruit-io-key>"
```

Trong cửa sổ PowerShell chạy server, đặt username và AIO Key vào
`MQTT_USERNAME` / `MQTT_PASSWORD`. Không commit AIO Key hoặc chia sẻ nó trong
chat. Chỉ ESP32 và server bridge dùng credentials MQTT; Flutter gọi REST API,
không kết nối broker bằng AIO Key.

Feed command/state được tách riêng để MQTT echo không tạo vòng lặp. Firmware
ánh xạ `yellow` → LED vàng, `blue` → xanh dương, `green` → xanh lá, `red` →
đỏ. GPIO giữ theo firmware PlatformIO đang dùng: đỏ (`red`) → 18, vàng
(`yellow`) → 19, xanh lá (`green`) → 22, xanh dương (`blue`) → 23.
`main.py`, `offline_test.py` và `diagram.json` dùng cùng mapping này.

Trên ESP32, sao chép `machine_config.py.example` thành `machine_config.py`, điền
Wi-Fi, Adafruit IO username, AIO Key và PEM CA tin cậy có thể xác thực chứng
chỉ của `io.adafruit.com`, rồi tải `main.py` và `machine_config.py` lên board.
Không commit file cấu hình có credentials. Không dùng placeholder hoặc tải
chứng chỉ không kiểm chứng. Firmware đồng bộ thời gian qua NTP và bắt buộc
xác thực chứng chỉ broker khi kết nối TLS tới `io.adafruit.com:8883`; nếu thiếu
CA hoặc không đồng bộ được thời gian thì không kết nối. ESP32 nghe các feed
`*-command` và báo trạng thái qua feed `*-state`. Bridge chỉ xác nhận lệnh khi
nhận trạng thái mong muốn. Trạng thái lệnh chờ được giữ trong RAM và hết hạn
sau 30 giây. Khi lỗi kết nối, firmware tăng dần thời gian chờ thử lại từ 5 lên
tối đa 60 giây để tránh gửi quá nhiều yêu cầu kết nối. Mỗi lần nối Wi-Fi chờ
tối đa 15 giây; nếu thất bại, firmware tiếp tục vòng thử lại thay vì treo ở
bước khởi động.

GPIO mapping lấy theo PlatformIO đang dùng: đỏ 18, vàng 19, xanh lá 22, xanh
dương 23. LED active-high cần điện trở 220 Ω; đây không phải sơ đồ đấu tải
điện lưới. Khi chuyển firmware, kiểm tra dây khi đã ngắt nguồn: điện trở nối
tiếp LED, cực tính LED, GND chung và rail GND trên breadboard. Nếu đèn chỉ
sáng khi chạm tay, kiểm tra dây/GND lỏng hoặc rail bị ngắt; không kết luận
ngay là lỗi code. Không nối tải điện lưới trực tiếp vào GPIO.

### Mô phỏng ESP32 trên máy tính (không cần board, MySQL hoặc MQTT)

Server có chế độ mô phỏng tích hợp: một ESP32 ảo nhận lệnh bật/tắt qua hàng
đợi API, xác nhận trạng thái của bốn LED và phát số đo DHT22 mẫu. Tài khoản,
trạng thái thiết bị, số đo mới nhất và lịch sử được lưu bền trong file SQLite
`server\smart_home_simulation.sqlite3`; khởi động lại server không xóa dữ liệu.
Có thể đổi vị trí file bằng `SMART_HOME_SQLITE_PATH`. Chế độ này không kết nối
Adafruit IO, không cần MySQL service và không cần dùng AIO Key.

Trong PowerShell thứ nhất, chạy server:

```powershell
$env:SMART_HOME_SIMULATION = "1"
$env:SMART_HOME_HOST = "0.0.0.0"
$env:SMART_HOME_PORT = "8080"
$env:SMART_HOME_AUTH_SECRET = (python -c "import secrets; print(secrets.token_urlsafe(32))")
$env:SMART_HOME_DEVICE_KEY = (python -c "import secrets; print(secrets.token_urlsafe(32))")
$env:SMART_HOME_SIMULATED_TEMPERATURE = "28.5"
$env:SMART_HOME_SIMULATED_HUMIDITY = "65"
python server\smart_home_server.py
```

Server trả `storage: sqlite` tại `http://127.0.0.1:8080/api/health`. Để chạy
app trên cùng máy, mở PowerShell thứ hai:

```powershell
flutter run --dart-define=SMART_HOME_SERVER_URL=http://127.0.0.1:8080
```

Android Emulator dùng `http://10.0.2.2:8080`; trên điện thoại thật thay
`127.0.0.1` bằng IPv4 của laptop và để điện thoại cùng mạng LAN. Tạo
tài khoản/đăng nhập trong app; khi bấm công tắc, ESP32 ảo
xác nhận lệnh, app cập nhật trạng thái và server ghi lịch sử trong SQLite.
Giá trị nhiệt độ/độ ẩm mẫu có thể đổi bằng hai biến
`SMART_HOME_SIMULATED_TEMPERATURE` (−40…80°C) và
`SMART_HOME_SIMULATED_HUMIDITY` (0…100%). Đây là dữ liệu giả lập, không phải
số đo cảm biến vật lý. Dừng server bằng `Ctrl+C`.

Nếu điện thoại Android kết nối laptop bằng USB và đã bật USB debugging, có
thể dùng tunnel thay cho Wi-Fi chung:

```powershell
adb reverse tcp:8080 tcp:8080
flutter run -d <device-id> --dart-define=SMART_HOME_SERVER_URL=http://127.0.0.1:8080
```

Chạy lại `adb reverse` sau khi rút/cắm lại điện thoại. Giữ server chạy trên
laptop trong lúc dùng app; tunnel chỉ áp dụng cho kết nối USB hiện tại.

### Chạy server local cho demo lớp (không dùng Render)

Luồng demo:

```text
Flutter trên điện thoại ──REST/LAN──> Python API + MySQL trên laptop
                                              │
                                      MQTT over TLS 8883
                                              ▼
                                      Adafruit IO cloud
                                              │ MQTT over TLS 8883
                                              ▼
                                      ESP32 MicroPython
```

Server Python chạy trên laptop; Flutter không kết nối trực tiếp Adafruit IO và
không chứa AIO Key. ESP32 và server dùng chung Adafruit IO làm MQTT broker.
Không cần tunnel khi điện thoại và laptop ở cùng mạng LAN.

1. Cài MySQL 8 và import schema một lần:

   ```powershell
   cmd /c "mysql -u root -p < tao_csdl.sql"
   ```

2. Từ PowerShell tại thư mục dự án, cài dependencies:

   ```powershell
   python -m pip install -r server\requirements.txt
   ```

3. Đặt cấu hình server trong cùng cửa sổ PowerShell. Nhập mật khẩu MySQL khi
   được hỏi; MQTT username/key được đọc từ file cấu hình local bị Git ignore:

   ```powershell
   $env:SMART_HOME_HOST = "0.0.0.0"
   $env:SMART_HOME_PORT = "8080"
   $env:MYSQL_HOST = "127.0.0.1"
   $env:MYSQL_PORT = "3306"
   $env:MYSQL_DATABASE = "nha_thong_minh"
   $env:MYSQL_USER = "root"
   $env:MYSQL_PASSWORD = Read-Host "MySQL password"
   $env:SMART_HOME_AUTH_SECRET = (python -c "import secrets; print(secrets.token_urlsafe(32))")
   $env:SMART_HOME_DEVICE_KEY = (python -c "import secrets; print(secrets.token_urlsafe(32))")
   $config = Get-Content code_ESP32_va_trang_thu\machine_config.py -Raw
   $env:MQTT_USERNAME = [regex]::Match($config, '(?m)^MQTT_USERNAME\s*=\s*"([^"]+)"').Groups[1].Value
   $env:MQTT_PASSWORD = [regex]::Match($config, '(?m)^MQTT_PASSWORD\s*=\s*"([^"]+)"').Groups[1].Value
   python server\smart_home_server.py
   ```

   Không chụp màn hình hoặc gửi secrets. Trên laptop, mở
   `http://127.0.0.1:8080/api/health`; cần thấy `"storage":"mysql"`.

4. Kết nối laptop, điện thoại và ESP32 vào cùng hotspot/router. ESP32 cần Wi-Fi
   2.4 GHz và kết nối ra Internet TCP 8883 tới Adafruit IO. Wi-Fi trường có thể
   chặn MQTT hoặc cô lập các client; hotspot riêng thường phù hợp demo hơn.
   Nếu dùng hotspot điện thoại, xác nhận các thiết bị được phép giao tiếp với
   nhau. Trên điện thoại mở `http://<IPv4-của-laptop>:8080/api/health` để thử.
   Lấy IP laptop bằng `ipconfig`; cho phép Python/port 8080 trên Windows
   Firewall Private network nếu được hỏi, không tắt toàn bộ firewall.

5. Chạy Flutter với IP laptop:

   ```powershell
   flutter run --dart-define=SMART_HOME_SERVER_URL=http://<IPv4-của-laptop>:8080
   ```

   Thay `<IPv4-của-laptop>` bằng địa chỉ thật. Android Emulator dùng
   `http://10.0.2.2:8080`; điện thoại thật không dùng `localhost`.

App tự làm mới dữ liệu mỗi 3 giây. ESP32 MicroPython dùng MQTT broker cố định
`io.adafruit.com:8883`; Quick Tunnel không phải IoT cloud và không cần thiết
cho demo cùng LAN. Hỏi giáo viên xác nhận mô hình
`Flutter → Python REST trên laptop → Adafruit IO MQTT → ESP32` có phù hợp hay
yêu cầu app publish trực tiếp lên Adafruit IO. Không nhúng AIO Key account
vào Flutter vì người dùng có thể trích xuất key từ ứng dụng.

### Nạp ESP32 bằng Arduino IDE

Thư mục `code_ESP32_va_trang_thu/smart_home_esp32` chứa firmware Arduino C++
tương ứng với firmware MicroPython hiện có.

1. Trong Arduino IDE cài ESP32 board package **Espressif Systems** (Arduino
   ESP32 Core), sau đó cài thư viện **PubSubClient** và **DHT sensor library**
   của Adafruit.
2. Mở `smart_home_esp32.ino`, điền Wi-Fi và AIO Key vào
   `machine_config.h` (file này đã được `.gitignore`).
3. Chọn board `ESP32 Dev Module`, đúng cổng COM, rồi Upload.
4. Mở Serial Monitor ở `115200 baud` để kiểm tra Wi-Fi, MQTT và DHT22.

Firmware dùng GPIO 19, 23, 22, 18 cho 4 LED và GPIO 15 cho DHT22; cấu trúc
điều khiển/feed MQTT giữ nguyên như phiên bản MicroPython.

### Chuyển ESP32 từ PlatformIO C++ sang MicroPython

Thao tác này xóa firmware C++ hiện có. Đóng Serial Monitor/PlatformIO trước;
chỉ tiếp tục khi đã xác nhận board COM4 và mạch LED active-high. Không nối tải
điện lưới trực tiếp vào GPIO.

1. Cài esptool/mpremote và tải firmware stable chính thức cho ESP32/WROOM:

   ```powershell
   python -m pip install esptool mpremote
   $firmware = "$env:TEMP\ESP32_GENERIC-20260824-v1.29.0.bin"
   Invoke-WebRequest `
     -Uri "https://micropython.org/resources/firmware/ESP32_GENERIC-20260824-v1.29.0.bin" `
     -OutFile $firmware
   ```

2. Xem dung lượng flash (`flash-id`) và sao lưu trước khi xóa. Ví dụ board có
   flash 4 MiB:

   ```powershell
   python -m esptool --chip esp32 --port COM4 flash-id
   python -m esptool --chip esp32 --port COM4 read-flash 0x0 0x400000 `
     "$env:USERPROFILE\esp32-before-micropython.bin"
   ```

3. Xóa flash và nạp firmware từ địa chỉ `0x1000`:

   ```powershell
   python -m esptool --chip esp32 --port COM4 erase-flash
   python -m esptool --chip esp32 --port COM4 --baud 460800 `
     write-flash 0x1000 $firmware
   ```

   Nếu không vào bootloader, giữ nút BOOT khi bắt đầu nạp rồi thả khi bắt đầu
   ghi. Nếu tốc độ cao lỗi, bỏ `--baud 460800`.

4. Cài MQTT client và chép firmware/cấu hình local lên board:

   ```powershell
   mpremote connect COM4 mip install umqtt.simple
   mpremote connect COM4 fs cp code_ESP32_va_trang_thu\main.py :main.py
   mpremote connect COM4 fs cp code_ESP32_va_trang_thu\machine_config.py :machine_config.py
   mpremote connect COM4 reset
   ```

   `machine_config.py` chứa Wi-Fi, AIO Key và CA; giữ file local, không commit
   hay gửi qua chat. Mở serial monitor 115200 baud; cần thấy MQTT kết nối và
   subscribe thành công. Nếu ESP32 không vào mạng, kiểm tra Wi-Fi 2.4 GHz và
   quyền outbound TCP 8883 trước khi đổi code.

## Endpoint và JSON mặc định

Đường dẫn tập trung trong `lib/services/api_service.dart`, lớp `ApiEndpoints`; sửa nội bộ tại đó nếu
Server dùng API khác. Endpoint không được hiển thị trong màn hình Cài đặt.

| Phương thức | Endpoint | Dữ liệu mong đợi |
|---|---|---|
| POST | `/api/simulator/publish` | Client REST gửi sensor JSON + `X-Device-Key`; không dùng bởi firmware MQTT |
| GET | `/api/sensors/latest` | `{ "rooms": [...], "updatedAt": "..." }`; app lấy số đo mới nhất |
| GET | `/api/devices` | `{ "devices": [{ "id": "...", "name": "...", "type": "light", "status": "OFF", "room": "..." }] }` |
| GET | `/api/devices/{id}/status` | `{ "status": "ON" }` hoặc `{ "status": "OFF" }` |
| POST | `/api/devices/{id}/control` | App gửi desired state; trả HTTP 202 + `commandId` |
| GET | `/api/devices/{id}/commands/{commandId}` | App kiểm tra pending/completed/failed |
| GET | `/api/iot/devices/{id}/commands/pending` | Endpoint tương thích cho firmware REST cũ; firmware MQTT hiện tại không dùng |
| POST | `/api/iot/devices/{id}/state` | Firmware REST cũ báo trạng thái |
| GET | `/api/history` | `{ "history": [...] }` |
| POST | `/api/auth/register` | Đăng ký; trả token và hồ sơ (bản code cục bộ) |
| POST | `/api/auth/login` | Đăng nhập; trả token và hồ sơ (bản code cục bộ) |
| GET | `/api/auth/me` | Hồ sơ hiện tại; cần Bearer token (bản code cục bộ) |
| DELETE | `/api/auth/me` | Xóa tài khoản, cần token và xác nhận mật khẩu (bản code cục bộ) |

Trong code cục bộ, API app yêu cầu Bearer token; API ESP32 yêu cầu
`X-Device-Key` chỉ dùng cho firmware REST cũ; firmware MQTT xác thực với
Adafruit IO bằng username và AIO Key. MQTT bridge tắt nếu chưa cấu hình key.

Thiết bị theo ví dụ:

```json
{
  "id": "device_01",
  "name": "Đèn phòng khách",
  "type": "light",
  "status": "OFF"
}
```

Lệnh điều khiển được lưu trạng thái `pending`. MQTT bridge gửi lệnh lên topic
thiết bị tương ứng; ESP32 publish trạng thái thực tế và bridge cập nhật lệnh.
App polling trạng thái command; chỉ cập nhật giao diện khi
nhận `completed` với reported state. Nếu ESP32 không phản hồi trong 20 giây,
App báo timeout và không giả vờ rằng thiết bị đã đổi trạng thái. Mỗi thiết bị
chỉ có một lệnh đang chờ; lệnh chờ cũ hơn 30 giây hết hạn.

## Kiến trúc hệ thống và luồng dữ liệu

```text
Flutter trên điện thoại ──REST qua LAN──> Python API + MySQL trên laptop
                                                    │
                                              MQTT TLS 8883
                                                    ▼
                                           Adafruit IO cloud
                                                    │
                                              MQTT TLS 8883
                                                    ▼
                                           ESP32 MicroPython
```

### 1. Thiết bị IoT đẩy dữ liệu lên

1. ESP32 MicroPython kết nối Wi-Fi và Adafruit IO MQTT bằng username/AIO Key
   qua TLS.
2. Firmware nhận lệnh trên bốn feed `*-command`, điều khiển LED GPIO và gửi
   trạng thái thực tế qua feed `*-state`.
3. MQTT bridge kiểm tra trạng thái thiết bị, ghi vào MySQL để app đọc.

Firmware hiện tại chưa đọc/publish DHT22; màn hình cảm biến sẽ chưa có số đo
từ board thật cho đến khi phần này được bổ sung. Bridge vẫn có feed và API
cảm biến để dùng khi đã có dữ liệu.

Ví dụ payload mà API cảm biến có thể trả về khi đã có dữ liệu:

```json
{
  "rooms": [
    {"room": "Phòng khách", "temperature": 28.5, "humidity": 60.0},
    {"room": "Nhà bếp", "temperature": 29.0, "humidity": 57.5}
  ]
}
```

Firmware cho thiết bị thật nằm ở `code_ESP32_va_trang_thu\main.py`. Firmware
đăng ký bốn topic điều khiển, áp dụng lệnh lên GPIO, rồi publish trạng thái
thực tế để server xác nhận.

### 2. App lấy dữ liệu từ server bằng cách nào?

App không đọc trực tiếp MySQL; chỉ server được kết nối database.
`ApiService` gửi HTTP GET/POST tới REST API,
nhận JSON, chuyển thành model Dart; `SmartHomeProvider` đưa dữ liệu lên màn
hình. Khi đăng nhập thành công, app gửi `Authorization: Bearer <token>` cho
các endpoint cần xác thực.

- Màn hình cảm biến gọi `GET /api/sensors/latest`. App đang polling khoảng
  mỗi 3 giây; người dùng cũng có thể kéo xuống để làm mới.
- Màn hình thiết bị gọi `GET /api/devices` để lấy tên, phòng, loại và trạng
  thái ON/OFF.
- Lịch sử gọi `GET /api/history`; lịch sử đổi trạng thái được lưu trong SQL.
- Khi bật/tắt, app gửi `POST /api/devices/{id}/control` với
  `{"state":"ON"}` hoặc `{"state":"OFF"}`. App chỉ đổi UI theo trạng thái
  server trả về, không tự coi lệnh gửi đi là thành công.
- `updatedAt` trong response sensor giúp app hiển thị thời điểm số đo được
  cập nhật; `rooms[]` là các phòng và giá trị riêng của mỗi phòng.

### 3. Cơ chế lệnh cho thiết bị thật

Khi app gửi lệnh, REST API publish lệnh lên Adafruit IO feed tương ứng. ESP32
áp dụng lệnh và báo trạng thái lên feed state riêng; bridge cập nhật trạng
thái thiết bị và app nhận kết quả qua REST API. Xác minh điều khiển end-to-end
bằng cách kiểm tra phản hồi của từng GPIO/LED; dữ liệu cảm biến chưa thuộc
firmware hiện tại.

Luồng điều khiển app–ESP32 dùng MQTT; app chỉ giao tiếp với REST API:

```text
App --POST desired state--> Python REST API --MQTT TLS--> Adafruit IO
Adafruit IO --MQTT TLS--> ESP32 --MQTT actual state--> bridge --> MySQL
App --GET device state--> Python REST API --> hiển thị trạng thái
```

Server chỉ cập nhật trạng thái ON/OFF bền vững sau khi nhận trạng thái thực
tế từ ESP32. Lệnh có `commandId`, `deviceId`, `desiredState`, `createdAt`,
`status`; phản hồi có `commandId`, `reportedState`, `reportedAt`. Lệnh chỉ
nằm trong RAM cho tới khi hoàn tất hoặc server khởi động lại.

### 4. Thiết kế cơ sở dữ liệu

Backend dùng trực tiếp các bảng trong `tao_csdl.sql`:

| Bảng | Dữ liệu được lưu |
|---|---|
| `nguoi_dung` | Email đăng nhập, tên hiển thị và password hash PBKDF2; không lưu mật khẩu rõ |
| `thiet_bi` | Thiết bị app/ESP32, trạng thái, phòng và mã định danh API |
| `lich_su_trang_thai` | Trạng thái/action và thời điểm đổi trạng thái |
| `du_lieu_cam_bien` | Mỗi lần đo nhiệt độ/độ ẩm từ cảm biến |

Server tự thêm các cột cần cho API vào database đã tạo từ script. Các lần đo
được lưu liên tục; `GET /api/sensors/latest` chỉ trả số đo mới nhất mỗi phòng.
Các lệnh đang chờ vẫn ở RAM và mất khi server dừng; tài khoản, trạng thái thiết
bị, lịch sử và số đo đã ghi được khôi phục từ MySQL.

### Phân công phần việc cho nhóm

- **IoT:** nối LED với ESP32, kết nối Wi-Fi/MQTT TLS, nhận feed lệnh và
  publish feed trạng thái thực tế. Đọc DHT22 là phần việc cần bổ sung nếu
  muốn có dữ liệu cảm biến từ board.
- **Server trung gian:** định nghĩa REST/MQTT contract, xác thực, kiểm tra
  payload, lưu MySQL, cung cấp sensor/device/history API, chuyển lệnh và
  ghi log/lỗi.
- **App:** đăng nhập, gọi REST API (HTTP trong demo LAN; HTTPS khi triển khai),
  parse JSON, hiển thị sensor và
  ON/OFF, gửi lệnh, hiển thị loading/lỗi/trạng thái được server xác nhận.
- **Kiểm thử tích hợp:** dùng chung ví dụ JSON và device/sensor IDs; xác minh
  lệnh đi từ app đến ESP32 và trạng thái quay lại. Kiểm tra luồng cảm biến
  sau khi firmware DHT22 được triển khai.

Deliverable tuần 1–2 nên gồm sơ đồ kiến trúc, luồng dữ liệu hai chiều,
API contract/JSON mẫu, sơ đồ collection và demo kiểm thử. Cần trình bày riêng
phần đã chạy được và phần dự kiến (đặc biệt MySQL production và lệnh relay
thật).
