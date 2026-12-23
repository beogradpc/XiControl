"""Tests for: what kind of device a model is, the network sweep, the order and groups of the home screen,
pinned devices, the new tile, and the older miIO devices (purifiers, humidifiers, fans, Philips, plugs)."""
import atexit
import json
import os
import sys
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.path.isdir(r"C:\Windows\Fonts"):
    os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PySide6.QtCore import QCoreApplication, QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from tests import fake_device as fake  # noqa: E402
from tests import fake_home  # noqa: E402
from xc import miio  # noqa: E402
from xc.catalog import CATEGORIES, CATEGORY_ORDER, category, classify, legacy_profile  # noqa: E402
from xc.order import fold, natural_key, room_id, status_rank  # noqa: E402
from xc.spec import MiotSpec  # noqa: E402
from xc.summary import LegacySummary, Summary  # noqa: E402

app = QApplication.instance() or QApplication([])


def free_windows():
    for w in QApplication.topLevelWidgets():
        w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


atexit.register(free_windows)


def pump(done, seconds=4.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not done():
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()
    return done()


# -- 1: what kind of device ----------------------------------------------------------------------------------
def test_models_are_recognised():
    cases = {
        "yeelink.light.color3": ("light", "light"), "philips.light.bulb": ("light", "light"),
        "chuangmi.plug.m3": ("plug", "plug"), "cuco.plug.v3": ("plug", "plug"),
        "zimi.powerstrip.v2": ("plug", "strip"), "qmi.powerstrip.v1": ("plug", "strip"),   # were "lights"
        "lumi.ctrl_neutral2": ("plug", "switch"),
        "zhimi.airpurifier.mb4": ("air", "purifier"), "zhimi.humidifier.ca4": ("air", "humidifier"),
        "dmaker.fan.p5": ("air", "fan"), "nwt.derh.312en": ("air", "humidifier"),
        "zhimi.heater.za2": ("climate", "heater"), "lumi.acpartner.v3": ("climate", "ac"),
        "viomi.waterheater.e1": ("water", "water"),                                        # was "air"
        "roborock.vacuum.s5": ("vacuum", "vacuum"), "dreame.vacuum.p2029": ("vacuum", "vacuum"),
        "chuangmi.camera.ipc019": ("camera", "camera"), "madv.cateye.mowl3g": ("camera", "doorbell"),
        "miaomiaoce.sensor_ht.t2": ("sensor", "sensor"), "lumi.sensor_magnet.aq2": ("sensor", "door"),
        "lumi.sensor_motion.aq2": ("sensor", "motion"), "hhcc.plantmonitor.v1": ("sensor", "plant"),
        "lumi.sensor_switch.aq2": ("remote", "remote"),                                    # was a "plug"
        "lumi.curtain.hagl04": ("curtain", "curtain"), "lumi.lock.acn02": ("lock", "lock"),
        "xiaomi.wifispeaker.lx06": ("speaker", "speaker"), "xiaomi.tv.v1": ("tv", "tv"),
        "viomi.washer.v33": ("appliance", "appliance"), "mmgg.feeder.fi1": ("pet", "pet"),
        "lumi.gateway.mgl03": ("gateway", "gateway"), "xiaomi.repeater.v2": ("gateway", "gateway"),
        "careli.fryer.maf02": ("kitchen", "kitchen"),
        "": ("other", "other"), "acme.thing.x1": ("other", "other"),
    }
    wrong = {m: (classify(m).key, classify(m).icon) for m, want in cases.items()
             if (classify(m).key, classify(m).icon) != want}
    assert not wrong, wrong
    # Xiaomi's own description of the device wins over the name
    assert classify("acme.thing.x1", "urn:miot-spec-v2:device:dehumidifier:0000A02D:acme-x1:1").key == "air"
    assert classify("lumi.plug.x", "urn:miot-spec-v2:device:magnet-sensor:0000A016:lumi-x:1").icon == "door"
    assert classify("zimi.powerstrip.v2", "not a urn").icon == "strip"
    # every kind has a place in the order, a name for one and for many, and a drawn icon
    from gui.icons import ICONS
    assert sorted(CATEGORY_ORDER, key=CATEGORY_ORDER.get) == [c[0] for c in CATEGORIES]
    for m in cases:
        k = classify(m)
        assert k.label and k.plural and k.icon in ICONS and k.key in CATEGORY_ORDER
    assert category("roborock.vacuum.s5")[0] == "vacuum" and len(category("x")) == 3   # the old call still works


# -- 2: finding devices on the network -------------------------------------------------------------------------
def test_sweep_addresses_and_ids():
    import ipaddress
    net = ipaddress.ip_network("192.168.1.0/24")
    hosts = miio.sweep_addresses([net])
    assert len(hosts) == 254 and hosts[0] == "192.168.1.1" and "192.168.1.255" not in hosts
    assert miio.sweep_addresses([ipaddress.ip_network("10.0.0.0/8")]) == []          # far too many to ask one by one
    assert len(miio.sweep_addresses([net, net])) == 254                              # no address twice
    assert miio.same_device("-1", 0xFFFFFFFF) and miio.same_device(str(0x1A2B3C4D), 0x1A2B3C4D)
    assert not miio.same_device("blt.3.abc", 5) and not miio.same_device("12", 13)


def test_sweep_finds_a_device_that_ignores_broadcasts():
    stop = fake.start_background("127.0.0.1")
    try:
        # no real broadcast: the test stays on this PC and never meets the devices of the network it runs in
        assert miio.discover(timeout=0.6, targets=["127.0.0.99"]) == {}
        found = miio.discover(timeout=1.5, targets=["127.0.0.99"],
                              sweep=[f"127.0.0.{i}" for i in range(1, 9)])
        assert found.get("127.0.0.1") == fake.DEVICE_ID and len(found) == 1
    finally:
        stop.set()
        time.sleep(0.6)


# -- 3: order ---------------------------------------------------------------------------------------------------
def test_names_sort_the_way_people_read_them():
    names = ["Lamp 10", "lamp 2", "Čajna kuhinja", "Zimmer", "kitchen", "Đak", "Šank", "Bedroom", "Lamp 2b"]
    assert sorted(names, key=natural_key) == ["Bedroom", "Čajna kuhinja", "Đak", "kitchen", "lamp 2", "Lamp 2b",
                                              "Lamp 10", "Šank", "Zimmer"]
    assert fold("  Dnevna   SOBA ") == "dnevna soba" and room_id("Čajna Kuhinja") == room_id("cajna kuhinja")
    assert natural_key(None) == () and sorted(["b", None, "a"], key=natural_key)[0] is None
    # on first, then reachable, then not known yet, then offline
    assert [status_rank(o, on) for o, on in ((True, True), (True, False), (True, None), (None, None), (False, True))] \
        == [0, 1, 1, 2, 3]


# -- 4: the home screen -------------------------------------------------------------------------------------------
def _window(tmp, devices, **settings):
    os.environ["HOME"] = os.environ["APPDATA"] = str(tmp)
    from xc.config import app_dir
    cache = os.path.join(app_dir(), "spec_cache")
    fake_home.install_specs(cache)
    with open(os.path.join(cache, "instances.json"), "w") as f:
        json.dump({"_updated": time.time()}, f)
    with open(os.path.join(app_dir(), "config.json"), "w") as f:
        json.dump({"devices": devices, "refresh_seconds": 600, **settings}, f)
    from gui.main_window import MainWindow
    win = MainWindow()
    win.resize(1100, 800)
    win.show()
    app.processEvents()
    return win


def _dev(did, name, model, room, **more):
    return {"did": did, "name": name, "model": model, "ip": "", "token": "", "room": room, "mode": "auto", **more}


HOME = [
    _dev("1", "Lamp 10", "yeelink.light.color3", "living room"),
    _dev("2", "Lamp 2", "yeelink.light.color3", "Living room"),
    _dev("3", "Power strip", "zimi.powerstrip.v2", "Čajna kuhinja"),
    _dev("4", "Vacuum", "roborock.vacuum.s5", "Bedroom"),
    _dev("5", "Thermometer", "miaomiaoce.sensor_ht.t2", ""),
    _dev("6", "Heater", "zhimi.heater.za2", "Bedroom"),
]


def _shown(home):
    return [(g["title"], [home.main.cfg.device(d)["name"] for d in g["dids"] if not home.tiles[d].isHidden()])
            for g in home.groups if not g["head"].isHidden() or len(home.groups) == 1]


def test_home_groups_sorts_filters_and_pins(tmp_path):
    win = _window(tmp_path, [dict(d) for d in HOME])
    home = win.home
    try:
        # rooms in alphabetical order whatever their capitals and accents; no room last; names by number
        assert _shown(home) == [("Bedroom", ["Heater", "Vacuum"]), ("Čajna kuhinja", ["Power strip"]),
                                ("living room", ["Lamp 2", "Lamp 10"]), ("No room", ["Thermometer"])]
        assert home.groups[0]["head"].count.text().startswith("2 devices")
        chips = [home.chips_lay.itemAt(i).widget().text() for i in range(home.chips_lay.count())
                 if home.chips_lay.itemAt(i).widget()]
        assert chips == ["All devices", "Bedroom", "Čajna kuhinja", "living room"]       # one chip per room
        # tiles of one grid are equally wide and fill the row
        widths = {home.tiles[d].width() for d in ("4", "6")}
        assert len(widths) == 1 and widths.pop() >= 236
        # by kind of device
        home.set_order("group_by", "type")
        assert [t for t, _n in _shown(home)] == ["Lights", "Plugs & switches", "Heating & cooling",
                                                 "Vacuums", "Sensors"]
        assert home.tiles["3"].room.text() == "Čajna kuhinja" and not home.tiles["3"].room.isHidden()
        assert win.cfg.data["group_by"] == "type"
        home.set_order("group_by", "none")
        assert _shown(home) == [("All devices", ["Heater", "Lamp 2", "Lamp 10", "Power strip", "Thermometer",
                                                 "Vacuum"])]
        assert home.groups[0]["head"].isHidden()                                           # one group: no heading
        # what is switched on comes first; offline devices go last
        home.set_order("sort_by", "status")
        win.hub.state("6").online = False
        win.hub.state("2").online = True
        win.hub.state("4").online = True
        home.tidy()
        names = _shown(home)[0][1]
        assert names[:2] == ["Lamp 2", "Vacuum"] and names[-1] == "Heater"
        home.set_order("sort_by", "name")
        home.set_order("offline_last", True)
        assert _shown(home)[0][1][-1] == "Heater" and _shown(home)[0][1][0] == "Lamp 2"
        home.set_order("offline_last", False)
        # pinned devices get a group of their own at the top, in every grouping
        home.set_order("group_by", "room")
        win.set_pinned("5", True)
        assert _shown(home)[0] == ("Pinned", ["Thermometer"]) and not home.tiles["5"].star.isHidden()
        assert win.cfg.device("5")["pinned"] is True and "No room" not in [t for t, _ in _shown(home)]
        from gui.device_menu import build_device_menu
        menu = build_device_menu(win, "5")
        pin = next(a for a in menu.actions() if a.text().startswith("Pin to the top"))
        assert pin.isChecked()
        pin.trigger()
        assert "pinned" not in win.cfg.device("5") and _shown(home)[0][0] == "Bedroom"
        # search: without accents, by room, by kind of device
        home.search.setText("cajna")
        assert _shown(home) == [("Čajna kuhinja", ["Power strip"])]
        home.search.setText("sensor")
        assert _shown(home) == [("No room", ["Thermometer"])]
        home.search.setText("nothing like this")
        assert _shown(home) == [] and not home.no_match.isHidden() and "nothing like this" in home.no_match_text.text()
        home.clear_filters()
        assert home.no_match.isHidden() and len(_shown(home)) == 4
        # a room chip shows that room whatever the capitals of its devices' room names
        home.set_room("living room")
        assert _shown(home) == [("living room", ["Lamp 2", "Lamp 10"])]
        home.set_room(None)
        assert "1 offline" in home.subtitle.text()
        # the kind of device as its description states it: icon and group follow, and it is remembered
        win.hub.state("5").spec = MiotSpec({"type": "urn:miot-spec-v2:device:air-monitor:0000A008:x:1", "services": []})
        home._spec_ready("5")
        assert win.cfg.device("5")["urn"].startswith("urn:miot-spec-v2:device:air-monitor")
    finally:
        win.hub.stop() if hasattr(win.hub, "stop") else None
        win.close()


def test_group_turns_everything_off(tmp_path, monkeypatch):
    win = _window(tmp_path, [dict(d) for d in HOME[:2]])
    home = win.home
    try:
        from PySide6.QtWidgets import QMessageBox
        hub = win.hub
        for did in ("1", "2"):
            st = hub.state(did)
            st.online, st.summary, st.values = True, LegacySummary(legacy_profile("yeelink.light.color3")), {"power": "on"}
            home.refresh_tile(did)
        home.tidy()
        head = home.groups[0]["head"]
        assert "2 on" in head.count.text() and not head.off_btn.isHidden() and head.off_btn.text() == "Turn all 2 off"
        sent, asked = [], []
        monkeypatch.setattr(win, "quick_power", lambda did, on: sent.append((did, on)))
        monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: asked.append(a[2]) or QMessageBox.No)
        head.off_btn.click()
        assert sent == [] and "Lamp 2, Lamp 10" in asked[0]                    # asks first; "No" does nothing
        monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
        head.off_btn.click()
        assert sent == [("2", False), ("1", False)]
        hub.state("1").values = {"power": "off"}
        hub.state("2").values = {"power": "off"}
        home.tidy()
        assert head.off_btn.isHidden() and "on" not in head.count.text()
    finally:
        win.close()


