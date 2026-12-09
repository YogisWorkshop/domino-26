from PySide6.QtWidgets import QGraphicsItem
from PySide6.QtGui import QBrush, QColor, QPen, QPainter, QFont, QFontMetrics
from PySide6.QtCore import Qt, QRectF, QPointF, QTimer

import config
from config import PanelMode, Tool

LABEL_POSITION_SPEC = {"key": "label_position", "label": "Label Position", "type": "choice",
                       "choices": ["Top", "Center", "Bottom"], "default": "Bottom"}

def uses_turnout_id():
    """True when the station wants the tile's ID (a number) instead of Address and Protocol."""
    return config.STATION_TYPE == "DCC-EX" and config.DCCEX_ADDRESSING == "Turnout ID"

def uses_protocol():
    """False when the station has no MM/DCC choice (LocoNet, DCC-EX): the Protocol field is then ignored."""
    return config.STATION_TYPE not in ("LocoBuffer", "DCC-EX")

def wire_protocol(protocol):
    """The protocol as the bridge reports it back: always "DCC" for stations without the choice."""
    return protocol if uses_protocol() else "DCC"

class Tile(QGraphicsItem):
    property_specs = []

    def __init__(self):
        super().__init__()
        self.selected = False
        self._press_timer = None
        self.setTransformOriginPoint(config.GRID_SIZE / 2, config.GRID_SIZE / 2)

        for spec in self.property_specs:
            setattr(self, spec["key"], spec["default"])

    def boundingRect(self):
        return QRectF(0, 0, config.GRID_SIZE, config.GRID_SIZE)

    def edge_point(self, direction):
        s = config.GRID_SIZE
        points = {
            "N": (s / 2, 0),
            "S": (s / 2, s),
            "E": (s, s / 2),
            "W": (0, s / 2),
            "NE": (s, 0),
            "NW": (0, 0),
            "SE": (s, s),
            "SW": (0, s),
            "C": (s / 2, s / 2),
        }
        return QPointF(*points[direction])

    def point_at(self, fx, fy):
        return QPointF(fx * config.GRID_SIZE, fy * config.GRID_SIZE)

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipRect(self.boundingRect())
        self.draw(painter)
        self.draw_label(painter)
        if self.selected:
            self._draw_selection_highlight(painter)

    def draw(self, painter):
        pass

    LABEL_PADDING = 4     # gap between the text and the edge of its strip

    def draw_label(self, painter):
        """The tile's label: one font size for all, upright, clipped to the tile."""
        text = getattr(self, "label", "")
        if not config.SHOW_LABELS or not text:
            return

        size = config.GRID_SIZE
        painter.save()
        # The tile may be rotated. Turn the painter back so the text stays upright and
        # "Top" always means the top of the screen (the tile is square, so it still fits).
        center = self.boundingRect().center()
        painter.translate(center)
        painter.rotate(-self.rotation())
        painter.translate(-center)

        font = QFont()
        font.setPixelSize(config.LABEL_FONT_SIZE)
        painter.setFont(font)
        metrics = QFontMetrics(font)

        room = size - 2 * (config.LABEL_MARGIN + self.LABEL_PADDING)

        text_width = metrics.horizontalAdvance(text)
        box_width = min(text_width, room) + 2 * self.LABEL_PADDING
        box_height = metrics.height()
        position = getattr(self, "label_position", "Bottom")
        if position == "Top":
            top = config.LABEL_MARGIN
        elif position == "Center":
            top = (size - box_height) / 2
        else:
            top = size - config.LABEL_MARGIN - box_height
        box = QRectF((size - box_width) / 2, top, box_width, box_height)

        # a strip in the tile color keeps the text readable where it crosses a track line
        strip = QColor(config.TILE_COLOR)
        strip.setAlpha(156)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(strip))
        painter.drawRoundedRect(box, 3, 3)

        painter.setPen(QColor(config.LABEL_COLOR))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()

    def draw_tile_background(self, painter):
        painter.setBrush(QBrush(QColor(config.TILE_COLOR)))
        pen =QPen(QColor(config.TILE_BORDER_COLOR))
        pen.setWidth(config.TILE_BORDER_WIDTH)
        painter.setPen(pen)
        painter.drawRect(self.boundingRect())

    def _draw_selection_highlight(self, painter):
        pen = QPen(QColor(config.SELECTION_HIGHLIGHT_COLOR))
        pen.setWidth(4)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(self.boundingRect())

    def draw_line(self, painter, start, end, active):
        color = QColor(config.TRACK_COLOR) if active else QColor(config.INACTIVE_TRACK_COLOR)    
        pen = QPen(color)
        pen.setWidth(config.TRACK_WIDTH)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(self.edge_point(start), self.edge_point(end))

    def draw_segment(self, painter, start_point, end_point):
        pen = QPen(QColor(config.TRACK_COLOR))
        pen.setWidth(config.TRACK_WIDTH)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(pen)
        painter.drawLine(start_point, end_point)

    def draw_signal_element(self, painter, start_point, end_point, width):
            pen = QPen(QColor(config.TRACK_COLOR))
            pen.setWidth(width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawLine(start_point, end_point)

    def rotate_cw(self):
        self.setRotation((self.rotation() + 90) % 360)

    def mousePressEvent(self, event):
        scene = self.scene()
        if scene is None:
            return

        if scene.mode == PanelMode.OPERATE:
            self.on_tap()
            self.update()
            return

        # Edit mode
        if scene.tool == Tool.SELECT:
            scene.select_tile(self)
        elif scene.tool == Tool.PLACE:
            pass # tappping an occupied tile while pacing: no-op
        elif scene.tool == Tool.MOVE:
            pass # moving torgets empty cells only; handled at scene level

    def mouseReleaseEvent(self, event):
        scene = self.scene()
        if scene is None:
            return
        if scene.mode == PanelMode.OPERATE:
            self.on_release()
            self.update()

    def on_station_turnout(self, address, protocol, diverging):
        pass

    numeric_id_keys = ()      # properties that must be a number in DCC-EX Turnout ID mode

    def field_state(self, key):
        """For the Properties dialog: "normal", "disabled" (greyed) or "hidden"."""
        return "normal"

    def field_label(self, spec):
        """For the Properties dialog: the text next to a field (a tile may change it)."""
        return spec["label"]
    
    def on_release(self):
        self.cancel_long_press()

    def start_long_press(self, callback):
        """Calls callback after LONG_PRESS_MS, unless the finger lifts first."""
        self.cancel_long_press()
        self._press_timer = QTimer()
        self._press_timer.setSingleShot(True)
        self._press_timer.timeout.connect(callback)
        self._press_timer.start(config.LONG_PRESS_MS)

    def cancel_long_press(self):
        if self._press_timer is not None:
            self._press_timer.stop()
            self._press_timer = None

    def on_tap(self):
        pass    

    def to_dict(self):
        data = {
            "type": self.__class__.__name__,
            "rotation": self.rotation(),
        }
        for spec in self.property_specs:
            data[spec["key"]] = getattr(self, spec["key"])
        return data 

    @classmethod
    def from_dict(cls, data):
        tile = cls()
        tile.setRotation(data["rotation"])
        for spec in cls.property_specs:
            tile_value = data.get(spec["key"], spec["default"])
            setattr(tile, spec["key"], tile_value)
        return tile

class StationOutput:
    """For tiles that drive ONE station address as an on/off output: buttons and signals.

    "On" (a lit button, a red signal) is the thrown position, "off" is closed. A tile can
    start the other way round (on_is_closed), and Invert Display swaps it again. Like a
    turnout, the picture follows what the station reports, not the tap. Without a station,
    or with no address set, the tile just flips itself, as before.

    The tile supplies set_output(on) to change its own picture.
    """
    numeric_id_keys = ("id",)
    on_is_closed = False                  # True: "on" is closed (g) on the wire instead of thrown (r)

    def _flip(self):
        """True when "on" means closed (g): the tile's own default, swapped by Invert Display."""
        return self.on_is_closed != self.invert

    def field_state(self, key):
        if uses_turnout_id() and key in ("address", "protocol"):
            return "disabled"             # the ID is what the DCC-EX uses
        if key == "protocol" and not uses_protocol():
            return "disabled"
        return "normal"

    def station_key(self):
        """(address, protocol) as the station knows this output, or None if not usable."""
        if uses_turnout_id():
            number = int(self.id) if self.id.isdigit() else 0
            return (number, "DCC") if number > 0 else None
        return (self.address, wire_protocol(self.protocol)) if self.address > 0 else None

    def request_output(self, on):
        scene = self.scene()
        bridge = scene.bridge if scene is not None else None
        key = self.station_key()
        if key is None:
            if bridge is not None and uses_turnout_id():
                print("DCC-EX in Turnout ID mode needs a number as ID")
                return
            self.set_output(on)               # no address: just a picture
        elif bridge is None:
            self.set_output(on)               # no station: just a picture
        else:
            bridge.send_turnout(key[0], key[1], on != self._flip())   # the picture changes when it answers

    def on_station_turnout(self, address, protocol, diverging):
        if self.station_key() == (address, protocol):
            self.set_output(diverging != self._flip())
            self.update()

class Empty(Tile):
    """A blank tile. With a label it works as a small text plate."""
    property_specs = [
        {"key": "label", "label": "Label", "type": str, "default": ""},
        LABEL_POSITION_SPEC,
    ]

    def draw(self, painter):
        self.draw_tile_background(painter)

class Button(StationOutput,Tile):
    on_is_closed = True                       # a lit button sends g (closed), a dark one r (thrown)
    property_specs = [
            {"key": "id", "label": "ID", "type": str, "max_length": 10, "default": ""},
            {"key": "label", "label": "Label", "type": str, "default": ""},
            LABEL_POSITION_SPEC,
            {"key": "address", "label": "Address", "type": int, "default": 0},
            {"key": "protocol", "label": "Protocol", "type": "choice", "choices": ["DCC", "MM"], "default": "DCC"},
            {"key": "color", "label": "Color", "type": "choice", "choices": ["Red", "Green", "Blue"], "default": "Blue"},
            {"key": "mode", "label": "Mode", "type": "choice", "choices": ["Toggle", "Momentary"], "default": "Toggle"},
            {"key": "invert", "label": "Invert Display", "type": bool, "default": False},
            ]
    
    def __init__(self):
        super().__init__()
        self.on_state = False

    def set_output(self, on):
        self.on_state = on

    def on_tap(self):
        if self.mode == "Momentary":
            self.request_output(True)
        else:
            self.request_output(not self.on_state)

    def on_release(self):
        if self.mode == "Momentary":
            self.request_output(False)
    def draw(self, painter):
        self.draw_tile_background(painter)

        on_color, off_color = self._colors_for(self.color)
        fill_color = QColor(on_color) if self.on_state else QColor(off_color)

        painter.setBrush(QBrush(fill_color))
        painter.setPen(Qt.PenStyle.NoPen)
        center = self.point_at(0.5, 0.5)
        radius = config.GRID_SIZE * 0.25
        painter.drawEllipse(center, radius, radius)    

    def _colors_for(self, color_name):
        mapping = {
            "Red": (config.BUTTON_COLOR_RED_ON, config.BUTTON_COLOR_RED_OFF),
            "Green": (config.BUTTON_COLOR_GREEN_ON, config.BUTTON_COLOR_GREEN_OFF),
            "Blue": (config.BUTTON_COLOR_BLUE_ON, config.BUTTON_COLOR_BLUE_OFF),
        }
        return mapping[color_name]