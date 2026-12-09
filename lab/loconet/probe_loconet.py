"""Probe a LocoNet serial interface: listen, then send one turnout command and check for an echo.

  python3 probe_loconet.py PORT [--baud 57600] [--flow none|rtscts] [--address 1] [--listen 5]

PORT can be loop:// for a dry run (everything we write comes straight back).
"""
import argparse
import time

import serial

import loconet_protocol as lp

parser = argparse.ArgumentParser()
parser.add_argument("port")
parser.add_argument("--baud", type=int, default=57600)
parser.add_argument("--flow", choices=["none", "rtscts"], default="none")
parser.add_argument("--address", type=int, default=1)
parser.add_argument("--listen", type=float, default=5.0, help="seconds to listen before sending")
parser.add_argument("--boot", type=float, default=2.0, help="seconds to wait after opening (Arduinos reset)")
args = parser.parse_args()

port = serial.serial_for_url(args.port, baudrate=args.baud, timeout=0.1, rtscts=(args.flow == "rtscts"))
framer = lp.Framer()
print(f"Opened {args.port} at {args.baud} baud, flow control {args.flow}")
time.sleep(args.boot)
port.reset_input_buffer()


def read_for(seconds, want=None):
    """Read for a while, print what arrives. Returns True if `want` showed up."""
    found = False
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        for message in framer.feed(port.read(64)):
            ok = "ok " if lp.checksum_ok(message) else "BAD"
            print(f"  << {ok} {message.hex(' '):<18} {lp.decode(message)}")
            if message == want:
                found = True
    return found


print(f"Listening for {args.listen} s ...")
read_for(args.listen)

closed = True
on = lp.SwitchRequest(args.address, closed, on=True).to_bytes()
off = lp.SwitchRequest(args.address, closed, on=False).to_bytes()
print(f"Sending turnout {args.address} closed: ON, then OFF")
port.write(on)
echo_on = read_for(0.5, on)
port.write(off)
echo_off = read_for(1.0, off)
print("Echo of our own commands:", "YES" if echo_on and echo_off else "NO (or only partly)")
port.close()