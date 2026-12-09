"""LocoNet serial client: a background thread reads, the main program sends.

Works with any interface that passes raw LocoNet bytes over a serial port: LocoBuffer-NG,
LocoBuffer-USB, Arduino-based interfaces. Only the serial settings differ.
"""
import os
import threading

import serial

from stations.loconet import loconet_protocol as p


class LoconetClient:
    def __init__(self, port_name, baud, rtscts, on_message, on_disconnect):
        self.on_message = on_message
        self.on_disconnect = on_disconnect
        self._send_lock = threading.Lock()
        self._expected = None                    # (bytes, Event): we are waiting for this echo
        self._closing = False

        options = {}
        if os.name == "posix":
            options["exclusive"] = True          # two programs reading one port would split the bytes
        self.port = serial.serial_for_url(
            port_name, baudrate=baud, timeout=0.1, rtscts=rtscts, **options
        )
        self.reader = threading.Thread(target=self._read_loop, daemon=True)
        self.reader.start()

    def _read_loop(self):
        framer = p.Framer()
        try:
            while not self._closing:
                data = self.port.read(64)
                for message in framer.feed(data):
                    if not p.checksum_ok(message):
                        print(f"LocoNet: bad checksum, ignored: {message.hex(' ')}")
                        continue
                    expected = self._expected
                    if expected is not None and message == expected[0]:
                        expected[1].set()
                    self.on_message(message)
        except (serial.SerialException, OSError):
            pass                                  # unplugged, or closed by close()
        if not self._closing:
            self.on_disconnect()

    def clear_input(self):
        self.port.reset_input_buffer()

    def send(self, message, wait_echo=0.0):
        """Write one message. With wait_echo, wait that long for the interface to repeat it
        back (LocoBuffers do). Returns True if the echo came, False if not."""
        event = threading.Event()
        with self._send_lock:
            if wait_echo:
                self._expected = (message, event)
            self.port.write(message)
            self.port.flush()
        if not wait_echo:
            return False
        echoed = event.wait(wait_echo)
        self._expected = None
        return echoed

    def close(self):
        self._closing = True
        self.reader.join(timeout=1)               # the reader checks the flag every 0.1 s
        try:
            self.port.close()
        except (serial.SerialException, OSError):
            pass