def test_tile_shows_state_at_a_glance():
    from gui.home import TILE_SIZES, DeviceTile
    from gui.hub import DeviceState
    info = {"did": "9", "name": "Door sensor", "model": "lumi.sensor_magnet.aq2"}
    tile = DeviceTile(info, "medium")
    assert tile.icon.icon_name() == "door" and tile.sizeHint().width() == TILE_SIZES["medium"][0]
    st = DeviceState()
    st.summary, st.online = LegacySummary(legacy_profile("roborock.vacuum.s5")), True
    st.values = {"state": 8, "battery": 12}
    tile.update_state(st, False, None)
    assert not tile.warn.isHidden() and "12 %" in tile.warn.toolTip() and tile.dot.colour() == "accent"
    st.values["battery"] = 80
    tile.update_state(st, False, None)
    assert tile.warn.isHidden()
    st.online = False
    tile.update_state(st, False, None)
    assert tile.status.text() == "Offline" and tile.dot.colour() == "bad" and not tile.icon.is_on()
    tile.show()
    tile.resize(340, tile.height())
    app.processEvents()
    tile.set_room("A room with a very long name indeed, " + "far too long " * 6)   # in any font
    assert tile.room.text().endswith("…") and tile.room.toolTip().startswith("A room")
    wide = DeviceTile({"did": "8", "name": "x" * 60, "model": ""}, "medium")
    wide.show()
    short = wide.name.text()
    wide.resize(360, 160)                          # a wider tile has room for more of a long name
    app.processEvents()
    assert len(wide.name.text()) > len(short) and wide.name.toolTip() == "x" * 60
    tile.close()
    wide.close()


