"""LocoNet protocol: bytes <-> messages. No serial port in here, so it is easy to test.

A LocoNet message is 2, 4, 6 or N bytes. The first byte (the opcode) has bit 7 set, every
other byte has it clear, and the last byte is a checksum (all bytes XORed give 0xFF).

What the panel uses:
    B0  OPC_SW_REQ        throw/close a turnout. Sent as ON then OFF (a pulse).
    82  OPC_GPOFF         track power off          83  OPC_GPON   track power on
    85  OPC_IDLE          emergency stop (power stays on, all locos stopped)
    BB  OPC_RQ_SL_DATA    ask for a slot; slot 0 comes back with the track status
    E7  OPC_SL_RD_DATA    slot data (14 bytes); byte 7 is the track status
    B2  OPC_INPUT_REP     sensor report (decoded, not used by the panel yet)
"""
from dataclasses import dataclass

OPC_GPOFF = 0x82
OPC_GPON = 0x83
OPC_IDLE = 0x85
OPC_SW_REQ = 0xB0
OPC_INPUT_REP = 0xB2
OPC_RQ_SL_DATA = 0xBB
OPC_SL_RD_DATA = 0xE7

TRACK_POWER = 0x01        # in the slot's track status byte: DCC packets are on the track
TRACK_RUNNING = 0x02      # 0 = paused (emergency stop broadcast)

MIN_ADDRESS = 1
MAX_ADDRESS = 2048


def message_length(message):
    size_bits = (message[0] >> 5) & 0b11
    if size_bits == 0b00:
        return 2
    if size_bits == 0b01:
        return 4
    if size_bits == 0b10:
        return 6
    if len(message) < 2:
        return None
    return message[1]


def checksum_ok(message):
    result = 0
    for byte in message:
        result ^= byte
    return result == 0xFF


def with_checksum(body):
    checksum = 0xFF
    for byte in body:
        checksum ^= byte
    return bytes(body) + bytes([checksum])


class Framer:
    """Cuts a stream of bytes into messages. Junk is dropped, a half message waits."""

    def __init__(self):
        self.buffer = bytearray()

    def feed(self, data):
        self.buffer += data
        messages = []
        while True:
            while self.buffer and self.buffer[0] < 0x80:
                del self.buffer[0]
            if not self.buffer:
                break
            length = message_length(self.buffer)
            if length is None:
                break
            if length < 2 or any(byte >= 0x80 for byte in self.buffer[1:length]):
                del self.buffer[0]          # a new opcode inside: this one was cut short
                continue
            if len(self.buffer) < length:
                break
            messages.append(bytes(self.buffer[:length]))
            del self.buffer[:length]
        return messages


# ---- building messages -------------------------------------------------------------

@dataclass
class SwitchRequest:
    address: int
    closed: bool           # True = closed = straight (green), False = thrown (red)
    on: bool               # a command is a pulse: ON, a moment later OFF

    def to_bytes(self):
        if not MIN_ADDRESS <= self.address <= MAX_ADDRESS:
            raise ValueError(f"LocoNet turnout address must be {MIN_ADDRESS}-{MAX_ADDRESS}, not {self.address}")
        raw = self.address - 1
        sw1 = raw & 0x7F
        sw2 = (raw >> 7) & 0x0F
        if self.closed:
            sw2 |= 0x20
        if self.on:
            sw2 |= 0x10
        return with_checksum([OPC_SW_REQ, sw1, sw2])


POWER_ON = with_checksum([OPC_GPON])
POWER_OFF = with_checksum([OPC_GPOFF])
READ_SLOT_0 = with_checksum([OPC_RQ_SL_DATA, 0x00, 0x00])    # the answer carries the track status


def power_message(on):
    return POWER_ON if on else POWER_OFF


# ---- reading messages --------------------------------------------------------------

@dataclass
class SensorReport:
    address: int
    occupied: bool


@dataclass
class PowerReport:
    on: bool               # True = running, False = off or emergency stop


def decode(message):
    """A message -> SwitchRequest / SensorReport / PowerReport, or None if we don't use it."""
    opcode = message[0]
    if opcode == OPC_SW_REQ and len(message) == 4:
        address = (((message[2] & 0x0F) << 7) | message[1]) + 1
        return SwitchRequest(address, closed=bool(message[2] & 0x20), on=bool(message[2] & 0x10))
    if opcode == OPC_INPUT_REP and len(message) == 4:
        in1, in2 = message[1], message[2]
        address = (((in2 & 0x0F) << 8) | (in1 << 1) | ((in2 & 0x20) >> 5)) + 1
        return SensorReport(address, bool(in2 & 0x10))
    if opcode == OPC_GPON:
        return PowerReport(True)
    if opcode in (OPC_GPOFF, OPC_IDLE):
        return PowerReport(False)
    if opcode == OPC_SL_RD_DATA and len(message) == 14 and message[2] == 0:
        track = message[7]
        return PowerReport(bool(track & TRACK_POWER) and bool(track & TRACK_RUNNING))
    return None