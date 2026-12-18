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
    parser.add_argument("--block-size", type=int, default=1024)
    parser.add_argument("--sensitivity", type=float, default=4.5)
    return parser.parse_args()


async def run(args):
    blocks = asyncio.Queue(maxsize=4)
    loop = asyncio.get_running_loop()
    history = deque(maxlen=45)
    last_beat = 0.0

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
    print(f"Connecting to {args.server}")
    async with websockets.connect(args.server) as websocket:
        await websocket.send(json.dumps({"role": "viewer"}))
        await websocket.send(json.dumps({
            "type": "calibration",
            "values": {"led_mode": "party", "party_effect": "audio"},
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
                spectrum = np.abs(np.fft.rfft(samples * np.hanning(len(samples))))
                frequencies = np.fft.rfftfreq(len(samples), 1.0 / args.rate)
                bass_bins = spectrum[(frequencies >= 40) & (frequencies <= 180)]
                bass_raw = float(np.mean(bass_bins)) if bass_bins.size else 0.0
                level = min(1.0, rms * args.sensitivity)
                bass = min(1.0, bass_raw * args.sensitivity * 0.12)
                energy = bass * 0.75 + level * 0.25
                history.append(energy)
                average = sum(history) / len(history)
                now = time.monotonic()
                beat = energy > max(0.10, average * 1.38) and now - last_beat > 0.24
                if beat:
                    last_beat = now
                await websocket.send(json.dumps({
                    "type": "calibration",
                    "values": {
                        "led_mode": "party",
                        "party_effect": "audio",
                        "audio_level": round(level, 4),
                        "audio_bass": round(bass, 4),
                        "audio_beat": 1.0 if beat else 0.0,
                    },
                }))


def main():
    args = parse_args()
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        print("\nStopped microphone mode.")


if __name__ == "__main__":
    main()
