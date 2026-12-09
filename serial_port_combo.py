"""A drop-down of the serial ports on this computer that you can also type into."""
import glob
import os
import sys

from PySide6.QtWidgets import QComboBox
from serial.tools import list_ports

BY_ID_DIR = "/dev/serial/by-id"


def list_serial_ports(by_id_dir=BY_ID_DIR):
    """[(device, description), ...] for the serial ports found right now.

    Works on Windows (COM3), macOS (/dev/cu.usbmodem...) and Linux (/dev/ttyACM0). On Linux
    a port that also has a name in /dev/serial/by-id is listed under that name: it stays the
    same when you replug the device or add another one, while ttyACM0 can turn into ttyACM1.
    """
    by_id = {}
    if sys.platform.startswith("linux"):
        for link in glob.glob(os.path.join(by_id_dir, "*")):
            by_id[os.path.realpath(link)] = link

    ports = []
    for info in sorted(list_ports.comports(), key=lambda item: item.device):
        device = by_id.get(os.path.realpath(info.device), info.device)
        description = info.description if info.description and info.description != "n/a" else ""
        ports.append((device, description))
    return ports


class PortComboBox(QComboBox):
    """Pick a port from the list, or type a path that isn't in it."""

    def __init__(self, value=""):
        super().__init__()
        self.setEditable(True)
        # Without this the box is as wide as its longest entry (a by-id path is 80 characters)
        # and pushes the whole settings page wider than the window.
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(20)
        self.refresh()
        self.refresh()
        self.setEditText(value)
        self.activated.connect(self._chosen)

    def refresh(self):
        typed = self.currentText()
        self.clear()                                  # also clears the text, so put it back
        for device, description in list_serial_ports():
            label = f"{device}  -  {description}" if description else device
            self.addItem(label, device)               # the item's data is the clean path
        self.setEditText(typed)

    def showPopup(self):
        self.refresh()                                # picks up a device plugged in meanwhile
        self.view().setMinimumWidth(self.view().sizeHintForColumn(0) + 30)
        super().showPopup()

    def _chosen(self, index):
        self.setEditText(self.itemData(index))        # the field gets the path, not the label