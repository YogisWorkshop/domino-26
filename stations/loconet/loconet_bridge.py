import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

from stations.bridge import StationBridge
from stations.loconet import loconet_protocol as p
from stations.loconet.loconet_client import LoconetClient


class LoconetBridge(StationBridge):
    """LocoNet through a serial interface (LocoBuffer-NG, LocoBuffer-USB, Arduino ...).

    The panel follows what it SEES ON THE BUS: our own command coming back (LocoBuffers
    repeat everything we send), and commands from other throttles. That is all LocoNet
    offers for plain stationary decoders: there is no "is it really thrown" answer.
    If an interface does not repeat our commands, the bridge assumes they got through
    after ECHO_TIMEOUT and reports the commanded position itself.
    """
    PULSE_SECONDS = 0.2       # a turnout command is ON, then OFF this much later
    ECHO_TIMEOUT = 0.5        # how long to wait for our own command to come back
    BOOT_SECONDS = 2.0        # Arduinos restart when the port is opened; give them time
    SLOT_REPLY_SECONDS = 0.5  # how long to wait for the command station's track status
    DEBUG = False             # True: print every turnout command sent and seen on the bus

    def __init__(self, port_name, baud=57600, rtscts=False):
        super().__init__()
        self.port_name = port_name.strip()
        self.baud = baud
        self.rtscts = rtscts
        self.client = None
        self._token = None
        self._warned_no_echo = False
        self._sender = ThreadPoolExecutor(max_workers=1)

    # ---- hooks (see StationBridge) --------------------------------------

    def _open(self):
        token = object()
        self._token = token
        client = LoconetClient(
            self.port_name, self.baud, self.rtscts,
            self._on_message, lambda: self._client_lost(token),
        )
        time.sleep(self.BOOT_SECONDS)
        client.clear_input()
        self.client = client

    def _resync(self):
        # LocoNet has no turnout query, so turnouts stay as they are until something moves
        # them. Track power: ask the command station for slot 0, whose answer carries the
        # track status. Without a command station on the bus nobody answers: power stays unknown.
        if self.client is not None:
            self.client.send(p.READ_SLOT_0)
            time.sleep(self.SLOT_REPLY_SECONDS)

    def _close(self):
        self._token = None
        client, self.client = self.client, None
        if client is not None:
            client.close()

    def _send_turnout(self, address, protocol, diverging):
        if self.client is None:
            raise ConnectionError("not connected")
        closed = not diverging
        on = p.SwitchRequest(address, closed, on=True).to_bytes()     # ValueError if out of range
        off = p.SwitchRequest(address, closed, on=False).to_bytes()
        self._sender.submit(self._do_turnout, self.client, self._token, on, off, address, diverging)

    def _send_power(self, on):
        if self.client is None:
            raise ConnectionError("not connected")
        message = p.power_message(on)
        self._sender.submit(self._do_power, self.client, self._token, message, on)

    # ---- sending (runs on the sender thread, never the UI thread) --------

    def _do_turnout(self, client, token, on, off, address, diverging):
        started = time.monotonic()
        try:
            echoed = client.send(on, wait_echo=self.ECHO_TIMEOUT)
            if self.DEBUG:
                print(f"LocoNet sent  turnout {address} {'thrown' if diverging else 'closed'}, "
                      f"echo {'seen' if echoed else 'NOT seen'}")
            if not echoed:
                self._note_no_echo()
                self.turnout_changed.emit(address, "DCC", diverging)
            remaining = self.PULSE_SECONDS - (time.monotonic() - started)
            if remaining > 0:
                time.sleep(remaining)
            client.send(off)
        except OSError:
            self._client_lost(token)

    def _do_power(self, client, token, message, on):
        try:
            if not client.send(message, wait_echo=self.ECHO_TIMEOUT):
                self._note_no_echo()
                self.report_power(on)
        except OSError:
            self._client_lost(token)

    def _note_no_echo(self):
        if not self._warned_no_echo:
            self._warned_no_echo = True
            print("LocoNet: the interface does not repeat our commands; "
                  "assuming they reach the bus and showing the commanded position.")

    # ---- incoming (runs on the client's reader thread) -------------------

    def _on_message(self, message):
        try:
            decoded = p.decode(message)
            if isinstance(decoded, p.SwitchRequest):
                if self.DEBUG:
                    print(f"LocoNet bus   turnout {decoded.address} "
                          f"{'closed' if decoded.closed else 'thrown'} {'ON' if decoded.on else 'OFF'}")
                if decoded.on:                    # the OFF half of the pulse changes nothing
                    self.turnout_changed.emit(decoded.address, "DCC", not decoded.closed)
            elif isinstance(decoded, p.PowerReport):
                self.report_power(decoded.on)
        except Exception:
            traceback.print_exc()                 # never let a bug kill the reader thread

    def _client_lost(self, token):
        if token is self._token:
            self.report_lost()