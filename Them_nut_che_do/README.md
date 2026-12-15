# Thêm nút chế độ Tay / Tự động (15/12/2026)

Thư mục này chỉ chứa các file **đã sửa hoặc thêm mới**, đặt đúng đường dẫn như trong kho `smart_home_app` (bản 2026-12-14). Chép đè vào kho là xong.

## Tính năng
Trong app, tab **Thiết bị** có khung **"Chế độ đèn nhà bếp"**:
- Chọn **Tay** hoặc **Tự động**, nhập **ngưỡng nhiệt độ** (0 đến 80 °C), bấm **Gửi**.
- Chế độ Tự động: nhiệt độ cao hơn ngưỡng thì đèn nhà bếp (đèn xanh dương, `blue`) tự bật, thấp hơn ngưỡng trừ 1 °C thì tự tắt.
- Dòng cuối khung hiện chế độ mà ESP32 báo về, ví dụ "ESP32 đang chạy: Tự động, ngưỡng 30,0 °C".

## Luồng chạy
App gọi `POST /api/auto-mode` với `{"mode": "TUDONG", "threshold": 28.5}`. Server gửi chữ `TUDONG 28.5` vào feed `blue-command` trên Adafruit IO. ESP32 đổi chế độ rồi báo lại `TUDONG 28.5` ở feed `blue-state`. Server ghi nhớ giá trị đó, app hỏi lại bằng `GET /api/auto-mode` mỗi 3 giây.

**Không tạo feed mới**, vì Adafruit IO miễn phí chỉ cho 10 feed và mình đã dùng đủ 10. Lệnh chế độ đi chung feed của đèn `blue`. Đèn vẫn dùng `ON` / `OFF` như cũ, còn chữ bắt đầu bằng `TAY` hoặc `TUDONG` là lệnh chế độ.

## Danh sách file
| File | Mới / sửa | Nội dung |
|---|---|---|
| `server/mqtt_bridge.py` | sửa | gửi lệnh chế độ, nhận chế độ ESP32 báo về (`blue-state`), lệnh chờ quá 120 giây thì bỏ |
| `server/smart_home_server.py` | sửa | thêm `GET` và `POST /api/auto-mode` (phải đăng nhập) |
| `server/test_auto_mode.py` | mới | 6 test cho phần chế độ |
| `lib/models/auto_mode.dart` | mới | dữ liệu chế độ |
| `lib/widgets/auto_mode_card.dart` | mới | khung chọn chế độ và ngưỡng |
| `lib/services/api_service.dart` | sửa | thêm `getAutoMode`, `setAutoMode` |
| `lib/providers/smart_home_provider.dart` | sửa | thêm `loadAutoMode`, `setAutoMode`; cập nhật chế độ mỗi 3 giây |
| `lib/screens/devices_screen.dart` | sửa | đặt khung chế độ lên đầu tab Thiết bị (chỉ khi nối server thật) |
| `test/auto_mode_card_test.dart` | mới | thử giao diện khung chế độ |
| `Wokwi_AdafruitIO/main.py` | sửa | code ESP32 trên Wokwi (thư mục `Code_Giang`, không thuộc kho app; đưa vào kho hay không thì Quý chọn). Hai dòng khóa Adafruit để trống. |

## Lưu ý: các chỗ sửa trong code của Quý ngoài tính năng này
1. `lib/providers/smart_home_provider.dart` còn có **sửa lỗi danh sách bị nháy mỗi 3 giây**: thêm tham số `silent`, lần tự cập nhật thì không hiện vòng xoay. Sửa này đã có sẵn trong file ở đây.
2. `android/settings.gradle.kts`: trên máy Giang, `com.android.application` đã nâng từ `9.1.0` lên `9.1.1` vì Flutter 3.50.3 đòi. File này **không** có trong thư mục; máy Quý build được với 9.1.0 thì giữ nguyên.
3. `server/smart_home_server.py`: đèn xanh dương (`blue`) trước để phòng là "Chưa phân loại", nay đổi thành **"Nhà bếp"** (2 chỗ: danh sách thiết bị mẫu và danh sách thêm vào MySQL). Server bật lại thì MySQL tự cập nhật phòng nhờ `ON DUPLICATE KEY UPDATE` có sẵn.
4. `lib/widgets/auto_mode_card.dart`: theme của app đặt `FilledButton` rộng hết cỡ, nên nút Gửi phải tự đặt `minimumSize`. Nếu thiếu, cả trang Thiết bị bị trống.

## Cách áp
1. Chép các thư mục `server`, `lib`, `test` đè vào gốc kho `smart_home_app`.
2. Tắt server, bật lại.
3. Dán `Wokwi_AdafruitIO/main.py` vào Wokwi (Stop, dán, điền lại 2 dòng khóa, Save, Run). Serial phải có dòng `Cai dat dang chay: ... co nut che do`.
4. Build lại app.

## Cách thử
- Server: `python -X utf8 -m unittest discover -s server -t .` (trên máy Giang: 26 test, tất cả OK).
- App: `flutter test` (trên máy Giang: 10 test, tất cả OK).
- Thử trọn vòng (Giang đã thử ngày 15/12 trên điện thoại Android): bấm Tay rồi Gửi, Serial Wokwi in `Che do: TAY`. Bấm Tự động, ngưỡng 25, Gửi: nhiệt độ 29,9 °C cao hơn ngưỡng nên Serial in `TUDONG: nong hon 25.0 C -> bat den nha bep` và đèn xanh dương bật.
