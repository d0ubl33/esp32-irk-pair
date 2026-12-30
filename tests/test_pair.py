import unittest
from unittest.mock import Mock, patch
import tkinter as tk

import pair

SAMPLE = "aB" * 16


class ProtocolTest(unittest.TestCase):
    def setUp(self):
        self.s = pair.Session()

    def arm(self, status="IRK_PAIR_V1 READY IRK Pair A4C0"):
        self.s.consume(status, 1)
        self.assertTrue(self.s.start(2))
        self.assertFalse(self.s.start(2))
        self.s.consume("PAIRING " + self.s.name, 3)
        self.s.consume("CONNECTED", 4)

    def test_requires_matching_board_and_connection(self):
        self.assertFalse(self.s.start(0))
        self.s.consume("OWNER_KEY " + SAMPLE, 0)
        self.s.consume("IRK_PAIR_V1 READY IRK Pair A4C0", 1)
        self.s.start(2)
        self.s.consume("PAIRING IRK Pair 1111", 3)
        self.s.consume("CONNECTED", 4)
        self.s.consume("OWNER_KEY " + SAMPLE, 5)
        self.assertIsNone(self.s.key)

    def test_one_result_and_explicit_export(self):
        clipboard = Mock()
        self.s.export(clipboard)
        self.arm()
        self.s.consume("OWNER_KEY " + SAMPLE, 5)
        self.s.consume("OWNER_KEY " + "2" * 32, 6)
        self.assertEqual(self.s.key, SAMPLE.lower())
        self.assertFalse(self.s.start(7))
        self.assertEqual(clipboard.mock_calls, [])
        self.s.export(clipboard)
        clipboard.clipboard_clear.assert_called_once_with()
        clipboard.clipboard_append.assert_called_once_with(SAMPLE.lower())

    def test_original_usb_firmware(self):
        self.arm("XIAO_C6 READY XIAO Pair A4C0")
        self.s.consume("OWNER_KEY " + SAMPLE, 5)
        self.assertEqual(self.s.key, SAMPLE.lower())

    def test_late_result(self):
        self.arm()
        self.s.consume("OWNER_KEY " + SAMPLE, 125)
        self.assertIsNone(self.s.key)

    def test_invalid_key(self):
        for value in ("0" * 32, "F" * 32, "a" * 31, "z" * 32, SAMPLE + "x"):
            with self.subTest(value=value):
                self.s = pair.Session()
                self.arm()
                self.s.consume("OWNER_KEY " + value, 5)
                self.assertIsNone(self.s.key)

    def test_disconnect(self):
        self.arm()
        self.s.reset_link()
        self.s.consume("OWNER_KEY " + SAMPLE, 5)
        self.assertIsNone(self.s.key)


class WindowTest(unittest.TestCase):
    @patch("pair.list_ports.comports", return_value=[Mock(device="test-port")])
    @patch("pair.serial.Serial")
    def test_full_ui_with_fake_usb_and_clipboard(self, serial, ports):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("Tk display unavailable")
        root.withdraw()
        self.addCleanup(root.destroy)
        port = serial.return_value
        app = pair.App(root)
        root.after = Mock()
        root.clipboard_clear = Mock()
        root.clipboard_append = Mock()
        app.connect.invoke()
        port.read.return_value = b"IRK_PAIR_V1 READY IRK Pair 1234\r\n"
        app.tick()
        app.action.invoke()
        port.write.assert_called_with(b"PAIR\n")
        port.read.return_value = b"PAIRING IRK Pair 1234\nCONNECTED\nOWNER_"
        app.tick()
        port.read.return_value = b"KEY " + SAMPLE.encode() + b"\r\n"
        app.tick()
        port.close.assert_called_once()
        self.assertNotIn(SAMPLE.lower(), app.display["text"])
        self.assertFalse(root.clipboard_append.called)
        app.copy.invoke()
        root.clipboard_append.assert_called_once_with(SAMPLE.lower())
        app.show.invoke()
        self.assertEqual(app.display["text"], SAMPLE.lower())
        app.clear.invoke()
        self.assertIsNone(app.session.key)
        self.assertFalse(app.revealed)
        self.assertTrue(app.copy.instate(["disabled"]))
