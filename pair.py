"""Local, single-device BLE enrollment over an explicitly selected serial port."""
import re
import time
import tkinter as tk
from tkinter import ttk
from tkinter import font

import serial
from serial.tools import list_ports


class Session:
    """Accept a single key after a matching, locally initiated pairing request."""

    def __init__(self):
        self.key = None
        self.reset_link()

    def reset_link(self):
        self.ready = False
        self.phase = "idle"
        self.name = ""
        self.deadline = 0

    def start(self, now):
        if not self.ready or self.key or self.phase != "idle":
            return False
        self.ready = False
        self.phase = "starting"
        self.deadline = now + 5
        return True

    def consume(self, line, now):
        # Also recognize the initial USB prototype for existing boards.
        match = re.fullmatch(r"(?:IRK_PAIR_V1|XIAO_C6) READY ((?:IRK|XIAO) Pair [0-9A-F]{4})", line)
        if match and self.phase == "idle":
            self.name = match[1]
            self.ready = True
            return "Ready to pair"
        if self.phase == "idle" or now >= self.deadline:
            return None
        if line == "PAIRING " + self.name and self.phase == "starting":
            self.phase = "pairing"
            self.deadline = now + 120
            return "Select the name below in Bluetooth settings"
        if line == "CONNECTED" and self.phase == "pairing":
            self.phase = "confirming"
            return "Confirm pairing on your device"
        if line.startswith(("ADV_ERROR", "PAIR_ERROR")):
            self.reset_link()
            return "Pairing failed. Reconnect and try again."
        match = re.fullmatch(r"OWNER_KEY ([0-9a-fA-F]{32})", line)
        if match and self.phase == "confirming":
            value = match[1].lower()
            self.reset_link()
            if value in ("0" * 32, "f" * 32):
                return "Invalid result. Please pair again."
            self.key = value
            return "Key received"
        return None

    def export(self, clipboard):
        if self.key:
            clipboard.clipboard_clear()
            clipboard.clipboard_append(self.key)


INK, MUTED, ACCENT = "#132b38", "#526778", "#006b60"
PAPER, WHITE, LINE = "#f0f5f6", "#ffffff", "#d4e0e2"


