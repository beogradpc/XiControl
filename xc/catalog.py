"""Device categories (for icons/grouping) and control profiles for older devices
that predate the MIoT spec and only understand legacy miIO commands."""
from __future__ import annotations

from typing import NamedTuple


class Kind(NamedTuple):
    """What a device is: its category (for grouping and sorting) and which picture shows it."""
    key: str        # category key, e.g. "plug"
    emoji: str      # the category's sign where only text can be shown (menus, lists)
    label: str      # "Plug"
    plural: str     # "Plugs & switches" - the heading of a group on the home screen
    icon: str       # which drawn icon (gui.icons) shows it, e.g. "strip" for a power strip


# key, sign, label, heading of the group. The order is the order of the groups on the home screen.
CATEGORIES = [
    ("light", "💡", "Light", "Lights"),
    ("plug", "🔌", "Plug", "Plugs & switches"),
    ("air", "🌬️", "Air", "Air treatment"),
    ("climate", "♨️", "Climate", "Heating & cooling"),
    ("vacuum", "🧹", "Vacuum", "Vacuums"),
    ("camera", "📷", "Camera", "Cameras"),
    ("sensor", "🌡️", "Sensor", "Sensors"),
    ("remote", "🔘", "Remote", "Buttons & remotes"),
    ("curtain", "▤", "Curtain", "Curtains"),
    ("lock", "🔒", "Lock", "Locks"),
    ("kitchen", "🍳", "Kitchen", "Kitchen"),
    ("appliance", "🧺", "Appliance", "Appliances"),
    ("water", "💧", "Water", "Water"),
    ("speaker", "🔊", "Speaker", "Speakers"),
    ("tv", "📺", "TV", "TV & media"),
    ("pet", "🐾", "Pet", "Pets"),
    ("gateway", "📡", "Gateway", "Gateways & network"),
    ("other", "📦", "Device", "Other devices"),
]
CATEGORY_ORDER = {c[0]: i for i, c in enumerate(CATEGORIES)}
_BY_KEY = {c[0]: c for c in CATEGORIES}


def _kind(key: str, icon: str | None = None) -> Kind:
    k, emoji, label, plural = _BY_KEY[key]
    return Kind(k, emoji, label, plural, icon or k)


# 1. Xiaomi's own name for the kind of device: the fourth part of its MIoT type, e.g. "outlet" in
#    urn:miot-spec-v2:device:outlet:0000A002:cuco-v3:1. Known as soon as the device's description has been
#    downloaded once, and right for models nobody has listed here.
#    (category, icon, exact names, parts of names) - the first rule that fits decides.
_URN_RULES = [
    ("camera", "doorbell", ("video-doorbell", "doorbell", "cat-eye"), ()),
    ("camera", "camera", ("camera",), ("camera",)),
    ("vacuum", "vacuum", ("vacuum", "sweeper", "mopping-machine", "window-cleaner"), ("vacuum",)),
    ("water", "water", ("water-purifier", "water-heater", "water-dispenser", "water-softener", "faucet",
                        "toilet", "toilet-seat", "kettle-dispenser"), ("water-",)),
    ("pet", "pet", ("fish-tank", "litter-box", "cat-toilet"), ("pet-",)),
    ("curtain", "curtain", ("curtain", "airer", "window-opener", "blind"), ("curtain",)),
    ("lock", "lock", ("lock", "safe-box", "safe"), ("-lock", "lock-")),
    ("remote", "remote", ("remote-control", "wireless-switch", "ir-remote-control", "magic-cube", "button"),
     ("remote",)),
    ("sensor", "door", ("magnet-sensor", "door-sensor", "window-sensor"), ()),
    ("sensor", "motion", ("motion-sensor", "occupancy-sensor", "presence-sensor", "vibration-sensor"), ()),
    ("sensor", "plant", ("plant-monitor", "flower-monitor"), ("plant",)),
    ("sensor", "sensor", ("hygrometer", "thermometer"), ("sensor", "monitor", "detector")),
    ("gateway", "gateway", ("gateway", "router", "repeater", "wifi-repeater", "mesh"), ("gateway", "router")),
    ("climate", "ac", ("air-conditioner", "air-condition-outlet", "air-conditioner-outlet"), ("air-condition",)),
    ("climate", "heater", ("heater", "thermostat", "bath-heater", "floor-heating", "electric-blanket",
                           "towel-rack", "heat-pump"), ("heat", "thermostat")),
    ("air", "fan", ("fan", "ceiling-fan", "ventilation"), ()),
    ("air", "humidifier", ("humidifier", "dehumidifier"), ("humidifier",)),
    ("air", "purifier", ("air-purifier", "air-fresh", "car-air-purifier"), ("air-purifier", "air-fresh")),
    ("appliance", "appliance", ("washer", "dryer", "dishwasher", "fridge", "washer-dryer", "clothes-dryer"),
     ("washer", "fridge")),
    ("kitchen", "kitchen", ("cooker", "oven", "microwave-oven", "air-fryer", "kettle", "juicer", "health-pot",
                            "hood", "coffee-machine", "bread-maker", "toaster", "steamer", "blender",
                            "cooking-machine"),
     ("cooker", "cooking", "oven", "fryer", "pot")),
    ("tv", "tv", ("television", "tv-box", "projector", "set-top-box"), ("television", "projector")),
    ("speaker", "speaker", ("speaker", "soundbar"), ("speaker",)),
    ("plug", "strip", ("power-strip",), ()),
    ("plug", "switch", ("switch", "relay", "wall-switch"), ("switch",)),
    ("plug", "plug", ("outlet", "socket", "plug"), ("outlet",)),
    ("light", "light", ("light", "night-light", "ambient-light", "fan-light"), ("light", "lamp")),
]

