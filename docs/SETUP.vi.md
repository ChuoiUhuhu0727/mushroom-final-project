# Cài đặt và làm tiếp

[English](SETUP.md)

Cập nhật 25/12/2026. Bản tiếng Anh có thêm phần cài Raspberry Pi và train AI.

## Đang ở đâu

| Phần | Tình trạng |
|---|---|
| DHT20, LCD, đèn báo, cảm biến nước, nút BOOT | Đã chạy trên board thật |
| Máy phun qua relay | Đã phun thật: độ ẩm từ 70,7 % lên 83,9 % (video demo, 24/12) |
| Quạt qua L298N | Đã chạy bằng lệnh từ web, mức thấp nhất 60 % |
| Wi-Fi, MQTT hai chiều, Raspberry Pi | Đã chạy, board tự nối lại sau khi Pi khởi động lại |
| AI trên ESP32 | Đã chạy trên board thật, nhưng mới train bằng dữ liệu **mô phỏng** |
| AI nhận ảnh nấm | Đã thử trên laptop, chưa cài lên Pi |
| Rút cảm biến khi đang chạy | Mới thử bằng mô phỏng |

## Việc tiếp theo

1. Mỗi lần đổi Wi-Fi, IP của Pi có thể đổi: xem IP mới, sửa `MQTT_HOST` rồi nạp lại board.
2. Ghi dữ liệu thật lúc bình thường, hết nước và mở cửa, rồi train lại AI ([SETUP.md](SETUP.md), mục 4).
3. Rút DHT20 trên board thật để kiểm chứng kết quả mô phỏng.
4. Thêm mật khẩu cho MQTT.

## Chuẩn bị máy mới (Windows)

Cài Git, Python 3.12, Node.js, Mosquitto, và PlatformIO (tiện ích trong VS Code). Rồi:

```
git clone https://github.com/ChuoiUhuhu0727/mushroom-final-project.git
cd mushroom-final-project
python -m venv .venv
.venv\Scripts\pip install -r pi/requirements.txt numpy ziglang
.venv\Scripts\python ai/simulate.py
copy esp32\include\secrets.h.example esp32\include\secrets.h
```

Mở `esp32/include/secrets.h`, điền ba thứ:
- tên và mật khẩu Wi-Fi 2.4 GHz
- `MQTT_HOST`: IP của máy chạy Mosquitto (laptop thì xem bằng lệnh `ipconfig`)

File này không lên GitHub, nên **mỗi máy phải tự điền lại**. Nạp board: [SETUP.md](SETUP.md), mục 1.

## Khi laptop chạy Mosquitto thay Pi

Mosquitto mặc định chỉ nhận kết nối từ chính laptop. Cần:
1. Thêm hai dòng `listener 1883` và `allow_anonymous true` vào `C:\Program Files\mosquitto\mosquitto.conf`,
   rồi khởi động lại dịch vụ Mosquitto.
2. Mở cổng 1883 trên tường lửa Windows, chỉ cho dải mạng đang dùng.

Không có mật khẩu MQTT, nên chỉ dùng trong Wi-Fi riêng của nhóm.

## Lỗi đã gặp

| Hiện tượng | Nguyên nhân, cách xử lý |
|---|---|
| Board vào Wi-Fi rồi bị đẩy ra, log ghi `AUTH_EXPIRE` liên tục | Hotspot của laptop đã thử không giữ được board. Hotspot **điện thoại** 2.4 GHz thì chạy tốt. Thấy một lần lúc khởi động là bình thường |
| Log ghi `broker ... not reachable` | IP máy chạy Mosquitto đã đổi, hoặc tường lửa chặn. Sửa `MQTT_HOST`, nạp lại |
| `FAULT: water tank is empty` | Cảm biến nước khô hoặc chưa cắm. Đúng thiết kế |
| FAULT `ai_tank` khi đang phun | Phun mà độ ẩm không tăng: máy chưa phun thật, hết nước, hoặc hộp hở |
| Board không chạy sau khi cắm điện | Đang giữ nút BOOT lúc cắm. Thả ra rồi nhấn RESET |
