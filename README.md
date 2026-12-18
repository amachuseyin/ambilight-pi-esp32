# Pi + ESP32 Ambilight

Camera-based Ambilight for a TV. A Raspberry Pi captures the screen, computes
edge colors, and streams LED frames over WebSocket. An ESP32 receives those
frames and drives an SK6812 RGBW or compatible NeoPixel strip.

## What Is Included

- `pi/capture.py` - camera capture, perspective correction, color sampling, black-bar handling.
- `pi/server.py` - WebSocket relay and local calibration dashboard server.
- `pi/calibrate.html` - browser calibration and tuning UI.
- `pi/audio_client.py` - optional laptop microphone beat analyzer.
- `pi/config.example.json` - example runtime configuration.
- `pi/run_ambilight.sh` - starts the Pi relay and capture process.
- `pi/install_service.sh` - installs a systemd boot service on the Pi.
- `pi/setup_local_hostname.sh` - enables the `ambilight.local` network name.
- `esp32/ambilight_esp32/ambilight_esp32.ino` - ESP32 LED receiver firmware.
- `docs/esp32-ota.md` - OTA firmware update notes.

## Hardware

- Raspberry Pi with camera support.
- Raspberry Pi Camera Module or compatible camera supported by Picamera2.
- ESP32 board.
- Addressable LED strip, tested with 236 SK6812 RGBW LEDs.
- 5 V power supply sized for your LED count.
- Common ground between ESP32, LED strip power, and Pi-side electronics where relevant.
- Optional level shifter for the LED data line.

Typical LED wiring:

```text
ESP32 GPIO 5  -> LED DIN
5 V supply    -> LED 5V
Power ground  -> LED GND
ESP32 GND     -> LED GND
```

Change `LED_PIN` and `NUM_LEDS` in the ESP32 sketch if your wiring or strip size differs.

## Raspberry Pi Setup

Clone or copy this repo to the Pi:

```bash
cd /home/pi
git clone <your-repo-url> ambilight-pi-esp32
cd ambilight-pi-esp32/pi
```

Install system packages:

```bash
sudo apt update
sudo apt install -y python3-venv python3-picamera2 python3-opencv
```

Create a Python virtual environment:

```bash
python3 -m venv --system-site-packages venv
source venv/bin/activate
pip install -r requirements.txt
```

Create the runtime config:

```bash
cp config.example.json config.json
```

Start manually:

```bash
./run_ambilight.sh
```

Open the dashboard from another device on the same network:

```text
http://<pi-ip>:8080/calibrate.html
```

The dashboard is responsive and can be used from a phone. It has separate
Calibration, Modes, and Color & system tabs.

## Friendly Local Address

Use mDNS to access the Pi by name instead of remembering its DHCP address:

```bash
cd /home/pi/ambilight-pi-esp32/pi
chmod +x setup_local_hostname.sh
./setup_local_hostname.sh
```

Then open:

```text
http://ambilight.local:8080/calibrate.html
```

`.local` is the standard zero-configuration suffix for devices on a home
network. A private `ambilight.com` would require custom DNS on the router and
would conflict with normal public-domain behavior, so this project uses
`ambilight.local` instead. The IP address remains available as a fallback.

## Install Boot Startup

After manual startup works, install the systemd service:

```bash
cd /home/pi/ambilight-pi-esp32/pi
./install_service.sh
```

Useful commands:

```bash
sudo systemctl status ambilight-led.service
journalctl -u ambilight-led.service -f
sudo systemctl restart ambilight-led.service
sudo systemctl stop ambilight-led.service
```

## ESP32 Firmware

Open `esp32/ambilight_esp32/ambilight_esp32.ino` in Arduino IDE.

Install these Arduino libraries:

- Adafruit NeoPixel
- WebSockets by Markus Sattler
- ArduinoJson

Set these values in the sketch:

```cpp
const char* WIFI_SSID     = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* SERVER_HOST   = "192.168.1.50";

#define LED_PIN   5
#define NUM_LEDS  236
```

`SERVER_HOST` must be the Raspberry Pi IP address or a hostname the ESP32 can resolve.
For reliability, reserve the Pi IP address in your router DHCP settings.

Upload once over USB. After that, Arduino OTA is enabled with hostname:

```text
ambilight-esp32.local
```

The firmware clears the LEDs if frames stop and forces a WebSocket reconnect if
the Pi restarts or the network drops.

## Calibration

1. Start the Pi runtime.
2. Open `http://<pi-ip>:8080/calibrate.html`.
3. Click **Start camera calibration** to enable the preview and select Camera mode.
4. Adjust rotation and the four edge sampling lines.
5. Tune LED order and offset until the physical strip lines up.
6. Tune channel order and RGB gains until colors look correct.
7. Save to `config.json` from the dashboard.
8. Stop the camera preview for maximum normal-watching frame rate.
9. Restart the service to verify the saved config loads cleanly.

The current example uses:

```json
"led_order": "left-top-right-bottom",
"color_order": "rgb",
"red_gain": 1.0,
"green_gain": 0.92,
"blue_gain": 0.85
```

## Black Bars

For letterboxed movies or shows, enable:

```json
"blackbar_detect": true
```

