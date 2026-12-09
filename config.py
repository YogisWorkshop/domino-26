import os
from enum import Enum, auto

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")

GEAR_ICON_PATH = os.path.join(ASSETS_DIR, "gear.svg")
APP_ICON_PATH = os.path.join(ASSETS_DIR, "domino-26.svg")
GEAR_SIZE = 40

GRID_SIZE = 80
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 800
FULLSCREEN = True

TILE_ICON_SIZE = 80

TRACK_WIDTH = 12

SHOW_LABELS = True
LABEL_FONT_SIZE = 20
LABEL_MARGIN = 6
LABEL_COLOR = "#000000"

PANEL_COLS = SCREEN_WIDTH // GRID_SIZE
PANEL_ROWS = SCREEN_HEIGHT // GRID_SIZE

BACKGROUND_COLOR = "#B8DBB7"

TILE_COLOR = "#99cc99"
TILE_BORDER_COLOR = "#808080"
TILE_BORDER_WIDTH = 0
TRACK_COLOR = "#000000"
INACTIVE_TRACK_COLOR = "#999999"
SELECTION_HIGHLIGHT_COLOR = "#00ffff"

BUTTON_COLOR_RED_ON = "#ff3333"
BUTTON_COLOR_RED_OFF = "#660000"
BUTTON_COLOR_GREEN_ON = "#33cc33"
BUTTON_COLOR_GREEN_OFF = "#004d00"
BUTTON_COLOR_BLUE_ON = "#3399ff"
BUTTON_COLOR_BLUE_OFF = "#003366"

SIGNAL_COLOR_RED = "#FF3333"
SIGNAL_COLOR_GREEN = "#33CC33"

CONNECTION_COLOR_CONNECTED = "#33cc33"
CONNECTION_COLOR_CONNECTING = "#ffbf00"
CONNECTION_COLOR_LOST = "#ff3333"
CONNECTION_COLOR_OFF = "#999999"

POWER_COLOR_GO = "#33cc33"
POWER_COLOR_STOP = "#ff3333"
POWER_COLOR_UNKNOWN = "#999999"

LONG_PRESS_MS = 1000

CONFIRM_TIMEOUT_MS = 2000

STATION_TYPES = ["None", "Simulator", "ECoS", "CS3", "DCC-EX", "LocoBuffer"]

STATION_TYPE = "None"
STATION_HOST = ""
LOCONET_PORT = ""
LOCONET_BAUD = "57600"
LOCONET_FLOW = "None"          # or "RTS/CTS"
DCCEX_PORT = 2560
DCCEX_ADDRESSING = "DCC address"      # or "Turnout ID"

APPEARANCE_SPECS = [
    {"key": "TRACK_WIDTH", "label": "Track Width", "type": int, "min": 1, "max": 30},
    {"key": "TILE_BORDER_WIDTH", "label": "Tile Border Width", "type": int, "min": 0, "max": 10},
    {"key": "SHOW_LABELS", "label": "Show Labels", "type": bool},
    {"key": "LABEL_FONT_SIZE", "label": "Label Font Size", "type": int, "min": 6, "max": 40},
    {"key": "LABEL_MARGIN", "label": "Label Margin", "type": int, "min": 0, "max": 10}, 
]

COLOR_SPECS = [
    {"key": "TILE_COLOR", "label": "Tile Color", "type": "color"},
    {"key": "BACKGROUND_COLOR", "label": "Background Color", "type": "color"},
    {"key": "TRACK_COLOR", "label": "Track Color", "type": "color"},
    {"key": "INACTIVE_TRACK_COLOR", "label": "Inactive Track Color", "type": "color"},
    {"key": "TILE_BORDER_COLOR", "label": "Tile Border Color", "type": "color"},
    {"key": "LABEL_COLOR", "label": "Label Color", "type": "color"},
    {"key": "SELECTION_HIGHLIGHT_COLOR", "label": "Selection Highlight Color", "type": "color"},

]

SYSTEM_SETTINGS = [
    {"key": "SCREEN_WIDTH", "label": "Screen Width", "type": int, "min": 320, "max": 7680},
    {"key": "SCREEN_HEIGHT", "label": "Screen Height", "type": int, "min": 240, "max": 4320},
    {"key": "GRID_SIZE", "label": "Grid Size", "type": int, "min": 20, "max": 300},
    {"key": "FULLSCREEN", "label": "Fullscreen", "type": bool, "default": True}
]

INTERFACE_SETTINGS = [
    {"key": "STATION_TYPE", "label": "Command Station", "type": "choice", "choices": STATION_TYPES},
    {"key": "STATION_HOST", "label": "Host / IP Address", "type": str, "stations": ["ECoS", "CS3", "DCC-EX"]},
    {"key": "DCCEX_PORT", "label": "Port", "type": int, "min": 1, "max": 65535, "stations": ["DCC-EX"]},
    {"key": "DCCEX_ADDRESSING", "label": "DCC-EX Addressing", "type": "choice", "choices": ["DCC address", "Turnout ID"], "stations": ["DCC-EX"]},
    {"key": "LOCONET_PORT", "label": "Serial Port", "type": "serial_port", "stations": ["LocoBuffer"]},
    {"key": "LOCONET_BAUD", "label": "Baud Rate", "type": "choice", "choices": ["57600", "115200", "38400", "19200"], "stations": ["LocoBuffer"]},
    {"key": "LOCONET_FLOW", "label": "Flow Control", "type": "choice", "choices": ["None", "RTS/CTS"], "stations": ["LocoBuffer"]},
]

SETTINGS_SPECS = APPEARANCE_SPECS + COLOR_SPECS + SYSTEM_SETTINGS + INTERFACE_SETTINGS

DEFAULT_SETTINGS = {spec["key"]: globals()[spec["key"]] for spec in SETTINGS_SPECS}

class PanelMode(Enum):
    EDIT = auto()
    OPERATE = auto()

class Tool(Enum):
    SELECT = auto()
    PLACE = auto()
    MOVE = auto()

def recompute_derived_settings():
    global PANEL_COLS, PANEL_ROWS
    PANEL_COLS = SCREEN_WIDTH // GRID_SIZE
    PANEL_ROWS = SCREEN_HEIGHT // GRID_SIZE