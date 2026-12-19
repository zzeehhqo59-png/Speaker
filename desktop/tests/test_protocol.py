import importlib.util
from pathlib import Path
import socket
import threading
import unittest

source = Path(__file__).resolve().parents[1] / "server.py"
spec = importlib.util.spec_from_file_location("speaker_server", source)
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class ProtocolTests(unittest.TestCase):
    def test_pin(self):
        self.assertTrue(server.validate_auth("PSPK/1 001234", "001234"))
        self.assertFalse(server.validate_auth("PSPK/1 001235", "001234"))
        self.assertFalse(server.validate_auth("PSPK/2 001234", "001234"))

    def test_tone(self):
        stop = threading.Event()
        generator = server.tone_frames(stop)
        self.assertEqual(len(next(generator)), server.PACKET_BYTES)
        stop.set()

    def test_good_pairing(self):
        a, b = socket.socketpair()
        thread = threading.Thread(target=server.handle_client,
                                  args=(a, ("127.0.0.1", 1), "123456", True), daemon=True)
        thread.start()
        with b:
            b.settimeout(3)
            b.sendall(b"PSPK/1 123456\n")
            self.assertEqual(server.recv_line(b), "OK 48000 2 16")
            self.assertTrue(b.recv(server.PACKET_BYTES))
        thread.join(timeout=2)

    def test_wrong_pin(self):
        a, b = socket.socketpair()
        thread = threading.Thread(target=server.handle_client,
                                  args=(a, ("127.0.0.1", 1), "123456", True), daemon=True)
        thread.start()
        with b:
            b.settimeout(3)
            b.sendall(b"PSPK/1 654321\n")
            self.assertEqual(server.recv_line(b), "ERR AUTH")
        thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