# 2. The second part of the model name ("powerstrip" in zimi.powerstrip.v2) for devices whose description
#    isn't known yet, and for the old ones that have none.
_TYPE_EXACT = {
    "light": "light", "lamp": "light", "bulb": "light", "bslamp": "light", "ceiling": "light",
    "plug": "plug", "outlet": "plug", "socket": "plug", "powerstrip": ("plug", "strip"),
    "switch": ("plug", "switch"), "relay": ("plug", "switch"), "ctrl_neutral1": ("plug", "switch"),
    "airpurifier": ("air", "purifier"), "airp": ("air", "purifier"), "airfresh": ("air", "purifier"),
    "carairpuri": ("air", "purifier"), "fan": ("air", "fan"), "humidifier": ("air", "humidifier"),
    "derh": ("air", "humidifier"), "dehumidifier": ("air", "humidifier"), "dehum": ("air", "humidifier"),
    "heater": ("climate", "heater"), "aircondition": ("climate", "ac"), "airc": ("climate", "ac"),
    "acpartner": ("climate", "ac"), "airrtc": ("climate", "ac"), "thermostat": ("climate", "heater"),
    "bhf_light": ("climate", "heater"), "blanket": ("climate", "heater"), "floorheat": ("climate", "heater"),
    "vacuum": "vacuum", "sweeper": "vacuum", "mop": "vacuum", "robot": "vacuum",
    "camera": "camera", "cam": "camera", "ipc": "camera", "cateye": ("camera", "doorbell"),
    "dbell": ("camera", "doorbell"), "doorbell": ("camera", "doorbell"),
    "sensor_ht": "sensor", "weather": "sensor", "sensor_wleak": "sensor", "sensor_smoke": "sensor",
    "sensor_natgas": "sensor", "sensor_gas": "sensor", "airmonitor": "sensor", "airm": "sensor",
    "sen_ill": "sensor", "flood": "sensor", "smoke": "sensor", "hygrothermo": "sensor",
    "sensor_magnet": ("sensor", "door"), "magnet": ("sensor", "door"),
    "sensor_motion": ("sensor", "motion"), "motion": ("sensor", "motion"), "vibration": ("sensor", "motion"),
    "sensor_occupy": ("sensor", "motion"), "plantmonitor": ("sensor", "plant"), "flora": ("sensor", "plant"),
    "flower": ("sensor", "plant"), "flowerpot": ("sensor", "plant"),
    "sensor_switch": "remote", "sensor_86sw1": "remote", "sensor_86sw2": "remote", "sensor_cube": "remote",
    "remote": "remote", "cube": "remote", "ir": "remote", "button": "remote",
    "curtain": "curtain", "airer": "curtain", "blind": "curtain",
    "lock": "lock",
    "fryer": "kitchen", "cooker": "kitchen", "ihcooker": "kitchen", "kettle": "kitchen", "oven": "kitchen",
    "microwave": "kitchen", "foodprocessor": "kitchen", "juicer": "kitchen", "blender": "kitchen",
    "health_pot": "kitchen", "pot": "kitchen", "hood": "kitchen", "coffee": "kitchen", "toaster": "kitchen",
    "pre_cooker": "kitchen", "mfcp": "kitchen",
    "washer": "appliance", "dryer": "appliance", "dishwasher": "appliance", "fridge": "appliance",
    "waterpuri": "water", "waterpurifier": "water", "waterheater": "water", "water_heater": "water",
    "waterh": "water", "toilet": "water", "toiletlid": "water", "dispenser": "water",
    "wifispeaker": "speaker", "speaker": "speaker", "soundbar": "speaker",
    "tv": "tv", "tvbox": "tv", "projector": "tv",
    "feeder": "pet", "pet_waterer": "pet", "petfeeder": "pet", "fishbowl": "pet", "pet": "pet",
    "gateway": "gateway", "hub": "gateway", "router": "gateway", "repeater": "gateway", "wifiext": "gateway",
}
_TYPE_PREFIX = [("ctrl_", ("plug", "switch")), ("switch", ("plug", "switch")), ("sensor_", ("sensor", "sensor")),
                ("camera", ("camera", "camera")), ("vacuum", ("vacuum", "vacuum")), ("light", ("light", "light")),
                ("plug", ("plug", "plug")), ("fan", ("air", "fan")), ("airp", ("air", "purifier")),
                ("waterp", ("water", "water")), ("lock", ("lock", "lock")), ("curtain", ("curtain", "curtain"))]
