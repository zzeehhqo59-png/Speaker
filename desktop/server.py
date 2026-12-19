#!/usr/bin/env python3
"""Speaker 0.3: Windows WASAPI sender, UDP discovery and paired devices."""
from __future__ import annotations
import argparse
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import queue
import secrets
import socket
import struct
import sys
import threading
import time
import uuid

RATE, FRAMES, PORT, DISCOVERY_PORT = 48000, 960, 48750, 48751
PACKET_BYTES = FRAMES * 4
CONFIG_DIR = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "Speaker"
CONFIG_FILE = CONFIG_DIR / "pairing.json"

def configuration():
    try:
        if CONFIG_FILE.exists():
            obj = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if len(obj.get("id", "")) == 32 and len(obj.get("key", "")) == 64:
                return obj
    except (OSError, ValueError, TypeError):
        pass
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    obj = {"id": uuid.uuid4().hex, "key": secrets.token_hex(32)}
    CONFIG_FILE.write_text(json.dumps(obj), encoding="utf-8")
    return obj

def auth_mac(key, nonce):
    return hmac.new(bytes.fromhex(key), bytes.fromhex(nonce), hashlib.sha256).hexdigest()

def recv_line(conn):
    buf = bytearray()
    while len(buf) < 180:
        c = conn.recv(1)
        if not c:
            raise ConnectionError("Disconnected")
        if c == b"\n":
            return buf.decode("ascii").strip()
        buf.extend(c)
    raise ValueError("Invalid authentication header")

def addresses():
    import psutil
    result = []
    for name, entries in psutil.net_if_addrs().items():
        for entry in entries:
            if entry.family == socket.AF_INET and not entry.address.startswith("127."):
                result.append((name, entry.address))
    return result

def discover(stop, ident):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("", DISCOVERY_PORT))
        sock.settimeout(1)
        while not stop.is_set():
            try:
                data, source = sock.recvfrom(160)
                if data == b"SPEAKER_DISCOVER_1":
                    sock.sendto(("SPEAKER_FOUND_1 " + ident).encode("ascii"), source)
            except socket.timeout:
                pass
            except OSError:
                if not stop.is_set():
                    pass
    finally:
        sock.close()

def tone_frames(stop):
    i, tick = 0, time.perf_counter()
    while not stop.is_set():
        data = bytearray(PACKET_BYTES)
        for frame in range(FRAMES):
            sample = int(5000 * math.sin(2 * math.pi * 440 * i / RATE))
            struct.pack_into("<hh", data, 4 * frame, sample, sample)
            i += 1
        yield bytes(data)
        tick += FRAMES / RATE
        stop.wait(max(0, tick - time.perf_counter()))

def windows_audio_frames(stop):
    import numpy as np
    import soundcard as sc
    speaker = sc.default_speaker()
    if speaker is None:
        raise RuntimeError("No Windows playback device found")
    mic = sc.get_microphone(id=speaker.id, include_loopback=True)
    if mic is None:
        raise RuntimeError("Windows WASAPI loopback not available")
    print("AUDIO_DEVICE " + speaker.name, flush=True)
    with mic.recorder(samplerate=RATE, channels=[0,1], blocksize=FRAMES) as recorder:
        while not stop.is_set():
            samples = recorder.record(numframes=FRAMES)
            if samples.ndim == 1:
                samples = np.column_stack((samples,samples))
            elif samples.shape[1] == 1:
                samples = np.repeat(samples, 2, axis=1)
            yield (np.clip(samples[:, :2], -1, 1) * 32767).astype("<i2", copy=False).tobytes()

def handle_client(conn, addr, pin, conf, test_tone=False):
    stop = threading.Event()
    pending = queue.Queue(maxsize=6)
    print("CLIENT " + addr[0], flush=True)
    with conn:
        conn.settimeout(8)
        try:
            line = recv_line(conn)
            if line == "PSPK/2 PAIR " + pin:
                conn.sendall(("OK TOKEN " + conf["key"] + "\n").encode("ascii"))
                print("PAIRED " + addr[0], flush=True)
            elif line.startswith("PSPK/2 AUTH "):
                parts = line.split()
                good = False
                if len(parts) == 4 and len(parts[2]) == 32 and len(parts[3]) == 64:
                    try:
                        good = hmac.compare_digest(auth_mac(conf["key"], parts[2]), parts[3])
                    except ValueError:
                        pass
                if not good:
                    conn.sendall(b"ERR AUTH\n")
                    print("AUTH_FAILED", flush=True)
                    time.sleep(0.5)
                    return
                conn.sendall(b"OK 48000 2 16\n")
            else:
                conn.sendall(b"ERR AUTH\n")
                print("AUTH_FAILED", flush=True)
                time.sleep(0.5)
                return
        except (OSError, UnicodeError, ValueError) as exc:
            print("AUTH_ERROR " + str(exc), flush=True)
            return

        def producer():
            try:
                frames = tone_frames(stop) if test_tone else windows_audio_frames(stop)
                for pcm in frames:
                    if stop.is_set():
                        break
                    try:
                        pending.put_nowait(pcm)
                    except queue.Full:
                        try: pending.get_nowait()
                        except queue.Empty: pass
                        try: pending.put_nowait(pcm)
                        except queue.Full: pass
            except Exception as exc:
                try: pending.put_nowait(exc)
                except queue.Full: pass
            finally:
                try: pending.put_nowait(None)
                except queue.Full: pass

        worker = threading.Thread(target=producer, daemon=True)
        worker.start()
        print("STREAMING " + addr[0], flush=True)
        try:
            while not stop.is_set():
                try: item = pending.get(timeout=5)
                except queue.Empty: raise TimeoutError("Audio capture stalled")
                if item is None: break
                if isinstance(item, Exception): raise item
                conn.sendall(item)
        except Exception as exc:
            print("STREAM_ERROR " + str(exc), flush=True)
        finally:
            stop.set()
            worker.join(timeout=1.0)
            print("DISCONNECTED", flush=True)

def main():
    parser = argparse.ArgumentParser(description="Speaker Windows sender")
    parser.add_argument("--test-tone", action="store_true")
    args = parser.parse_args()
    conf = configuration()
    pin = f"{secrets.randbelow(1_000_000):06d}"
    stop = threading.Event()
    print("SPEAKER_WINDOWS_V3", flush=True)
    print("DEVICE " + conf["id"], flush=True)
    for name, ip in addresses():
        print("IP " + ip + " [" + name + "]", flush=True)
    print("PIN " + pin, flush=True)
    print("PORT " + str(PORT), flush=True)
    print("READY", flush=True)
    worker = threading.Thread(target=discover, args=(stop,conf["id"]), daemon=True)
    worker.start()
    try:
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("0.0.0.0", PORT))
            sock.listen(3)
            sock.settimeout(1)
            while True:
                try: client, addr = sock.accept()
                except socket.timeout: continue
                handle_client(client, addr, pin, conf, args.test_tone)
    except KeyboardInterrupt:
        return 0
    except OSError as exc:
        print("FATAL " + str(exc), flush=True)
        return 1
    finally:
        stop.set()

if __name__ == "__main__":
    sys.exit(main())
