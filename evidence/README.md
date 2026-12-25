# Evidence

Serial and MQTT logs from the real boards. Files in `simulated/` come from a simulation on a laptop.

| Log | What it shows |
|---|---|
| [ai_tank_empty_no_mist](2026-12-23_ai_tank_empty_no_mist.txt) | Mist maker not connected: the AI stops the system after 52 s, while the water sensor reads 100 % |
| [reassembled_check](2026-12-24_reassembled_check.txt) | Check after re-wiring. The same fault, found after 108 s |
| [pi_reboot_reconnect](2026-12-23_pi_reboot_reconnect.txt) | The Pi restarts; the board reconnects after 24 s and the sensor period stays at 1999–2001 ms |
| [pi_mqtt_two_way](2026-12-23_pi_mqtt_two_way.txt), [pi_board_log](2026-12-23_pi_board_log.txt) | Data to the Pi, commands to the board |
| [mqtt_two_way](2026-12-23_mqtt_two_way.txt), [wifi_mqtt](2026-12-23_wifi_mqtt.txt) | The same with the broker on a laptop |
| [relay](2026-12-23_relay.txt) | The relay opens at the 60 s limit |
| [fan_from_web](2026-12-23_fan_from_web.txt) | Fan speed set from the web page |
| [tank_calibration](2026-12-23_tank_calibration.txt), [tank_stability](2026-12-23_tank_stability.txt) | Water sensor: calibration, and one minute at rest |
| [board_dht20](2026-12-23_board_dht20.txt), [button](2026-12-23_button.txt), [board_boot_ai](2026-12-23_board_boot_ai.txt) | First tests of the sensor, the button and the AI |
| [wifi_laptop_hotspot_drops](2026-12-23_wifi_laptop_hotspot_drops.txt) | A failed test: a laptop hotspot keeps dropping the board |
| [simulated/dht20_unplugged](simulated/dht20_unplugged.txt) | **Simulated:** the sensor is unplugged; misting stops within 6 s |
| [simulated/replay_vs_board](simulated/replay_vs_board.txt) | **Simulated:** real logs replayed; 21 of 21 results match the board |
