# Smart Mushroom Grow House

[English](README.md) | **Tiếng Việt**

Nhà trồng nấm bào ngư cỡ nhỏ. Hệ thống tự giữ ẩm, **tự nhận ra khi phun sương mà không có tác dụng**, rồi dừng lại an toàn.

`ESP32-S3` `FreeRTOS` `TinyML` `MQTT` `Raspberry Pi 4` `Flask`

![Máy phun sương đang chạy trong nhà nấm thật](docs/images/mist-demo.webp)

*Hệ thống thật khi đang phun, 24/12/2026. Nhìn phía trên cốc nước: sương bay lên ở đó.*

## Hệ thống làm gì

- **Đo** nhiệt độ, độ ẩm và mực nước mỗi 2 giây.
- **Điều khiển** máy phun và quạt bằng state machine. Độ ẩm mục tiêu: 80–90 %.
- **Kiểm tra kết quả.** Một neural network nhỏ trên ESP32-S3 xem 60 giây vừa qua. Nếu đang phun mà độ ẩm không tăng, hệ thống dừng lại.
- **Vẫn chạy khi mất mạng.** ESP32-S3 tự quyết định mọi việc điều khiển. Raspberry Pi chỉ lưu, dự đoán và hiển thị.
- **Hiển thị** số đo, lịch sử và nút điều khiển trên trang web.

## Sơ đồ khối

![Sơ đồ khối của hệ thống](docs/images/block-diagram.vi.png)

## State machine

| State | Bắt đầu khi | Kết thúc khi |
|---|---|---|
| **IDLE** (xanh lá) | không có gì phải làm | cần chuyển sang state khác |
| **MISTING** (xanh dương) | độ ẩm dưới 80 %, hoặc AI báo `need_mist` | độ ẩm đạt 88 %, hoặc đủ 60 s; sau đó nghỉ 30 s |
| **VENTING** (vàng) | trên 92 % hoặc 30 °C, hoặc AI báo `need_vent` | dưới 88 % và 29 °C, hoặc đủ 120 s |
| **FAULT** (đỏ) | cảm biến hỏng, sắp hết nước, hoặc AI báo `tank_empty` hai lần liên tiếp | hết lỗi trong 10 s; lỗi do AI báo còn cần nhấn nút hoặc gửi lệnh reset |

State nào cũng có thể chuyển sang FAULT. FAULT tắt cả máy phun và quạt. Màu trong ngoặc là màu đèn NeoPixel.

## Kết quả trên board thật

![Độ ẩm sau khi bắt đầu phun: tăng khi máy phun hoạt động, đứng yên khi máy phun chưa được nối](docs/images/mist-vs-no-mist.png)

*Xanh: máy phun hoạt động. Đỏ: máy phun chưa được nối, hệ thống tự dừng sau 52 giây.*

| Đã đo | Kết quả |
|---|---|
| Độ ẩm trong một chu kỳ phun | từ 70,7 % lên 83,9 % |
| Thời gian nhận ra phun không có tác dụng | 52 s và 108 s, ở hai lần chạy |
| Thời gian kết nối lại sau khi Pi khởi động lại | 24 s |
| Chu kỳ cảm biến 2 s khi Wi-Fi đang kết nối lại | 1999–2001 ms |
| Thời gian AI trả lời một lần | khoảng 0,13 ms |

Số đầu tiên lấy từ video demo. Log của các số còn lại nằm trong [`evidence/`](evidence/).

## Firmware

Năm task FreeRTOS. Chỉ task Control được bật tắt máy phun và quạt.

| Task | Công việc | Priority | Chạy khi nào |
|---|---|---|---|
| Control | State machine, relay, quạt | 4 (cao nhất) | có event, hoặc mỗi 500 ms |
| Sensor | DHT20, mực nước, nút nhấn | 3 | mỗi 2 s; nút nhấn mỗi 20 ms |
| AI | Phân loại 60 s vừa qua | 2 | mỗi 10 s |
| MQTT | Wi-Fi, dữ liệu, lệnh | 2 | mỗi 50 ms |
| Display | LCD và NeoPixel | 1 (thấp nhất) | có thay đổi, hoặc mỗi 500 ms |

Lý do của từng lựa chọn: [docs/DESIGN.md](docs/DESIGN.md) (tiếng Anh).

## Phần cứng

| Linh kiện | Chân YoloUNO | Ghi chú |
|---|---|---|
| DHT20, LCD 16x2 | SDA GPIO11, SCL GPIO12 | chung một bus I2C |
| Cảm biến nước WS-V1 | GPIO1 (ADC1) | cấp nguồn **3,3 V** |
| Relay cho máy phun | GPIO6 | máy phun dùng củ sạc 5 V riêng |
| L298N cho quạt 5 V | GPIO7 | PWM, 500 Hz |
| Nút BOOT, NeoPixel | GPIO0, GPIO45 | có sẵn trên board |

Hướng dẫn đấu dây từng bước: [hardware/WIRING.vi.md](hardware/WIRING.vi.md).

## Chạy thử

**Không cần phần cứng.** Cần Python 3 và Mosquitto đang chạy. Một board mô phỏng sẽ gửi dữ liệu.

```bash
pip install -r pi/requirements.txt
python pi/gateway.py            # terminal 1, rồi mở http://localhost:5000
python tools/fake_esp32.py      # terminal 2
```

**Với board thật.** Chép `esp32/include/secrets.h.example` thành `secrets.h`. Điền Wi-Fi và địa chỉ của broker. Sau đó:

```bash
cd esp32
pio run -t upload
pio device monitor
```

Cài máy mới và các lỗi thường gặp: [docs/SETUP.vi.md](docs/SETUP.vi.md).

## Web dashboard

![Web dashboard với dữ liệu mô phỏng](docs/images/dashboard.png)

*Ảnh chụp với dữ liệu mô phỏng.*

## Test

```bash
python -m unittest discover -s pi/tests   # gateway: 10 test
python ai/test_model.py                   # state machine và AI
python tools/e2e_test.py                  # broker, gateway và board mô phỏng
python tools/sim_unplug.py                # khi cảm biến bị rút ra
```

## Các thư mục

```
esp32/      firmware (PlatformIO, C++)
pi/         gateway: MQTT, SQLite, dự đoán, dashboard, AI nhận ảnh
ai/         dữ liệu, train, chuyển sang C++
hardware/   đấu dây, linh kiện, hộp mica cắt laser
tools/      board mô phỏng, test toàn hệ thống, thử máy phun
evidence/   log từ board thật
docs/       thiết kế, cài đặt, nhật ký dùng AI
```

## Giới hạn

- AI mới học từ **dữ liệu mô phỏng**. Accuracy trên dữ liệu đó là 87,5 %. Chưa biết accuracy trong nhà nấm thật.
- Rút cảm biến độ ẩm và AI nhận ảnh mới thử trên laptop, chưa thử trên board thật.
- MQTT chưa có mật khẩu, nên chỉ dùng trong mạng riêng.

## Thông tin

Đồ án cuối kỳ môn ENG 318 Embedded Systems, Đại học Fulbright Việt Nam, Fall 2026.

Nhóm có dùng công cụ AI, ghi lại trong [docs/AI_USAGE.md](docs/AI_USAGE.md). Thư viện, code dùng lại và tài liệu tham khảo: [docs/DESIGN.md](docs/DESIGN.md#sources).