class App:
    def __init__(self, root):
        self.root = root
        self.session = Session()
        self.port = None
        self.buffer = b""
        self.revealed = False
        self.status = tk.StringVar(value="Select your ESP32 serial port")
        self.last_view = None
        self.device = tk.StringVar()
        root.title("IRK Pair")
        root.configure(bg=PAPER)
        root.resizable(False, False)
        family = font.nametofont("TkDefaultFont").actual("family")
        self.face = family
        self.mono = font.nametofont("TkFixedFont").actual("family")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TButton", font=(family, 10, "bold"), padding=(12, 9),
                        background="#e4edef", foreground=INK, borderwidth=0)
        style.map("TButton", background=[("active", "#d2e3e7")],
                  foreground=[("disabled", "#748594")])
        style.configure("Primary.TButton", background=ACCENT, foreground=WHITE)
        style.map("Primary.TButton", background=[("disabled", "#dbe6e7"), ("active", "#00564d")],
                  foreground=[("disabled", "#667a80")])
        style.configure("TCombobox", padding=7, arrowsize=14)
        top = tk.Frame(root, bg=INK, padx=26, pady=20)
        top.pack(fill="x")
        self.label(top, "IRK Pair", 22, WHITE, True).pack(side="left")
        self.label(top, "BLUETOOTH LE    /    USB", 9, "#91e4cd", True).pack(side="right")
        body = tk.Frame(root, bg=PAPER, padx=22, pady=18)
        body.pack(fill="both")
        card = self.card(body)
        self.label(card, "01    Connect your board", 12, INK, True).pack(anchor="w")
        row = tk.Frame(card, bg=WHITE)
        row.pack(fill="x", pady=(10, 0))
        self.ports = ttk.Combobox(row, textvariable=self.device, state="readonly",
                                  font=(family, 10), width=23)
        self.ports.pack(side="left", fill="x", expand=True)
        self.scan = ttk.Button(row, text="Refresh", command=self.refresh)
        self.scan.pack(side="left", padx=8)
        self.connect = ttk.Button(row, text="Connect", command=self.toggle_port)
        self.connect.pack(side="left")
        pair = self.card(body)
        self.label(pair, "02    Pair one device", 12, INK, True).pack(anchor="w")
        self.label(pair, "Start pairing, then choose the matching name on your device.", 10).pack(
            anchor="w", pady=(5, 12))
        row = tk.Frame(pair, bg=WHITE)
        row.pack(fill="x")
        self.badge = self.label(row, "Waiting for board", 12, ACCENT, True)
        self.badge.pack(side="left")
        self.action = ttk.Button(row, style="Primary.TButton", text="Start pairing",
                                 command=self.toggle_pair)
        self.action.pack(side="right")
        tk.Label(pair, textvariable=self.status, font=(family, 10), bg=WHITE,
                 fg=MUTED, anchor="w", wraplength=460, justify="left").pack(fill="x", pady=(8, 0))
        result = self.card(body)
        self.label(result, "03    Identity Resolving Key", 12, INK, True).pack(anchor="w")
        self.display = tk.Label(result, font=(self.mono, 12), width=36,
                                bg=PAPER, fg=INK, pady=10)
        self.display.pack(fill="x", pady=12)
        row = tk.Frame(result, bg=WHITE)
        row.pack(fill="x")
        self.show = ttk.Button(row, text="Show", command=self.reveal)
        self.show.pack(side="left")
        self.clear = ttk.Button(row, text="Clear", command=self.forget)
        self.clear.pack(side="left", padx=8)
        self.copy = ttk.Button(row, style="Primary.TButton", text="Copy to clipboard", command=self.export)
        self.copy.pack(side="right")
        self.label(body, "Only pair your own device. Clipboard history or sync may retain a copy.\n"
                         "Clear removes the result from this window only.", 9).pack(anchor="w")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()
        self.tick()

    def label(self, parent, text, size, color=MUTED, bold=False):
        return tk.Label(parent, text=text, font=(self.face, size, "bold" if bold else "normal"),
                        fg=color, bg=parent["bg"], justify="left", padx=0, pady=0)

    @staticmethod
    def card(parent):
        box = tk.Frame(parent, bg=WHITE, padx=18, pady=15, highlightthickness=1,
                       highlightbackground=LINE)
        box.pack(fill="x", pady=(0, 12))
        return box

    def refresh(self):
        ports = sorted(p.device for p in list_ports.comports())
        self.ports.configure(values=ports)
        if self.device.get() not in ports:
            self.device.set(ports[0] if len(ports) == 1 else "")
        if not self.session.key:
            self.status.set("Choose a port and connect" if ports else "Plug in the board and click Refresh")

    def toggle_port(self):
        if self.port:
            self.disconnect("Disconnected")
            return
        try:
            self.port = serial.Serial(self.device.get(), 115200, timeout=0, write_timeout=.35)
            self.port.reset_input_buffer()
            self.last_poll = 0
            self.until = time.monotonic() + 10
            self.status.set("Checking board firmware…")
        except (serial.SerialException, OSError, ValueError):
            self.disconnect("Port unavailable. Close other serial tools and try again.")

    def disconnect(self, message):
        if self.port:
            try:
                if self.session.phase != "idle":
                    self.port.write(b"RESET\n")
            except (OSError, serial.SerialException):
                pass
            finally:
                self.port.close()
        self.buffer = b""
        self.port = None
        self.session.reset_link()
        self.status.set(message)

    def toggle_pair(self):
        if self.session.phase != "idle":
            self.disconnect("Cancelled. Reconnect after the board restarts.")
        elif self.port and self.session.start(time.monotonic()):
            try:
                self.port.write(b"PAIR\n")
                self.status.set("Starting Bluetooth…")
            except (OSError, serial.SerialException):
                self.disconnect("USB disconnected")

    def reveal(self):
        self.revealed = not self.revealed
        self.render()

    def export(self):
        if self.session.key:
            try:
                self.session.export(self.root)
                self.status.set("Copied. Paste into your trusted app before closing.")
            except tk.TclError:
                self.status.set("Clipboard unavailable. Use Show in private.")

    def forget(self):
        self.session.key = None
        self.revealed = False
        self.status.set("Result cleared. Reconnect to pair another device.")
        self.render()

    def render(self):
        s = self.session
        active = s.phase != "idle"
        self.ports.configure(state="disabled" if self.port else "readonly")
        self.scan.configure(state="disabled" if self.port else "normal")
        self.connect.configure(text="Disconnect" if self.port else "Connect",
                               state="normal" if self.device.get() and not s.key else "disabled")
        self.action.configure(text="Cancel" if active else "Start pairing",
                              state="normal" if active or s.ready else "disabled")
        caption = "Key received" if s.key else "Waiting for board"
        if s.ready or active:
            caption = s.name
        if s.phase in ("pairing", "confirming"):
            caption += f"   ·   {max(0, int(s.deadline-time.monotonic()))}s"
        self.badge.configure(text=caption)
        for button in (self.copy, self.show, self.clear):
            button.configure(state="normal" if s.key else "disabled")
        self.show.configure(text="Hide" if self.revealed else "Show")
        self.display.configure(text=(s.key if self.revealed else "•" * 32) if s.key else "—")

    def tick(self):
        now = time.monotonic()
        s = self.session
        try:
            if self.port:
                self.buffer += self.port.read(2048)
                while b"\n" in self.buffer:
                    line, self.buffer = self.buffer.split(b"\n", 1)
                    msg = s.consume(line.strip().decode("ascii", "replace"), now)
                    if msg:
                        self.status.set(msg)
                        if s.key or (s.phase == "idle" and not s.ready):
                            self.disconnect(msg)
                            break
                        self.until = now + 6
                if len(self.buffer) > 4096:
                    self.disconnect("Unexpected serial data. Check your port.")
                if self.port and s.phase != "idle":
                    if now >= s.deadline:
                        self.disconnect("Timed out. Reconnect and try again.")
                elif self.port and now > self.until:
                    self.disconnect("No response. Check the firmware and USB port.")
                elif self.port and now - self.last_poll > 1:
                    self.port.write(b"\nSTATUS\n")
                    self.last_poll = now
        except (OSError, serial.SerialException):
            self.disconnect("USB disconnected. Reconnect the board and try again.")
        # Refresh widgets only on a state change or a countdown tick.
        view = (bool(self.port), self.device.get(), s.phase, s.name, s.ready,
                bool(s.key), int(s.deadline - now) if s.phase != "idle" else 0)
        if view != self.last_view:
            self.render()
            self.last_view = view
        self.root.after(150, self.tick)

    def close(self):
        self.disconnect("")
        self.forget()
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    App(window)
    window.mainloop()
