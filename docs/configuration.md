# Configuration Reference

Runtime settings live in `pi/config.json`. Start from:

```bash
cp pi/config.example.json pi/config.json
```

Important fields:

- `server`: WebSocket server URL for the capture producer. Use `ws://localhost:8765` when server and capture run on the same Pi.
- `width`, `height`, `fps`: camera capture settings.
- `corners`: calibrated TV corner points in camera image coordinates.
- `persp_width`, `persp_height`: corrected internal sampling size.
- `send_frame`: set `false` for normal low-latency operation.
- `preview_fps`, `performance_fps`: frame-rate targets with camera preview on/off.
- `rotate`: corrected-screen rotation in degrees.
- `led_mode`: `camera`, `solid`, `rainbow`, `party`, or `off`.
- `party_effect`: microphone-reactive `audio_dj`, `audio`, `audio_ripple`, `audio_plasma`, `audio_bands`, or `audio_sparkle`; generated `house`, `color_beat`, `chase`, `strobe`, `plasma`, `nebula`, `lava`, `fireplace`, `embers`, `candle`, or `rainbow`.
- `party_bpm`, `party_speed`, `party_intensity`: generated-effect timing and strength.
- `party_color_1`, `party_color_2`: custom effect colors in `#rrggbb` format.
- `color_order`: channel order sent to the ESP32.
- `brightness`: final LED intensity multiplier from 0 to 1.5; values above 1 boost output and may increase power draw.
- `red_gain`, `green_gain`, `blue_gain`: color tuning.
- `black_level`: dark cutoff to keep LEDs off for near-black content.
- `led_order`: physical perimeter order.
- `led_offset`: rotates the final LED list to match the physical start point.
- `sample_depth`: how deep each edge sample reaches into the corrected image.
- `sample_inset`: moves edge samples inward.
- `top_sample_inset`, `right_sample_inset`, `bottom_sample_inset`, `left_sample_inset`: independent edge sampling positions.
- `blackbar_detect`: crops letterbox bars before sampling.
- `blackbar_threshold`: brightness threshold for active picture detection.
- `blackbar_margin`: padding around detected active picture.
- `smoothing_enabled`: enables anti-flicker LED color smoothing.
- `smoothing_attack`: smoothing factor for larger changes, from 0 to 1.
- `smoothing_decay`: smoothing factor for small noisy changes, from 0 to 1.
- `smoothing_threshold`: color delta threshold between decay and attack.

After changing config manually:

```bash
sudo systemctl restart ambilight-led.service
```
