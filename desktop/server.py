#!/usr/bin/env python3
"""Stream Windows default playback to an Android phone using TCP PCM audio."""
from __future__ import annotations

import argparse
import hmac
import math
import queue
import secrets
import socket
import struct
import sys
import threading
import time

RATE = 48000
FRAMES = 960
PACKET_BYTES = FRAMES * 4
PORT = 48750


def recv_line(conn: socket.socket) -> str:
    buf = bytearray()
    while len(buf) < 80:
        byte = conn.recv(1)
        if not byte:
            raise ConnectionError("Connection closed during pairing")
        if byte == b"\n":
            return buf.decode("ascii")
        buf.extend(byte)
    raise ValueError("Pairing header too long")


def validate_auth(line: str, pin: str) -> bool:
    return line.startswith("PSPK/1 ") and hmac.compare_digest(line[7:], pin)


def addresses():
    import psutil
    found = []
    for name, records in psutil.net_if_addrs().items():
        for entry in records:
            if entry.family == socket.AF_INET and not entry.address.startswith("127."):
                found.append((name, entry.address))
    return found


def tone_frames(stop: threading.Event):
    index = 0
    next_tick = time.perf_counter()
    while not stop.is_set():
        pcm = bytearray(PACKET_BYTES)
        for frame in range(FRAMES):
            sample = int(6000 * math.sin(2 * math.pi * 440 * index / RATE))
            struct.pack_into("<hh", pcm, frame * 4, sample, sample)
            index += 1
        yield bytes(pcm)
        next_tick += FRAMES / RATE
        stop.wait(max(0, next_tick - time.perf_counter()))
        if time.perf_counter() - next_tick > 0.5:
            next_tick = time.perf_counter()


def windows_audio_frames(stop: threading.Event):
    import numpy as np
    import soundcard as sc
    speaker = sc.default_speaker()
    if speaker is None:
        raise RuntimeError("No default Windows playback device")
    microphone = sc.get_microphone(id=speaker.id, include_loopback=True)
    if microphone is None:
        raise RuntimeError("WASAPI loopback not available")
    print("Capturing default playback: " + speaker.name, flush=True)
    with microphone.recorder(samplerate=RATE, channels=[0, 1], blocksize=FRAMES) as rec:
        while not stop.is_set():
            block = rec.record(numframes=FRAMES)
            if block.ndim == 1:
                block = np.column_stack((block, block))
            elif block.shape[1] == 1:
                block = np.repeat(block, 2, axis=1)
            elif block.shape[1] > 2:
                block = block[:, :2]
            yield (np.clip(block, -1, 1) * 32767).astype("<i2", copy=False).tobytes()


def handle_client(conn: socket.socket, address: tuple, pin: str, test_tone: bool) -> None:
    print("Incoming connection: " + str(address[0]), flush=True)
    stop = threading.Event()
    frames: queue.Queue[object] = queue.Queue(maxsize=5)
    with conn:
        conn.settimeout(6)
        try:
            if not validate_auth(recv_line(conn), pin):
                conn.sendall(b"ERR AUTH\n")
                print("Incorrect PIN", flush=True)
                time.sleep(0.3)
                return
            conn.sendall(b"OK 48000 2 16\n")
        except (OSError, UnicodeError, ValueError) as exc:
            print("Pairing error: " + str(exc), flush=True)
            return

        def producer():
            try:
                source = tone_frames(stop) if test_tone else windows_audio_frames(stop)
                for pcm in source:
                    if stop.is_set():
                        break
                    try:
                        frames.put_nowait(pcm)
                    except queue.Full:
                        try:
                            frames.get_nowait()
                        except queue.Empty:
                            pass
                        frames.put_nowait(pcm)
            except Exception as exc:
                try:
                    frames.put_nowait(exc)
                except queue.Full:
                    pass
            finally:
                try:
                    frames.put_nowait(None)
                except queue.Full:
                    pass

        worker = threading.Thread(target=producer, name="AudioCapture", daemon=True)
        worker.start()
        print("Connected. Streaming to phone (Ctrl+C to stop).", flush=True)
        try:
            while True:
                try:
                    item = frames.get(timeout=4)
                except queue.Empty:
                    raise TimeoutError("No audio data received")
                if item is None:
                    break
                if isinstance(item, Exception):
                    raise item
                conn.sendall(item)
        except (OSError, TimeoutError) as exc:
            print("Connection ended: " + str(exc), flush=True)
        except Exception as exc:
            print("Audio capture error: " + str(exc), flush=True)
        finally:
            stop.set()
            worker.join(timeout=1)
            print("Disconnected.", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Speaker Windows PC audio sender")
    parser.add_argument("--test-tone", action="store_true",
                        help="Send a 440 Hz test tone instead of Windows playback")
    parser.add_argument("--bind", default="0.0.0.0", help="Listen address")
    args = parser.parse_args()
    pin = f"{secrets.randbelow(1_000_000):06d}"
    print("\nSPEAKER | WINDOWS AUDIO SENDER")
    print("==============================")
    try:
        for name, ip in addresses():
            print("IP " + ip + "  [" + name + "]")
    except Exception as exc:
        print("Could not list IPs: " + str(exc))
    print("PORT " + str(PORT))
    print("PIN  " + pin)
    print("MODE " + ("TEST TONE" if args.test_tone else "PC PLAYBACK"))
    print("WARNING: Audio is not encrypted. Use trusted networks only.\n", flush=True)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind((args.bind, PORT))
            server.listen(1)
            server.settimeout(1)
            while True:
                try:
                    conn, addr = server.accept()
                except socket.timeout:
                    continue
                handle_client(conn, addr, pin, args.test_tone)
    except KeyboardInterrupt:
        print("Sender stopped.")
    except OSError as exc:
        print("Cannot start sender: " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