# brands that make one kind of device, for model names whose second part says nothing
_VENDORS = {"roborock": "vacuum", "rockrobo": "vacuum", "dreame": "vacuum", "ijai": "vacuum", "roidmi": "vacuum",
            "yeelink": "light", "philips": "light", "opple": "light", "cuco": "plug", "isa": "camera",
            "mxiang": "camera"}
# 3. Anything else: words anywhere in the model name (checked in this order).
_NEEDLES = [
    ("vacuum", "vacuum", ("vacuum", "sweeper")),
    ("camera", "camera", ("camera", "cateye", ".ipc", "doorbell", "dbell")),
    ("plug", "strip", ("powerstrip",)),
    ("water", "water", ("waterheater", "water_heater", "waterpuri")),
    ("speaker", "speaker", ("wifispeaker", "speaker", "soundbar")),
    ("kitchen", "kitchen", ("fryer", "cooker", "kettle", "oven", "microwave", "foodprocessor")),
    ("air", "purifier", ("airpurifier", "airfresh")),
    ("air", "humidifier", ("humidifier",)),
    ("climate", "heater", ("heater",)),
    ("climate", "ac", ("aircondition", "airrtc", ".acpartner")),
    ("light", "light", ("light", "lamp", "bulb")),
    ("plug", "plug", ("plug", "outlet", ".relay")),
    ("sensor", "sensor", ("sensor", "weather", "plantmon")),
    ("gateway", "gateway", ("gateway", "router")),
]


def _from_urn(urn: str) -> Kind | None:
    parts = (urn or "").lower().split(":")
    if len(parts) < 4 or parts[2] != "device":
        return None
    name = parts[3]
    for key, icon, exact, contains in _URN_RULES:
        if name in exact:
            return _kind(key, icon)
    for key, icon, _exact, contains in _URN_RULES:
        if any(c in name for c in contains):
            return _kind(key, icon)
    return None


def classify(model: str, urn: str = "") -> Kind:
    """What kind of device this is. `urn` is the device's MIoT type when it is known (it wins: it is
    Xiaomi's own statement); otherwise the model name decides."""
    found = _from_urn(urn)
    if found:
        return found
    m = (model or "").lower()
    parts = m.split(".")
    typ = parts[1] if len(parts) > 1 else ""
    hit = _TYPE_EXACT.get(typ)
    if hit is None and typ:
        hit = next((v for prefix, v in _TYPE_PREFIX if typ.startswith(prefix)), None)
    if hit is None and parts[0] in _VENDORS and len(parts) > 1:
        hit = _VENDORS[parts[0]]
    if hit is not None:
        return _kind(*((hit,) if isinstance(hit, str) else hit))
    for key, icon, needles in _NEEDLES:
        if any(n in m for n in needles):
            return _kind(key, icon)
    return _kind("other")


def category(model: str, urn: str = "") -> tuple[str, str, str]:
    """(key, sign, label) of the device's category."""
    k = classify(model, urn)
    return k.key, k.emoji, k.label


