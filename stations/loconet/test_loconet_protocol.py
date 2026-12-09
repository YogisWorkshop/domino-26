import unittest

from stations.loconet import loconet_protocol as p


class FramerTests(unittest.TestCase):
    def test_two_messages_in_one_read(self):
        messages = p.Framer().feed(bytes.fromhex("b0 00 30 7f b0 00 20 6f"))
        self.assertEqual([m.hex(" ") for m in messages], ["b0 00 30 7f", "b0 00 20 6f"])

    def test_message_in_two_pieces(self):
        framer = p.Framer()
        self.assertEqual(framer.feed(bytes.fromhex("b2 3a")), [])
        self.assertEqual(len(framer.feed(bytes.fromhex("50 27"))), 1)

    def test_junk_and_cut_short(self):
        framer = p.Framer()
        self.assertEqual(len(framer.feed(bytes.fromhex("3a 50 b2 3a 40 37"))), 1)
        self.assertEqual(len(framer.feed(bytes.fromhex("b0 01 b2 3a 50 27"))), 1)

    def test_two_byte_message(self):
        self.assertEqual(p.Framer().feed(p.POWER_ON), [p.POWER_ON])


class BuildTests(unittest.TestCase):
    def test_known_bytes_from_the_lab(self):
        # captured on the real LocoBuffer-NG: turnout 1, closed, ON then OFF
        self.assertEqual(p.SwitchRequest(1, True, True).to_bytes().hex(" "), "b0 00 30 7f")
        self.assertEqual(p.SwitchRequest(1, True, False).to_bytes().hex(" "), "b0 00 20 6f")

    def test_thrown_has_no_direction_bit(self):
        self.assertEqual(p.SwitchRequest(1, False, True).to_bytes().hex(" "), "b0 00 10 5f")

    def test_high_address(self):
        message = p.SwitchRequest(2048, False, True).to_bytes()
        self.assertTrue(p.checksum_ok(message))
        self.assertEqual(p.decode(message), p.SwitchRequest(2048, False, True))

    def test_address_range(self):
        for bad in (0, 2049, -1):
            with self.assertRaises(ValueError):
                p.SwitchRequest(bad, True, True).to_bytes()

    def test_power_messages(self):
        self.assertEqual(p.POWER_ON.hex(" "), "83 7c")
        self.assertEqual(p.POWER_OFF.hex(" "), "82 7d")
        self.assertEqual(p.READ_SLOT_0.hex(" "), "bb 00 00 44")

    def test_round_trip(self):
        for address in (1, 2, 127, 128, 129, 1024, 2048):
            for closed in (True, False):
                for on in (True, False):
                    message = p.SwitchRequest(address, closed, on).to_bytes()
                    self.assertTrue(p.checksum_ok(message))
                    self.assertEqual(p.decode(message), p.SwitchRequest(address, closed, on))


class DecodeTests(unittest.TestCase):
    def test_power(self):
        self.assertEqual(p.decode(p.POWER_ON), p.PowerReport(True))
        self.assertEqual(p.decode(p.POWER_OFF), p.PowerReport(False))
        self.assertEqual(p.decode(p.with_checksum([p.OPC_IDLE])), p.PowerReport(False))

    def slot_read(self, track):
        body = [0xE7, 0x0E, 0x00, 0x00, 0, 0, 0, track, 0, 0, 0, 0, 0]
        return p.with_checksum(body)

    def test_slot_zero_track_status(self):
        self.assertEqual(p.decode(self.slot_read(0x07)), p.PowerReport(True))     # on, running
        self.assertEqual(p.decode(self.slot_read(0x05)), p.PowerReport(False))    # on, paused (emergency stop)
        self.assertEqual(p.decode(self.slot_read(0x04)), p.PowerReport(False))    # off

    def test_sensor_from_the_lab(self):
        # the address arithmetic was verified on the real bus in the lab (3, 117, 92); these bytes are built by hand
        self.assertEqual(p.decode(bytes.fromhex("b2 01 50 e0")).address, 3)
        self.assertTrue(p.decode(bytes.fromhex("b2 01 50 e0")).occupied)

    def test_unused_opcodes(self):
        self.assertIsNone(p.decode(p.with_checksum([0xA0, 0x01, 0x40])))


if __name__ == "__main__":
    unittest.main()