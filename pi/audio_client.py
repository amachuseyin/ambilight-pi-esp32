#!/usr/bin/env python3
"""Use this computer's microphone to drive the Pi's audio-reactive LED mode."""

import argparse
import asyncio
from collections import deque
import json
import time

import numpy as np
import sounddevice as sd
import websockets


def parse_args():
    parser = argparse.ArgumentParser(description="Laptop microphone -> Ambilight audio levels")
    parser.add_argument("--server", default="ws://ambilight.local:8765")
    parser.add_argument("--device", default=None, help="sounddevice input device name or number")
    parser.add_argument("--rate", type=int, default=44100)
    parser.add_argument("--block-size", type=int, default=512)
    parser.add_argument("--sensitivity", type=float, default=4.5)
    parser.add_argument("--send-fps", type=float, default=40.0)
    parser.add_argument("--reconnect-delay", type=float, default=2.0)
    return parser.parse_args()


async def run_session(args):
    blocks = asyncio.Queue(maxsize=8)
    loop = asyncio.get_running_loop()
    history = deque(maxlen=80)
    beat_times = deque(maxlen=16)
    last_beat = 0.0
    estimated_bpm = 0.0
    previous_peak = 0.0
    previous_spectrum = None
    last_send = 0.0
    pending_beat = False

    def audio_callback(indata, frames, callback_time, status):
        del frames, callback_time
        if status:
            print(status)
        samples = np.asarray(indata[:, 0], dtype=np.float32).copy()

        def enqueue():
            if blocks.full():
                try:
                    blocks.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            blocks.put_nowait(samples)

        loop.call_soon_threadsafe(enqueue)

    device = int(args.device) if str(args.device).isdigit() else args.device
    async with websockets.connect(
        args.server,
        ping_interval=10,
        ping_timeout=10,
        close_timeout=2,
        max_queue=4,
    ) as websocket:
        await websocket.send(json.dumps({"role": "controller"}))
        await websocket.send(json.dumps({
            "type": "calibration",
            "values": {"led_mode": "party", "party_effect": "audio_dj"},
        }))
        print("Microphone mode active. Press Ctrl+C to stop.")
        with sd.InputStream(
            device=device,
            channels=1,
            samplerate=args.rate,
            blocksize=args.block_size,
            callback=audio_callback,
        ):
            while True:
                samples = await blocks.get()
                rms = float(np.sqrt(np.mean(np.square(samples))))
                window = np.hanning(len(samples))
                spectrum = np.abs(np.fft.rfft(samples * window)) * (2.0 / max(1.0, window.sum()))
                frequencies = np.fft.rfftfreq(len(samples), 1.0 / args.rate)
                bass_bins = spectrum[(frequencies >= 40) & (frequencies <= 180)]
                mid_bins = spectrum[(frequencies > 180) & (frequencies <= 2000)]
                high_bins = spectrum[(frequencies > 2000) & (frequencies <= 8000)]
                bass_raw = float(np.sqrt(np.mean(np.square(bass_bins)))) if bass_bins.size else 0.0
                mid_raw = float(np.sqrt(np.mean(np.square(mid_bins)))) if mid_bins.size else 0.0
                high_raw = float(np.sqrt(np.mean(np.square(high_bins)))) if high_bins.size else 0.0
                level = min(1.0, rms * args.sensitivity)
                bass = min(1.0, bass_raw * args.sensitivity * 2.8)
                mid = min(1.0, mid_raw * args.sensitivity * 3.5)
                high = min(1.0, high_raw * args.sensitivity * 5.0)
                peak = min(1.0, float(np.max(np.abs(samples))) * args.sensitivity)
                flux = 0.0
                if previous_spectrum is not None:
                    flux = float(np.mean(np.maximum(0.0, spectrum - previous_spectrum)))
                previous_spectrum = spectrum
                onset = min(1.0, flux * args.sensitivity * 35.0)
                energy = max(level * 0.65 + bass * 0.35, onset, peak * 0.75)
                history.append(energy)
                average = sum(history) / len(history)
                now = time.monotonic()
                sharp_hit = peak > max(0.18, previous_peak * 1.22) or onset > max(0.10, average * 1.35)
                beat = sharp_hit and energy > max(0.08, average * 1.18) and now - last_beat > 0.09
                previous_peak = peak * 0.55 + previous_peak * 0.45
                if beat:
                    interval = now - last_beat if last_beat else 0.0
                    last_beat = now
                    if 0.25 <= interval <= 1.5:
                        beat_times.append(interval)
                        recent = list(beat_times)[-8:]
                        bpm = 60.0 / float(np.median(recent))
                        while bpm < 70:
                            bpm *= 2
                        while bpm > 180:
                            bpm /= 2
                        estimated_bpm = bpm if estimated_bpm == 0 else estimated_bpm * 0.72 + bpm * 0.28
                pending_beat = pending_beat or beat
                if now - last_send < 1.0 / max(1.0, args.send_fps):
                    continue
                last_send = now
                await websocket.send(json.dumps({
                    "type": "calibration",
                    "values": {
                        "audio_level": round(level, 4),
                        "audio_bass": round(bass, 4),
                        "audio_mid": round(mid, 4),
                        "audio_high": round(high, 4),
                        "audio_onset": round(onset, 4),
                        "audio_beat": 1.0 if pending_beat else 0.0,
                        "audio_bpm": round(estimated_bpm, 1),
                    },
                }))
                pending_beat = False


async def run(args):
    print(f"Connecting to {args.server}")
    while True:
        try:
            await run_session(args)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"Connection lost: {exc}. Reconnecting in {args.reconnect_delay:.1f}s…")
            await asyncio.sleep(max(0.2, args.reconnect_delay))


def main():
    args = parse_args()
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        print("\nStopped microphone mode.")


if __name__ == "__main__":
    main()