# Legacy profiles -----------------------------------------------------------
ROBOROCK_STATES = {
    1: "Starting", 2: "Charger disconnected", 3: "Idle", 4: "Remote control", 5: "Cleaning",
    6: "Returning to dock", 7: "Manual mode", 8: "Charging", 9: "Charging problem", 10: "Paused",
    11: "Spot cleaning", 12: "Error", 13: "Shutting down", 14: "Updating", 15: "Docking",
    16: "Going to target", 17: "Zone cleaning", 18: "Room cleaning", 22: "Emptying bin",
    23: "Washing mop", 26: "Going to wash mop", 100: "Fully charged",
}

LEGACY_PROFILES = [
    {
        "match": ("roborock.vacuum", "rockrobo.vacuum"),
        "title": "Robot vacuum",
        "status": {"method": "get_status", "params": [], "kind": "dict"},
        "fields": [
            ("state", "Status", ROBOROCK_STATES, ""),
            ("battery", "Battery", None, "%"),
            ("fan_power", "Suction", {101: "Quiet", 102: "Balanced", 103: "Turbo", 104: "Max", 105: "Mop only"}, ""),
            ("clean_time", "Last clean time", None, "s"),
            ("clean_area", "Last clean area", "area", ""),
            ("error_code", "Error code", None, ""),
        ],
        "buttons": [
            ("▶  Start", "app_start", []),
            ("⏸  Pause", "app_pause", []),
            ("⏹  Stop", "app_stop", []),
            ("🏠  Dock", "app_charge", []),
            ("◎  Spot clean", "app_spot", []),
            ("🔔  Find me", "find_me", [""]),
        ],
        "choices": [
            ("Suction", "set_custom_mode", ["{v}"],
             [(101, "Quiet"), (102, "Balanced"), (103, "Turbo"), (104, "Max")]),
        ],
        "sliders": [],
    },
    {
        "match": ("yeelink.light",),
        "title": "Yeelight",
        "power": {"key": "power", "on_value": "on", "on": ("set_power", ["on", "smooth", 400]),
                  "off": ("set_power", ["off", "smooth", 400])},
        "status": {"method": "get_prop", "params": ["power", "bright", "ct", "rgb", "color_mode"], "kind": "list"},
        "fields": [
            ("power", "Power", None, ""),
            ("bright", "Brightness", None, "%"),
            ("ct", "Color temperature", None, "K"),
        ],
        "buttons": [("Toggle", "toggle", [])],
        "choices": [],
        "sliders": [
            ("Brightness", "set_bright", 1, 100, ["{v}", "smooth", 400], "bright"),
            ("Color temperature", "set_ct_abx", 1700, 6500, ["{v}", "smooth", 400], "ct"),
        ],
    },
    {
        "match": ("chuangmi.plug", "qmi.powerstrip", "zimi.powerstrip", "lumi.plug"),
        "title": "Smart plug",
        "power": {"key": "power", "on_value": "on", "on": ("set_power", ["on"]), "off": ("set_power", ["off"])},
        "status": {"method": "get_prop", "params": ["power", "temperature"], "kind": "list"},
        "fields": [("power", "Power", None, ""), ("temperature", "Temperature", None, "°C")],
        "buttons": [],
        "choices": [],
        "sliders": [],
    },
]


# ---- older Wi-Fi devices that speak plain miIO ("get_prop" with property names) --------------------------
# A profile with "models" is for exactly those models: their newer siblings are MIoT devices and get their
# controls from their description instead. Fields: (key, title, mapping, unit) where mapping is a dict
# (value -> text), "tenth" (the device reports tenths), "area" or None.
_ON_OFF = [("on", "On"), ("off", "Off")]
_SWITCH = {"on": "On", "off": "Off"}
_PW = {"key": "power", "on_value": "on", "on": ("set_power", ["on"]), "off": ("set_power", ["off"])}


