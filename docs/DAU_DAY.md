# Hướng dẫn đấu dây

**Rút hết nguồn trước khi cắm hay đổi dây.** Làm từng bước, thử xong bước này mới sang bước sau.
Tên chân trên module có thể in hơi khác. Không chắc thì chụp ảnh hỏi trước khi cấp điện.

## Linh kiện và nhiệm vụ

| Linh kiện | Nhiệm vụ |
|---|---|
| YoloUNO (ESP32-S3) | Đọc cảm biến, điều khiển, chạy AI |
| Raspberry Pi 4 | Nhận dữ liệu qua Wi-Fi, lưu lại, chạy trang web. Không nối dây với YoloUNO |
| DHT20 | Đo nhiệt độ, độ ẩm |
| LCD 16x2 | Hiện số đo và trạng thái |
| Cảm biến nước WS-V1 | Đo mực nước trong bình |
| Relay 5V kích mức cao | Công tắc đóng cắt điện cho máy phun |
| Máy phun sương USB-C 5V | Tạo ẩm |
| L298N | Mạch công suất cho quạt, vì chân YoloUNO không đủ sức chạy quạt |
| Quạt 3010 5V | Thông gió |
| Nút BOOT có sẵn trên YoloUNO | Đổi AUTO/MANUAL. Khi đang lỗi thì là nút xóa lỗi |

Cần thêm: dây cắm, breadboard, 2 củ sạc 5V (loại 2A trở lên cho YoloUNO), **một sợi cáp USB-A sang USB-C cũ để cắt**, bình nước nhỏ, hộp nhựa làm nhà nấm.

## Bước 1. DHT20 và LCD
Cắm cả hai vào cổng I2C của YoloUNO, giống LAB trước. Nếu dùng dây rời:

| Từ | Đến YoloUNO |
|---|---|
| SDA của DHT20 và LCD | GPIO11 (SDA) |
| SCL của DHT20 và LCD | GPIO12 (SCL) |
| VCC của DHT20 | 3.3V |
| GND của DHT20 và LCD | GND |

Nguồn LCD: cắm đúng cổng đã dùng ở LAB. Đừng tự nối LCD vào 5V bằng dây rời, vì điện 5V có thể đi ngược vào chân SDA, SCL (chỉ chịu 3.3V).

**Đúng là:** LCD hiện nhiệt độ, độ ẩm. Dòng dưới hiện `F:tank` vì chưa có cảm biến nước.

## Bước 2. Cảm biến nước WS-V1

| Từ WS-V1 | Đến YoloUNO |
|---|---|
| `+` | **3.3V** (không dùng 5V) |
| `-` | GND |
| `S` | A0 |

Chỉ nhúng phần có các vạch kim loại. Phần có linh kiện và chân cắm phải khô. Nhấc ra khi không dùng để đỡ bị ăn mòn.

**Hiệu chỉnh:** xem số `raw` trên Serial lúc cảm biến khô và lúc nước đầy, rồi ghi vào `TANK_RAW_EMPTY`, `TANK_RAW_FULL` trong `esp32/include/config.h`.

## Bước 3. Nút nhấn
Dùng nút **BOOT** có sẵn trên YoloUNO, không phải đấu dây. Chân D2 để trống.

Đừng nhấn nhầm nút RESET, và đừng giữ BOOT lúc đang cắm điện, vì board sẽ vào chế độ nạp code và không chạy chương trình.

**Đúng là:** nhấn một lần thì Serial in `button pressed`.

## Bước 4. Relay (chưa nối máy phun)

| Từ relay | Đến YoloUNO |
|---|---|
| VCC (hoặc DC+) | 5V |
| GND (hoặc DC-) | GND |
| IN | D3 |

**Đúng là:** khi trạng thái là MISTING thì relay kêu "tách" và đèn trên relay sáng.

## Bước 5. Máy phun sương
**Thử trước, không qua relay:** đổ nước, cắm máy phun thẳng vào củ sạc.
- Tự phun ngay khi có điện: làm tiếp.
- Phải bấm nút mới phun: **dừng lại và báo**, vì relay chỉ đóng cắt điện chứ không bấm nút được.

Sau đó, với cáp USB **đã rút khỏi củ sạc**:
1. Rạch vỏ cáp, tìm dây dương 5V (thường màu đỏ). Dùng đồng hồ đo để chắc chắn, vì màu dây có thể khác.
2. Chỉ cắt dây dương. Các dây khác giữ nguyên.
3. Một đầu dây dương vào `COM` của relay, đầu còn lại vào `NO`. Không dùng `NC`.
4. Quấn băng keo điện các chỗ hở. Đầu USB-C cắm vào máy phun, đầu USB-A cắm vào **củ sạc riêng**.

Dùng củ sạc riêng để máy phun không làm sụt điện của YoloUNO. Để relay, củ sạc và các mạch xa nước.

## Bước 6. Quạt qua L298N

| Từ | Đến |
|---|---|
| Cọc nguồn `12V` của L298N | 5V của YoloUNO |
| Cọc `5V` của L298N | 5V của YoloUNO |
| Cọc `GND` của L298N | GND của YoloUNO |
| `IN1` | D4 |
| `IN2` | GND |
| Quạt, dây đỏ | `OUT1` |
| Quạt, dây đen | `OUT2` |

- **Tháo jumper `5V-EN`** (cạnh cọc nguồn) trước khi cấp điện, vì ở đây mình tự cấp 5V vào cọc `5V`.
- **Giữ jumper `ENA`.**
- Bước này cấp điện cho YoloUNO bằng củ sạc 5V/2A, không dùng cổng USB laptop.

L298N làm mất hơn 1V nên quạt 5V quay chậm hơn bình thường. Quạt của nhóm tự quay được từ mức 60% (đo 23/12/2026), nên `FAN_MIN_DUTY` trong `config.h` đặt là 65. Quạt khác thì phải đo lại.

## Bước 7. Lắp vào hộp
DHT20 và đầu phun sương để chung trong một hộp nhỏ, cách nhau một đoạn để sương không bắn thẳng vào cảm biến. Quạt gắn ở lỗ trên thành hộp. Hộp quá hở thì độ ẩm không tăng, và AI sẽ báo bình cạn.