# -- 5: older devices over the local network --------------------------------------------------------------------
def test_older_models_have_profiles_and_newer_ones_do_not():
    assert legacy_profile("zhimi.airpurifier.m1")["title"] == "Air purifier"
    assert legacy_profile("zhimi.airpurifier.mb4") is None and legacy_profile("zhimi.fan.za5") is None   # MIoT
    assert legacy_profile("zhimi.humidifier.cb1")["status"]["params"][3] == "temperature"
    assert legacy_profile("zhimi.humidifier.v1")["status"]["params"][3] == "temp_dec"
    assert legacy_profile("chuangmi.plug.v1")["power"]["on"] == ("set_on", [])
    assert legacy_profile("chuangmi.plug.m1")["title"] == "Smart plug"                 # the general one, as before
    assert legacy_profile("zimi.powerstrip.v2")["title"] == "Power strip"
    assert legacy_profile("yeelink.light.color3")["title"] == "Yeelight"
    assert legacy_profile("roborock.vacuum.s5")["title"] == "Robot vacuum"
    from xc.catalog import LEGACY_PROFILES
    for p in LEGACY_PROFILES:                # every profile is complete and reads what it shows
        assert {"title", "status", "fields", "buttons", "choices", "sliders"} <= set(p)
        if p["status"]["kind"] == "list":
            for key, *_rest in p["fields"]:
                assert key in p["status"]["params"], (p["title"], key)
            for *_x, key in [c for c in p["choices"] if len(c) > 4 and c[4]]:
                assert key in p["status"]["params"], (p["title"], key)
            for s in p["sliders"]:
                assert s[5] in p["status"]["params"], (p["title"], s[5])


