"""A pretend LocoBuffer + LocoNet for testing without hardware.  python tools/fake_loconet.py

It creates a virtual serial port (a pty) and prints its name, e.g. /dev/pts/4. Put that name
in the app's LocoNet "Serial Port" setting. Everything the app sends is printed, decoded.

Like a LocoBuffer it repeats (echoes) every message it receives, so the app sees its own
commands on the "bus". Like a Digitrax command station it answers a slot-0 read with the
track status. Both can be switched off to imitate other interfaces.

Console: t <addr> r|g   = a turnout command "from another throttle" (r = thrown, g = closed)
         go / stop / idle = track power from another throttle (idle = emergency stop)
         echo             = turn the LocoBuffer echo on / off (an interface that doesn't echo)
         master           = turn the command station on / off (no slot-0 answer when off)
         list             = turnouts seen so far and the power state
         q                = quit
"""
import os
import sys
import threading
import time
import tty

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from stations.loconet import loconet_protocol as p

_print_lock = threading.Lock()


def log(text):
    with _print_lock:
        print(f"{time.strftime('%H:%M:%S')}.{int(time.time() * 1000) % 1000:03d}  {text}", flush=True)


class FakeLoconet:
    def __init__(self):
        self.master_fd, slave_fd = os.openpty()
        tty.setraw(slave_fd)                       # no echo, no line editing: raw bytes
        tty.setraw(self.master_fd)
        self.slave_name = os.ttyname(slave_fd)
        self._slave_fd = slave_fd                  # keep it open so the pty stays alive
        self.echo = True
        self.master = True
        self.power = False
        self.turnouts = {}                         # address -> "closed" / "thrown"
        threading.Thread(target=self._serve, daemon=True).start()

    def _write(self, message):
        os.write(self.master_fd, message)

    def _serve(self):
        framer = p.Framer()
        while True:
            try:
                data = os.read(self.master_fd, 64)
            except OSError:
                return
            for message in framer.feed(data):
                self._handle(message)

    def _handle(self, message):
        decoded = p.decode(message)
        ok = "" if p.checksum_ok(message) else "  BAD CHECKSUM"
        log(f"<< app   {message.hex(' '):<14} {self._describe(message, decoded)}{ok}")
        if self.echo:
            self._write(message)
        self._remember(decoded)
        if message == p.READ_SLOT_0 and self.master:
            self._write(self._slot_zero())
            log(">> slot 0 read answered")

    def _describe(self, message, decoded):
        if isinstance(decoded, p.SwitchRequest):
            return f"turnout {decoded.address} {'closed' if decoded.closed else 'thrown'} {'ON' if decoded.on else 'OFF'}"
        if isinstance(decoded, p.PowerReport):
            return {p.OPC_GPON: "power ON", p.OPC_GPOFF: "power OFF", p.OPC_IDLE: "IDLE (emergency stop)"}.get(message[0], "slot read")
        if message == p.READ_SLOT_0:
            return "read slot 0"
        return ""

    def _remember(self, decoded):
        if isinstance(decoded, p.SwitchRequest) and decoded.on:
            self.turnouts[decoded.address] = "closed" if decoded.closed else "thrown"
        if isinstance(decoded, p.PowerReport):
            self.power = decoded.on

    def _slot_zero(self):
        track = (p.TRACK_POWER | p.TRACK_RUNNING | 0x04) if self.power else 0x04
        return p.with_checksum([p.OPC_SL_RD_DATA, 0x0E, 0x00, 0x00, 0, 0, 0, track, 0, 0, 0, 0, 0])

    def from_throttle(self, message):
        log(f">> other {message.hex(' '):<14} {self._describe(message, p.decode(message))}")
        self._remember(p.decode(message))
        self._write(message)


def main():
    fake = FakeLoconet()
    print(f"Fake LocoBuffer on {fake.slave_name}  (set this as the Serial Port, baud does not matter)")
    print(__doc__.split("Console:")[1])
    while True:
        try:
            parts = input().split()
        except (EOFError, KeyboardInterrupt):
            break
        if not parts:
            continue
        command = parts[0]
        if command == "q":
            break
        elif command == "t" and len(parts) == 3 and parts[1].isdigit() and parts[2] in ("r", "g"):
            closed = parts[2] == "g"
            address = int(parts[1])
            fake.from_throttle(p.SwitchRequest(address, closed, True).to_bytes())
            time.sleep(0.2)
            fake.from_throttle(p.SwitchRequest(address, closed, False).to_bytes())
        elif command in ("go", "stop", "idle"):
            message = {"go": p.POWER_ON, "stop": p.POWER_OFF, "idle": p.with_checksum([p.OPC_IDLE])}[command]
            fake.from_throttle(message)
        elif command == "echo":
            fake.echo = not fake.echo
            print("echo", "ON" if fake.echo else "OFF")
        elif command == "master":
            fake.master = not fake.master
            print("command station", "ON" if fake.master else "OFF (no answer to slot reads)")
        elif command == "list":
            print("turnouts:", fake.turnouts or "none yet", " power:", "GO" if fake.power else "STOP")
        else:
            print("?  (t <addr> r|g, go, stop, idle, echo, master, list, q)")


if __name__ == "__main__":
    main()