def _humidifier(models, temp, modes, extra_fields=(), extra_choices=()):
    return {
        "models": models, "title": "Humidifier", "power": _PW,
        "status": {"method": "get_prop", "kind": "list",
                   "params": ["power", "mode", "humidity", temp[0], "limit_hum", "buzzer", "child_lock",
                              *[f[0] for f in extra_fields]]},
        "fields": [("power", "Power", None, ""),
                   ("mode", "Mode", {"silent": "Silent", "medium": "Medium", "high": "High", "auto": "Auto"}, ""),
                   ("humidity", "Humidity", None, "%"), temp,
                   ("limit_hum", "Target humidity", None, "%"), *extra_fields,
                   ("child_lock", "Child lock", _SWITCH, "")],
        "buttons": [],
        "choices": [("Mode", "set_mode", ["{v}"], modes, "mode"),
                    ("Target humidity", "set_limit_hum", ["{v}"], [(v, f"{v} %") for v in (30, 40, 50, 60, 70, 80)],
                     "limit_hum"),
                    *extra_choices,
                    ("Sound", "set_buzzer", ["{v}"], _ON_OFF, "buzzer"),
                    ("Child lock", "set_child_lock", ["{v}"], _ON_OFF, "child_lock")],
        "sliders": [],
    }


_HUM_MODES = [("silent", "Silent"), ("medium", "Medium"), ("high", "High")]
_DRY = ("Dry mode", "set_dry", ["{v}"], _ON_OFF, "dry")