def test_older_devices_read_out():
    s = LegacySummary(legacy_profile("zhimi.airpurifier.v6"))
    data = s.parse(["on", "favorite", 23, 231, 41, 77, 10, "on", "off", "off"])
    assert s.is_on(data) is True and s.status_text(data) == "On · Favorite"
    shown = dict((label, value) for _sign, label, value in s.metric_values(data, limit=20))
    assert shown["Temperature"] == "23.1 °C" and shown["PM2.5"] == "23 µg/m³" and shown["Filter left"] == "77 %"
    assert "Power" not in shown and shown["Child lock"] == "Off"
    plug = LegacySummary(legacy_profile("chuangmi.plug.v1"))
    data = plug.parse([True, False, 31])
    assert plug.is_on(data) is True and plug.status_text(data) == "On · Off"
    assert plug.is_on(plug.parse([False, False, 31])) is False
    assert dict((n, v) for _s, n, v in plug.metric_values(data)) == {"USB": "Off", "Temperature": "31 °C"}
    vac = LegacySummary(legacy_profile("roborock.vacuum.s5"))
    shown = dict((n, v) for _s, n, v in vac.metric_values({"state": 8, "clean_time": 1260, "clean_area": 21500000},
                                                          limit=20))
    assert shown["Last clean time"] == "21 min" and shown["Last clean area"] == "21.5 m²"
    fan = LegacySummary(legacy_profile("zhimi.fan.za4"))
    data = fan.parse(["off", 35, 0, "on", 60, 0, "off"])
    assert fan.is_on(data) is False and fan.status_text(data) == "Off · 35%"


