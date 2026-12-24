# Tải về và làm tiếp

Cập nhật 24/12/2026. Xong phần nào thì sửa bảng dưới đây rồi commit.

## Đang ở đâu

| Phần | Tình trạng |
|---|---|
| DHT20, LCD, đèn báo, cảm biến nước, nút BOOT | Đã chạy trên board thật |
| Relay | Đã đóng ngắt đúng khi chưa có máy phun |
| AI trên ESP32 | Đã chạy trên board thật, nhưng mới train bằng dữ liệu **giả lập** |
| Wi-Fi, MQTT hai chiều | Đã chạy giữa YoloUNO thật và **Raspberry Pi thật** |
| Raspberry Pi: Mosquitto, database, trang web | Đã chạy, tự bật khi Pi có điện, board tự nối lại sau khi Pi khởi động lại |
| Quạt qua L298N | Ngày 23/12 đã quay bằng lệnh từ web, mức thấp nhất 60%. **Ngày 24/12, sau khi gắn lại dây, board nhận lệnh nhưng quạt không quay**: đang tìm lỗi |
| Máy phun | Relay nhận lệnh, nhưng phun 60 giây độ ẩm không tăng và AI báo `ai_tank`. **Chưa xác nhận có ra sương** |
| Hộp mica | Có bản vẽ trong `box/` (dán, đáy 5 mm, còn lại 3 mm). Chưa đo đối chiếu linh kiện thật, chưa cắt |
| Report | Có bản nháp [REPORT.md](REPORT.md). Chỗ `[...]` cần nhóm điền, mỗi người viết lại phần mình |
| Dữ liệu thật, train lại AI, tổng duyệt, video | Chưa làm |

Log từ board thật nằm trong `evidence/`.

## Việc tiếp theo

1. Mỗi lần đổi Wi-Fi, IP của Pi có thể đổi: xem IP mới, sửa `MQTT_HOST` rồi nạp lại board.
2. Tìm lỗi quạt: nối thẳng quạt vào 5V và GND. Quay thì lỗi ở L298N (jumper `ENA`, `IN1` → D4, `IN2` → GND, nguồn), không quay thì lỗi ở quạt.
   Thử máy phun qua relay. Đấu dây: [DAU_DAY.md](DAU_DAY.md) bước 5.
   Nạp chương trình thử: `cd tools/mist_test`, `pio run -t upload`, rồi nhấn BOOT trên YoloUNO. Máy phải phun 10 giây, nghỉ 10 giây, 3 lần.
   Thử xong **nạp lại bản chính** trong `esp32/`, vì chương trình thử không kiểm tra bình cạn và không có Wi-Fi.
   Không cắt cặp dây đỏ đen từ bo xanh ra đầu phun.
3. Dán chặt cảm biến nước vào thành bình. Để yên thì ổn định (raw 2042–2118 trong 1 phút, giảm dần chậm); cầm tay thì số nhảy mạnh.
4. Lắp vào hộp, thu dữ liệu thật, train lại AI: README mục 4.
5. Tổng duyệt demo đúng mạng và nguồn sẽ dùng trên lớp.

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

File này không lên GitHub, nên **mỗi máy phải tự điền lại**. Nạp board: README mục 1.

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
