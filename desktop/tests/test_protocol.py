import importlib.util
from pathlib import Path
import socket
import threading
import unittest

p = Path(__file__).resolve().parents[1] / "server.py"
spec = importlib.util.spec_from_file_location("speaker_server", p)
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)

CONF = {"id": "1" * 32, "key": "a1" * 32}

class ProtocolTests(unittest.TestCase):
    def test_mac(self):
        nonce = "f1" * 16
        self.assertEqual(len(server.auth_mac(CONF["key"], nonce)), 64)
        self.assertNotEqual(server.auth_mac(CONF["key"], nonce), server.auth_mac(CONF["key"], "f2"*16))

    def test_tone(self):
        e = threading.Event()
        self.assertEqual(len(next(server.tone_frames(e))), server.PACKET_BYTES)
        e.set()

    def communicate(self, command, expected):
        a,b = socket.socketpair()
        t = threading.Thread(target=server.handle_client, args=(a,("127.0.0.1",4),"123456",CONF,True), daemon=True)
        t.start()
        with b:
            b.settimeout(3)
            b.sendall(command + b"\n")
            self.assertEqual(server.recv_line(b), expected)
        t.join(timeout=2)

    def test_first_pairing(self):
        self.communicate(b"PSPK/2 PAIR 123456", "OK TOKEN " + CONF["key"])

    def test_authentication(self):
        nonce = "a9" * 16
        mac = server.auth_mac(CONF["key"], nonce)
        self.communicate(("PSPK/2 AUTH " + nonce + " " + mac).encode(), "OK 48000 2 16")

    def test_reject_bad_key(self):
        nonce = "a9" * 16
        self.communicate(("PSPK/2 AUTH " + nonce + " " + "0"*64).encode(), "ERR AUTH")

    def test_reject_bad_pin(self):
        self.communicate(b"PSPK/2 PAIR 000000", "ERR AUTH")

if __name__ == "__main__":
    unittest.main()