def _fan_device():
    state = {"power": "off", "speed_level": 35, "natural_level": 0, "angle_enable": "off", "angle": 60,
             "poweroff_time": 0, "child_lock": "off"}
    calls = []

    def legacy(st, method, params):
        if method == "miIO.info":
            return None
        calls.append((method, params))
        if method == "get_prop":
            return [st.get(k) for k in params]
        if method == "set_power":
            st["power"] = params[0]
        elif method == "set_speed_level":
            st["speed_level"] = params[0]
        elif method == "set_angle":
            st["angle"] = params[0]
        else:
            return {"__error": {"code": -32601, "message": "Method not found."}}
        return ["ok"]

    return {"did": 0x00F4A001, "token": "0f" * 16, "model": "zhimi.fan.za4", "state": state, "legacy": legacy,
            "action": lambda *a: None}, calls


def test_older_fan_over_the_network(tmp_path):
    dev, calls = _fan_device()
    stop = fake.start_background("127.0.0.1", dev=dev, stop=threading.Event())
    win = _window(tmp_path, [{"did": str(dev["did"]), "name": "Old fan", "model": dev["model"], "ip": "127.0.0.1",
                              "token": dev["token"], "room": "Bedroom", "mode": "local"}])
    did = str(dev["did"])
    try:
        hub = win.hub
        hub.poll(did)
        assert pump(lambda: hub.state(did).online is True and "speed_level" in hub.state(did).values, 6)
        tile = win.home.tiles[did]
        assert tile.icon.icon_name() == "fan" and hub.has_power(did) and hub.is_on(did) is False
        assert pump(lambda: tile.status.text() == "Off · 35%")
        assert "Swing angle: 60 °" in tile.metrics.toolTip()
        hub.set_power(did, True)
        assert pump(lambda: dev["state"]["power"] == "on", 6) and ("set_power", ["on"]) in calls
        win.open_device(did)
        assert pump(lambda: win.page is not None and win.page.summary is not None, 6)
        win.page.raw("set_angle", [90], "ok")
        assert pump(lambda: dev["state"]["angle"] == 90, 6)
    finally:
        win.close_device()
        win.close()
        stop.set()
        time.sleep(0.6)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