_OLDER = [
    {
        "models": tuple(f"zhimi.airpurifier.{x}" for x in ("v1", "v2", "v3", "v5", "v6", "v7", "m1", "m2", "ma1",
                                                             "ma2", "sa1", "sa2", "mc1", "mc2")),
        "title": "Air purifier", "power": _PW,
        "status": {"method": "get_prop", "kind": "list",
                   "params": ["power", "mode", "aqi", "temp_dec", "humidity", "filter1_life", "favorite_level",
                              "led", "buzzer", "child_lock"]},
        "fields": [("power", "Power", None, ""),
                   ("mode", "Mode", {"auto": "Auto", "silent": "Sleep", "favorite": "Favorite", "idle": "Idle"}, ""),
                   ("aqi", "PM2.5", None, "µg/m³"), ("temp_dec", "Temperature", "tenth", "°C"),
                   ("humidity", "Humidity", None, "%"), ("filter1_life", "Filter left", None, "%"),
                   ("favorite_level", "Favorite level", None, ""), ("child_lock", "Child lock", _SWITCH, "")],
        "buttons": [],
        "choices": [("Mode", "set_mode", ["{v}"], [("auto", "Auto"), ("silent", "Sleep"), ("favorite", "Favorite")],
                     "mode"),
                    ("Display light", "set_led", ["{v}"], _ON_OFF, "led"),
                    ("Sound", "set_buzzer", ["{v}"], _ON_OFF, "buzzer"),
                    ("Child lock", "set_child_lock", ["{v}"], _ON_OFF, "child_lock")],
        "sliders": [("Favorite level", "set_level_favorite", 0, 14, ["{v}"], "favorite_level", "")],
    },
    _humidifier(("zhimi.humidifier.v1",), ("temp_dec", "Temperature", "tenth", "°C"), _HUM_MODES),
    _humidifier(("zhimi.humidifier.ca1",), ("temp_dec", "Temperature", "tenth", "°C"),
                [("auto", "Auto"), *_HUM_MODES], [("dry", "Dry mode", _SWITCH, "")], [_DRY]),
    _humidifier(("zhimi.humidifier.cb1", "zhimi.humidifier.cb2"), ("temperature", "Temperature", None, "°C"),
                [("auto", "Auto"), *_HUM_MODES], [("dry", "Dry mode", _SWITCH, "")], [_DRY]),
    {
        "models": tuple(f"zhimi.fan.{x}" for x in ("v2", "v3", "sa1", "za1", "za3", "za4")),
        "title": "Fan", "power": _PW,
        "status": {"method": "get_prop", "kind": "list",
                   "params": ["power", "speed_level", "natural_level", "angle_enable", "angle", "poweroff_time",
                              "child_lock"]},
        "fields": [("power", "Power", None, ""), ("speed_level", "Speed", None, "%"),
                   ("natural_level", "Natural wind", None, "%"), ("angle_enable", "Swing", _SWITCH, ""),
                   ("angle", "Swing angle", None, "°"), ("poweroff_time", "Switches off in", None, "s"),
                   ("child_lock", "Child lock", _SWITCH, "")],
        "buttons": [("Turn left", "set_move", ["left"]), ("Turn right", "set_move", ["right"])],
        "choices": [("Swing", "set_angle_enable", ["{v}"], _ON_OFF, "angle_enable"),
                    ("Swing angle", "set_angle", ["{v}"], [(v, f"{v}°") for v in (30, 60, 90, 120)], "angle"),
                    ("Switch off after", "set_poweroff_time", ["{v}"],
                     [(0, "Never"), (3600, "1 h"), (7200, "2 h"), (14400, "4 h"), (28800, "8 h")], None),
                    ("Child lock", "set_child_lock", ["{v}"], _ON_OFF, "child_lock")],
        "sliders": [("Speed", "set_speed_level", 1, 100, ["{v}"], "speed_level", "%"),
                    ("Natural wind", "set_natural_level", 0, 100, ["{v}"], "natural_level", "%")],
    },
    {
        "models": tuple(f"philips.light.{x}" for x in ("bulb", "candle", "candle2", "downlight", "ceiling",
                                                        "zyceiling")),
        "title": "Philips light", "power": _PW,
        "status": {"method": "get_prop", "kind": "list", "params": ["power", "bright", "cct", "snm"]},
        "fields": [("power", "Power", None, ""), ("bright", "Brightness", None, "%"),
                   ("cct", "Color temperature", None, "%"),
                   ("snm", "Scene", {0: "None", 1: "Bright", 2: "TV", 3: "Warm", 4: "Night"}, "")],
        "buttons": [],
        "choices": [("Scene", "apply_fixed_scene", ["{v}"], [(1, "Bright"), (2, "TV"), (3, "Warm"), (4, "Night")],
                     "snm")],
        "sliders": [("Brightness", "set_bright", 1, 100, ["{v}"], "bright", "%"),
                    ("Color temperature (warm to cool)", "set_cct", 1, 100, ["{v}"], "cct", "%")],
    },
    {
        "models": ("chuangmi.plug.v1",), "title": "Smart plug with USB",
        "power": {"key": "on", "on_value": True, "off_value": False, "on": ("set_on", []), "off": ("set_off", [])},
        "status": {"method": "get_prop", "kind": "list", "params": ["on", "usb_on", "temperature"]},
        "fields": [("on", "Power", None, ""), ("usb_on", "USB", {True: "On", False: "Off"}, ""),
                   ("temperature", "Temperature", None, "°C")],
        "buttons": [("USB on", "set_usb_on", []), ("USB off", "set_usb_off", [])],
        "choices": [], "sliders": [],
    },
    {
        "models": ("chuangmi.plug.v3",), "title": "Smart plug with USB",
        "power": {"key": "on", "on_value": True, "off_value": False, "on": ("set_power", ["on"]),
                  "off": ("set_power", ["off"])},
        "status": {"method": "get_prop", "kind": "list", "params": ["on", "usb_on", "temperature", "wifi_led"]},
        "fields": [("on", "Power", None, ""), ("usb_on", "USB", {True: "On", False: "Off"}, ""),
                   ("temperature", "Temperature", None, "°C"), ("wifi_led", "Indicator light", _SWITCH, "")],
        "buttons": [("USB on", "set_usb_on", []), ("USB off", "set_usb_off", [])],
        "choices": [("Indicator light", "set_wifi_led", ["{v}"], _ON_OFF, "wifi_led")], "sliders": [],
    },
    {
        "models": ("qmi.powerstrip.v1", "zimi.powerstrip.v2"), "title": "Power strip", "power": _PW,
        "status": {"method": "get_prop", "kind": "list",
                   "params": ["power", "power_consume_rate", "current", "temperature", "mode"]},
        "fields": [("power", "Power", None, ""), ("power_consume_rate", "Load", None, "W"),
                   ("current", "Current", None, "A"), ("temperature", "Temperature", None, "°C"),
                   ("mode", "Mode", {"green": "Eco", "normal": "Normal"}, "")],
        "buttons": [],
        "choices": [("Mode", "set_power_mode", ["{v}"], [("normal", "Normal"), ("green", "Eco")], "mode")],
        "sliders": [],
    },
]
LEGACY_PROFILES[2:2] = _OLDER          # ahead of the general plug profile, which matches by the start of the name


def legacy_profile(model: str) -> dict | None:
    m = (model or "").lower()
    for p in LEGACY_PROFILES:
        if m in p.get("models", ()) or any(m.startswith(x) for x in p.get("match", ())):
            return p
    return None


def fill(template, value):
    if isinstance(template, list):
        return [fill(t, value) for t in template]
    if template == "{v}":
        return value
    return template