The detector crops top/bottom black bars before sampling and smooths crop changes
to avoid flicker. If it reacts too much in dark scenes, disable it or raise/lower
`blackbar_threshold` in small steps.

The dashboard exposes black-bar controls:

- `Black bars`: enable/disable automatic top/bottom crop.
- `Bar threshold`: how bright a row must be to count as active picture.
- `Bar margin`: padding around the detected active picture.

## Anti-Flicker Smoothing

The capture process can smooth LED colors without changing the source image.
The default values are intentionally modest:

```json
"smoothing_enabled": true,
"smoothing_attack": 0.75,
"smoothing_decay": 0.28,
"smoothing_threshold": 18.0
```

Meaning:

- `smoothing_attack`: response for larger color changes.
- `smoothing_decay`: response for small noisy changes.
- `smoothing_threshold`: boundary between small and large changes.

Raise `smoothing_decay` for less smoothing and faster response. Lower it for
steadier LEDs. Turn smoothing off from the dashboard if absolute lowest latency
matters more than flicker control.

## Brightness

The dashboard has a `Brightness` slider under live color controls. It scales the
final LED output from `0.0` to `1.0` without changing color calibration:

```json
"brightness": 1.25
```

Use this for night viewing or to reduce power draw. It can be changed live and
saved to `config.json`.

## LED Modes

The Modes tab provides:

- Camera Ambilight.
- Solid custom color.
- Rainbow flow.
- BPM-driven House Pulse, Color Beat, Beat Chase, Beat Strobe, and Plasma.
- Live microphone modes: DJ Mix, Pulse, Ripple, Plasma, Frequency Bands, and Sparkle.
- Generative Nebula, Lava Flow, Fireplace, Ember Drift, and Candle Glow modes.
- LEDs off.

The BPM modes do not require a microphone. Set their BPM to match a track. The
microphone modes react to volume, bass/mid/high energy, transient onsets,
detected beats, and automatically estimated BPM. The dashboard shows a live
wave/level graph and frequency meters.

Audio DJ Mix is the recommended microphone mode. It maintains a moving ambient
base between beats, adds kick/onset accents, and changes its palette and visual
pattern every eight detected beats.

### Laptop microphone

The browser microphone button works only when the browser considers the page a
secure context (HTTPS or localhost). Browsers commonly block microphone access
on a plain `http://ambilight.local` page. The reliable laptop option is the
included audio client:

```bash
cd pi
python3 -m venv audio-venv
source audio-venv/bin/activate
pip install -r requirements-audio.txt
python audio_client.py --server ws://ambilight.local:8765
```

macOS will ask for microphone permission for Terminal or your terminal app.
Press Ctrl+C to stop. No audio recording leaves the laptop: the client sends
only normalized level, frequency-band, onset, beat, and BPM values. If mDNS is unavailable, replace
`ambilight.local` with the Pi IP address.

The audio client uses a controller-only WebSocket connection, automatically
reconnects after Wi-Fi interruptions, and does not receive the LED frame stream.

## Latency Tuning

The example config is set up for low latency:

```json
"width": 320,
"height": 240,
"fps": 80.0,
"persp_width": 160,
"persp_height": 90,
"send_frame": false,
"binary_output": true
```

The Pi capture code also requests low camera buffering from Picamera2:

```text
buffer_count=2
queue=False
```

Recommended latency settings:

- Keep `send_frame` false during normal watching.
- Keep browser dashboard tabs closed unless calibrating.
- Use `binary_output: true` after the ESP32 firmware is uploaded.
- Use 320x240 capture for lowest latency, or 640x480 if you need higher sampling precision.
- Reserve the Pi IP address in the router so the ESP reconnects quickly.

If the ESP32 firmware does not include binary frame support yet, set
`binary_output` back to `false`.

## Dashboard Health

The dashboard status panel shows:

- ESP/viewer connection count and IP/port.
- Capture producer connection count.
- Current routed FPS.
- Last frame age.
- Pi CPU temperature, load average, and memory usage.

The raw endpoint is also available:

```bash
curl http://127.0.0.1:8080/api/status
```

## Troubleshooting

Check the Pi runtime:

```bash
curl http://127.0.0.1:8080/api/status
```

Healthy output should show:

```json
{
  "viewers": 1,
  "producers": 1,
  "last_frame_age_sec": 0.05
}
```

Meaning:

- `producers: 1` - the Pi camera capture is connected.
- `viewers: 1` - the ESP32 is connected.
- `last_frame_age_sec` near zero - frames are actively streaming.

If `viewers` is `0`, the ESP32 is not connected. Check ESP32 power, Wi-Fi,
`SERVER_HOST`, and whether the Pi IP changed.

If colors are swapped, try a different `color_order` in the dashboard. Common
values to test are `rgb`, `bgr`, and `grb`.

If top/bottom LEDs are dark during letterboxed content, enable black-bar detection.

If LEDs flicker in dark scenes, reduce black-bar detection sensitivity or disable it.

## Privacy

Do not commit real Wi-Fi credentials or local-only runtime files. This repo ignores:

- `pi/config.json`
- Python virtual environments
- logs
- local secret files

Keep `pi/config.example.json` generic enough to share.
