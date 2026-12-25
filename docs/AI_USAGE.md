# Nhật ký dùng AI

| Ngày | Ai | Phần | AI làm gì | Người làm gì |
|---|---|---|---|---|
| 10/12/2026 | Giang | Proposal, tài liệu giải thích dự án | Claude soạn slide, tài liệu, gợi ý đề tài và kiến trúc | Chọn đề tài, yêu cầu chỉnh sửa |
| 23/12/2026 | Giang | Gói bàn giao | Claude viết hướng dẫn và CLAUDE.md | Yêu cầu và kiểm tra |
| 23/12/2026 | Giang | Code bản đầu: `esp32/`, `pi/`, `ai/`, `tools/`, README | Claude viết toàn bộ code, test và chạy thử bằng dữ liệu giả lập | Yêu cầu viết code. Chưa đọc hiểu và chỉnh, cần người phụ trách từng phần làm |
| 23/12/2026 | Giang | Sửa theo linh kiện thật: relay, máy phun USB, quạt qua L298N, cảm biến nước WS-V1, nút nhấn | Claude sửa firmware, viết `hardware/WIRING.vi.md`, build và chạy test | Chọn và cung cấp danh sách linh kiện |
| 23/12/2026 | Giang | Dạy lại AI theo ba tình huống trong file ý tưởng (phun mà không ẩm, tụt nhanh, ẩm cao kéo dài) | Claude sửa mô phỏng, train lại, viết bài test tình huống | Viết file ý tưởng, yêu cầu đối chiếu và duyệt cách sửa |
| 23/12/2026 | Giang | Nạp firmware lên YoloUNO, thử DHT20 và LCD | Claude nạp code, đọc log, sửa lỗi mất dòng log | Cắm board, DHT20 và LCD |
| 23/12/2026 | Giang | Hiệu chỉnh cảm biến nước WS-V1 trên board thật | Claude đọc số đo, tính ngưỡng, nạp lại | Đấu dây, nhúng cảm biến ở ba mức |
| 23/12/2026 | Giang | Thử nút nhấn, chuyển sang nút BOOT | Claude dò chân bằng chương trình tạm, sửa code và tài liệu | Quyết định bỏ nút rời, nhấn thử nút BOOT |
| 23/12/2026 | Giang | Thử relay trên board thật | Claude thu log và đối chiếu | Đấu relay, nhúng cảm biến nước, nghe tiếng relay |
| 23/12/2026 | Giang | Thử Wi-Fi qua hotspot laptop (chưa thành công) | Claude mở Mosquitto cho hotspot, đo sóng, sửa cách tự kết nối lại | Bật hotspot, điền mật khẩu Wi-Fi, đồng ý đổi cài đặt laptop |
| 23/12/2026 | Giang | Kết nối ESP32 thật với MQTT và dashboard trên laptop | Claude nạp code, đổi luật tường lửa, thử lệnh hai chiều, lưu log | Phát Wi-Fi điện thoại, điền mật khẩu, đồng ý đổi tường lửa |
| 23/12/2026 | Giang | Hướng dẫn tải về và làm tiếp | Claude viết `docs/SETUP.vi.md`, thử tải về và chạy lại | Yêu cầu đưa lên GitHub |
| 23/12/2026 | Giang | Chuyển Mosquitto, database, web sang Raspberry Pi | Claude viết đoạn cài Wi-Fi trên thẻ nhớ, cài đặt Pi, chạy test, lưu log | Cắm thẻ, gõ mật khẩu Wi-Fi và mật khẩu Pi, bật Pi |
| 23/12/2026 | Giang | Nối quạt qua L298N, điều khiển từ web | Claude viết chương trình thử quạt, chỉnh mức thấp nhất, gửi lệnh qua Pi | Đấu dây, đo mức quạt quay được, sửa dây cảm biến nước, xác nhận quạt quay |
| 23/12/2026 | Giang | Kiểm tra độ ổn định cảm biến nước | Claude đo 1 phút và tính độ dao động | Dán cảm biến vào cốc, để yên |
| 23/12/2026 | Giang | Bản nháp report `docs/DESIGN.md` | Claude viết bản nháp từ log và code, kiểm tra tài liệu tham khảo | Yêu cầu viết. Chưa đọc và sửa, cần cả nhóm làm |
| 23/12/2026 | Giang | Chương trình thử máy phun `tools/mist_test` | Claude viết và nạp | Làm lại mạch phun sương, đấu relay. Chưa thử xong |
| 24/12/2026 | Giang | Thiết kế hộp mica cắt laser `hardware/enclosure/` | Claude viết chương trình vẽ, xuất DXF và kiểm tra khớp ghép trên máy | Đưa ra yêu cầu, đo linh kiện thật và lắp hộp (chưa làm) |
| 24/12/2026 | Giang | Kiểm tra lại toàn hệ thống sau khi gắn lại dây | Claude nạp bản chính, gửi lệnh qua web, đọc log | Gắn lại toàn bộ dây, quan sát quạt (không quay). Chưa sửa xong |
| 25/12/2026 | Giang | Mô phỏng rút cảm biến (`tools/sim_unplug.py`), AI nhận ảnh nấm trên Pi (`pi/vision.py`), slides | Claude viết code, test, chạy thử trên laptop và soạn slides. Model MobileNetV2 là model có sẵn | Chọn phần làm thêm, yêu cầu nội dung slide. Chưa chạy trên Pi thật |
| 25/12/2026 | Giang | README tiếng Anh và tiếng Việt, sắp xếp lại repo | Claude viết README và tài liệu từ log và code, cắt clip từ video demo, chạy lại test | Đưa ra bố cục README, chọn sơ đồ và đoạn video |
