import sys; sys.path.insert(0, "/opt/ai-workspace/litio-optionless")
import haptic_mx4
#!/usr/bin/env python3
import i18n
from i18n import tr
import sys, os, re, json, datetime, subprocess, xml.etree.ElementTree as ET
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QComboBox, QLineEdit, QCheckBox, QCheckBox, QMessageBox, QFrame, QStackedWidget, QListWidget,
    QSystemTrayIcon, QMenu, QInputDialog, QGraphicsOpacityEffect, QSlider, QCheckBox, QFileDialog
)
from PyQt6.QtCore import Qt, pyqtSignal, QPointF, QRect, QRectF, QByteArray, QTimer, QPropertyAnimation, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QPixmap, QIcon, QPainter, QColor, QPen, QBrush
from PyQt6.QtSvg import QSvgRenderer
from litio_daemon import ensure_config
from bolt_pair import run_bolt_pair
from bolt_scan import get_bolt_names
import threading

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_DIR = os.path.expanduser("~/.config/litio-optionless")
PROFILES_FILE = os.path.join(CONFIG_DIR, "profiles.json")
DEVICES_FILE = os.path.join(APP_DIR, "devices.json")
ANCHORS_FILE = os.path.join(APP_DIR, "callout_anchors.json")
MODEL_ORDER = ["MX Master", "MX Master 2S", "MX Master 3", "MX Master 3S", "MX Master 4"]
ACTION_LABELS = {"gesture_click": tr("Daumen-Gestentaste"), "back": tr("Zurück-Taste"), "forward": tr("Vorwärts-Taste"), "thumb_up": tr("Daumenrad Hoch"), "thumb_down": tr("Daumenrad Runter"), "middle_click": tr("Scrollrad-Klick"), "mode_shift": tr("Modus-Taste"), "haptic_panel": tr("Haptik-Panel")}
PRESET_SHORTCUTS = [(tr("Benutzerdefiniert..."), ""), (tr("Gestentaste (4 Maus-Richtungen)"), "gesture_mode"), (tr("Orbit-Ring (Radial-Menü)"), "orbit_ring"), (tr("Mausrad-Modus (Freilauf / Raster)"), "smartshift_toggle"), (tr("Horizontal Scrollen Links (◀)"), "hscroll_left"), (tr("Horizontal Scrollen Rechts (▶)"), "hscroll_right"), (tr("Lautstärke Hoch"), "XF86AudioRaiseVolume"), (tr("Lautstärke Runter"), "XF86AudioLowerVolume"), (tr("Ton Stumm"), "XF86AudioMute"), ("Play / Pause", "XF86AudioPlay"), (tr("Vorheriger Track (Media Prev)"), "XF86AudioPrev"), (tr("Nächster Track (Media Next)"), "XF86AudioNext"), (tr("Fenster wechseln (Alt+Tab)"), "alt+tab"), (tr("Desktop links wechseln"), "ctrl+alt+left"), (tr("Desktop rechts wechseln"), "ctrl+alt+right"), (tr("Helligkeit hoch"), "XF86MonBrightnessUp"), (tr("Helligkeit runter"), "XF86MonBrightnessDown"), (tr("Kopieren (Strg+C)"), "ctrl+c"), (tr("Einfügen (Strg+V)"), "ctrl+v"), (tr("Ausschneiden (Strg+X)"), "ctrl+x"), (tr("Rückgängig (Strg+Z)"), "ctrl+z"), (tr("Fenster maximieren"), "alt+F10"), (tr("Fenster minimieren"), "window_minimize"), (tr("Super / Startmenü"), "Super_L"), (tr("Computer sperren"), "system_lock"), (tr("Computer Standby"), "system_suspend"), (tr("Mikrofon Stumm (Rad: Pegel)"), "mic_mute"), (tr("Energieprofil umschalten (Rad)"), "power_profile_cycle"), (tr("System-Updates öffnen"), "sys_updates"), (tr("Bildschirmeinstellungen (Rad)"), "sys_display"), (tr("Netzwerkeinstellungen"), "sys_network"), (tr("Bluetooth-Einstellungen"), "sys_bluetooth"), (tr("Sound-Panel öffnen"), "sys_sound"), (tr("Energieoptionen öffnen"), "sys_power"), (tr("System"), "sys_settings"), (tr("Global übernehmen (Standard)"), ""), (tr("Deaktiviert / Natives Verhalten"), "none")]
SUB_PRESET_SHORTCUTS = [(tr("Helligkeit (Rad)"), "XF86MonBrightnessUp") if p[1] == "XF86MonBrightnessUp" else p for p in PRESET_SHORTCUTS if p[1] not in ("gesture_mode", "orbit_ring", "XF86MonBrightnessDown")]

STYLESHEET = """
QMainWindow, QToolTip { background-color: #231E30; color: #F4F0FA; border: 1px solid #9333EA; padding: 6px 8px; border-radius: 6px; font-size: 12px; }
QWidget { background-color: #14121A; color: #F3F0F8; font-family: 'Segoe UI', 'Ubuntu', sans-serif; font-size: 13px; }
QFrame#TopBar { background-color: #1A1724; border-bottom: 1px solid #2C273A; }
QFrame#BottomBar { background-color: #110F17; border-top: 1px solid #2C273A; }
QFrame#Card { background-color: #1C1926; border-radius: 14px; border: 1px solid #2E293D; }
QFrame#StatusPill { background-color: #100E15; border-radius: 8px; border: 1px solid #2A2538; }
QPushButton#TabBtn { background-color: transparent; color: #9C94AD; padding: 14px 20px; border: none; border-bottom: 3px solid transparent; font-size: 14px; font-weight: 600; }
QPushButton#TabBtn:hover { color: #F3F0F8; }
QPushButton#TabBtn[active="true"] { color: #C084FC; border-bottom: 3px solid #A855F7; font-weight: 700; }
QPushButton#AccentBtn { background-color: #9333EA; color: #FFFFFF; font-weight: 700; padding: 10px 18px; border-radius: 8px; border: none; }
QPushButton#AccentBtn:hover { background-color: #A855F7; }
QPushButton#SecondaryBtn { background-color: #252133; color: #E8E3F2; font-weight: 600; padding: 9px 14px; border-radius: 8px; border: 1px solid #3A334F; }
QPushButton#SecondaryBtn:hover { background-color: #322C45; }
QPushButton#HotspotBtn { background-color: #1C1926; color: #EDE8F5; border: 1.5px solid #9333EA; border-radius: 14px; padding: 5px 13px; font-size: 12px; font-weight: 600; }
QPushButton#HotspotBtn:hover, QPushButton#HotspotBtn[selected="true"] { background-color: #A855F7; color: #120E1A; font-weight: 700; }
QComboBox, QLineEdit { background-color: #121018; border: 1px solid #342E47; border-radius: 7px; padding: 7px 11px; color: #F3F0F8; }
QComboBox:focus, QLineEdit:focus { border: 1.5px solid #A855F7; }
QListWidget { background-color: #121018; border: 1px solid #2E293D; border-radius: 8px; padding: 4px; }
QListWidget::item { padding: 9px 11px; border-radius: 6px; }
QListWidget::item:selected { background-color: #9333EA; color: #FFFFFF; font-weight: 700; }
"""

def query_connected_mice(devices_dict):
    raw_bt, raw_up, raw_usb = "", "", ""
    for cmd, trg in [(["bluetoothctl", "devices", "Connected"], "bt"), (["upower", "-d"], "up"), (["lsusb"], "usb")]:
        try:
            out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, timeout=1.0).decode("utf-8", "ignore")
            if trg == "bt": raw_bt = out
            elif trg == "up": raw_up = out
            else: raw_usb = out
        except Exception: pass
    found = {}
    raw_inp = ""
    try:
        raw_inp = open("/proc/bus/input/devices", encoding="utf-8", errors="ignore").read()
    except Exception:
        pass
    hid_text = ("\n".join(get_bolt_names()) + "\n" + raw_inp + "\n" + raw_up).lower()
    for m in reversed(MODEL_ORDER):
        if m in devices_dict and re.search(rf"\b{re.escape(m.lower())}\b", hid_text):
            found[m] = "Bolt / USB"
            hid_text = hid_text.replace(m.lower(), "")
    bt_low = raw_bt.lower()
    for m in reversed(MODEL_ORDER):
        if m in devices_dict and re.search(rf"\b{re.escape(m.lower())}\b", bt_low):
            found[m] = "Bluetooth"; bt_low = bt_low.replace(m.lower(), "")
    res = []
    for m in MODEL_ORDER:
        if m in found:
            pct = 80
            for ublk in raw_up.split("Device:"):
                if m.lower() in ublk.lower():
                    mm = re.search(r"percentage:\s*(\d+)%", ublk)
                    if mm: pct = int(mm.group(1))
            res.append({"name": m, "conn": found[m], "battery": pct})
    return res

class DeviceStatusPill(QFrame):
    def __init__(self, conn="Bolt / USB", battery=85, parent=None):
        super().__init__(parent)
        self.setObjectName("StatusPill"); self.setFixedSize(96, 34); self.conn, self.battery = conn, battery
    def set_status(self, conn, battery): self.conn, self.battery = conn, battery; self.update()
    def paintEvent(self, e):
        super().paintEvent(e); p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        is_bt = "bluetooth" in self.conn.lower(); p.setPen(QPen(QColor("#818CF8" if is_bt else "#A3B83B"), 1.8))
        if is_bt:
            p.drawLine(22, 9, 22, 25); p.drawLine(22, 9, 28, 14); p.drawLine(28, 14, 17, 21); p.drawLine(22, 25, 28, 20); p.drawLine(28, 20, 17, 13)
        else:
            p.drawRoundedRect(16, 11, 14, 12, 3, 3); p.drawLine(20, 17, 26, 17); p.drawLine(23, 14, 23, 20)
        p.setPen(QPen(QColor("#2A2538"), 1)); p.drawLine(44, 7, 44, 27)
        col = QColor("#249E57") if self.battery > 45 else (QColor("#B89B28") if self.battery > 20 else QColor("#B83B3B"))
        p.setPen(QPen(col, 1.6)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawRoundedRect(54, 11, 24, 12, 2, 2)
        p.setBrush(QBrush(col)); p.setPen(Qt.PenStyle.NoPen); p.drawRect(79, 14, 2, 6)
        p.drawRect(56, 13, max(2, int(20 * min(100, max(0, self.battery)) / 100.0)), 8)

class DevicePickerCard(QWidget):
    def __init__(self, dev_info, on_pick, parent=None):
        super().__init__(parent)
        self.dev, self.on_pick, self._scale = dev_info, on_pick, 1.0
        self.setFixedSize(260, 340); self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.anim = QVariantAnimation(self); self.anim.setDuration(180); self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.valueChanged.connect(lambda v: (setattr(self, "_scale", float(v)), self.update()))
        vl = QVBoxLayout(self); vl.setContentsMargins(12, 225, 12, 12); vl.setSpacing(10); vl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl = QLabel(dev_info["name"]); lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #F3F0F8; background: transparent;"); lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); vl.addWidget(lbl)
        row = QHBoxLayout(); row.addStretch(); row.addWidget(DeviceStatusPill(dev_info["conn"], dev_info["battery"])); row.addStretch(); vl.addLayout(row)
    def enterEvent(self, e): self.anim.stop(); self.anim.setStartValue(self._scale); self.anim.setEndValue(1.08); self.anim.start()
    def leaveEvent(self, e): self.anim.stop(); self.anim.setStartValue(self._scale); self.anim.setEndValue(1.0); self.anim.start()
    def mousePressEvent(self, e): self.on_pick(self.dev)
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        mk = {"MX Master": "mx_master", "MX Master 2S": "mx_master_2s", "MX Master 3": "mx_master_3s", "MX Master 3S": "mx_master_3s", "MX Master 4": "mx_master_4"}.get(self.dev["name"], "mx_master_3s")
        sp = os.path.join(APP_DIR, f"{mk}.svg"); bw, bh = 135 * self._scale, 195 * self._scale; rx, ry = (self.width() - bw) / 2.0, 20 + (195 - bh) / 2.0
        if os.path.exists(sp):
            rx_xml = ET.fromstring(open(sp, encoding="utf-8").read())
            for pe in list(rx_xml.iter()):
                for ce in list(pe):
                    if ce.get("id", "") in {"switches", "mbleft", "mbright", "thback", "thfwd", "thmb_gest", "haptic"}: pe.remove(ce)
            for el in rx_xml.iter():
                if el.get("id", "") in {"controls", "scrollwheel", "thumbwheel", "modeswitch"}:
                    for sub in el.iter():
                        if "stroke" in sub.attrib: sub.set("stroke", "#00ffff")
                        if sub.get("fill") not in (None, "none"): sub.set("fill", "#00ffff")
                        if "style" in sub.attrib: sub.set("style", re.sub(r"stroke:[^;]+", "stroke:#00ffff", sub.get("style")))
            rnd = QSvgRenderer(QByteArray(ET.tostring(rx_xml, encoding="utf-8"))); ds = rnd.defaultSize()
            if ds.width() > 0 and ds.height() > 0:
                sc = min(bw / ds.width(), bh / ds.height()); nw, nh = ds.width() * sc, ds.height() * sc; rnd.render(p, QRectF(rx + (bw - nw) / 2.0, ry + (bh - nh) / 2.0, nw, nh))

class ShortcutRecorderEdit(QLineEdit):
    def __init__(self, parent=None):
        super().__init__(parent); self.setPlaceholderText(tr("Klicke & drücke Tastenkombination..."))
    def focusInEvent(self, e): super().focusInEvent(e); self.setStyleSheet("border: 1.5px solid #A855F7; background-color: #1A1626;")
    def focusOutEvent(self, e): super().focusOutEvent(e); self.setStyleSheet("")
    def keyPressEvent(self, e):
        k = e.key(); solo = {Qt.Key.Key_Control: "Control_L", Qt.Key.Key_Shift: "Shift_L", Qt.Key.Key_Alt: "Alt_L", Qt.Key.Key_Super_L: "Super_L", Qt.Key.Key_Super_R: "Super_L"}
        if k in solo: self.setText(solo[k]); e.accept(); return
        mods = [n for flag, n in [(Qt.KeyboardModifier.ControlModifier, "ctrl"), (Qt.KeyboardModifier.AltModifier, "alt"), (Qt.KeyboardModifier.ShiftModifier, "shift"), (Qt.KeyboardModifier.MetaModifier, "Super_L")] if e.modifiers() & flag]
        sp = {Qt.Key.Key_Return: "Return", Qt.Key.Key_Enter: "Return", Qt.Key.Key_Escape: "Escape", Qt.Key.Key_Tab: "Tab", Qt.Key.Key_Backspace: "BackSpace", Qt.Key.Key_Delete: "Delete", Qt.Key.Key_Space: "space", Qt.Key.Key_Plus: "plus", Qt.Key.Key_Minus: "minus", Qt.Key.Key_Left: "Left", Qt.Key.Key_Right: "Right", Qt.Key.Key_Up: "Up", Qt.Key.Key_Down: "Down"}
        if k in sp: ks = sp[k]
        elif Qt.Key.Key_F1 <= k <= Qt.Key.Key_F24: ks = f"F{k - Qt.Key.Key_F1 + 1}"
        else:
            tc = e.text()
            if tc and len(tc) == 1 and tc.isprintable() and "ctrl" not in mods and "alt" not in mods: self.setText(tc); e.accept(); return
            ks = chr(k).lower() if (Qt.Key.Key_A <= k <= Qt.Key.Key_Z or Qt.Key.Key_0 <= k <= Qt.Key.Key_9) else ""
        if ks: self.setText("+".join(mods + [ks]) if mods else ks)
        e.accept()

class GestureVisualPad(QWidget):
    def __init__(self, on_dir, parent=None):
        super().__init__(parent); self.on_dir, self.sel_dir, self.model = on_dir, "up", "MX Master 3S"; self.dir_values = {"up": "", "down": "", "left": "", "right": "", "click": ""}; self.setFixedSize(360, 252)
        self.zones = {"up": QRectF(125, 2, 110, 32), "down": QRectF(125, 218, 110, 32), "left": QRectF(4, 110, 102, 32), "right": QRectF(254, 110, 102, 32), "click": QRectF(132, 110, 96, 32)}
    def set_values(self, vals):
        for k in self.dir_values: self.dir_values[k] = vals.get(k, "") if isinstance(vals, dict) else ""
        self.update()
    def mousePressEvent(self, e):
        for d, r in self.zones.items():
            if r.contains(QPointF(e.position())): self.sel_dir = d; self.update(); self.on_dir(d); return
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); cx, cy = self.width() / 2.0, self.height() / 2.0
        mk = {"MX Master": "mx_master", "MX Master 2S": "mx_master_2s", "MX Master 3": "mx_master_3s", "MX Master 3S": "mx_master_3s", "MX Master 4": "mx_master_4"}.get(self.model, "mx_master_3s"); sp = os.path.join(APP_DIR, f"{mk}.svg")
        if os.path.exists(sp):
            rx_xml = ET.parse(sp).getroot()
            for el_x in list(rx_xml.iter()):
                for ch in list(el_x):
                    if any(k in ch.get("id", "") for k in ("thfwd", "thback", "thmb_gest", "modeswitch", "hotspot", "switch")): el_x.remove(ch)
                if "stroke" in el_x.attrib and el_x.get("stroke") != "none": el_x.set("stroke", "#00ffff"); el_x.set("stroke-width", str(float(el_x.get("stroke-width", "1.5")) * 1.9))
                if "style" in el_x.attrib: el_x.set("style", re.sub(r"stroke:[^;]+", "stroke:#00ffff", el_x.get("style")))
            rnd = QSvgRenderer(QByteArray(ET.tostring(rx_xml, encoding="utf-8"))); ds = rnd.defaultSize()
            if ds.width() > 0: sc = min(98.0 / ds.width(), 128.0 / ds.height()); rnd.render(p, QRectF(cx - ds.width()*sc/2, cy - ds.height()*sc/2, ds.width()*sc, ds.height()*sc))
        arrows = {"up": "↑", "down": "↓", "left": "←", "right": "→", "click": "●"}
        for d, r in self.zones.items():
            sel = (d == self.sel_dir); p.setPen(QPen(QColor("#C084FC" if sel else "#3A334F"), 1.6 if sel else 1.1)); p.setBrush(QBrush(QColor("#2D2142" if sel else "#121018"))); p.drawRoundedRect(r, 8, 8)
            val = self.dir_values.get(d) or "—"; val = val[:9] + "…" if len(val) > 10 else val; p.setPen(QColor("#FFFFFF" if sel else "#C8C1D6")); p.drawText(r, Qt.AlignmentFlag.AlignCenter, f"{arrows[d]} {val}")

class MouseVisualWidget(QWidget):
    def __init__(self, on_sel, parent=None):
        super().__init__(parent); self.on_sel, self.sel_slot, self.model = on_sel, "gesture_click", "MX Master 3S"; self.setMinimumSize(560, 440)
        self.anchors = json.load(open(ANCHORS_FILE, encoding="utf-8")) if os.path.exists(ANCHORS_FILE) else {}
        self.slots = {"forward": ("left", 68, "thfwd", 0.20, 0.47), "back": ("left", 118, "thback", 0.20, 0.54), "thumb_up": ("left", 188, "thumbwheel", 0.28, 0.48), "thumb_down": ("left", 238, "thumbwheel", 0.28, 0.50), "gesture_click": ("left", 315, "thmb_gest", 0.09, 0.59), "middle_click": ("right", 90, "scrollwheel", 0.61, 0.21), "mode_shift": ("right", 180, "modeswitch", 0.62, 0.39), "haptic_panel": ("bottom", 392, "haptic", 0.14, 0.68)}
        self.btns = {}
        for slot, (side, y, _, _, _) in self.slots.items():
            b = QPushButton(ACTION_LABELS[slot], self); b.setObjectName("HotspotBtn"); b.setFixedSize(b.sizeHint().width() + 24, 32); b.clicked.connect(lambda _, sl=slot: self.select_slot(sl)); self.btns[slot] = b
    def set_model(self, m): self.model = m; self.update()
    def select_slot(self, s):
        self.sel_slot = s
        for k, b in self.btns.items(): b.setProperty("selected", "true" if k == s else "false"); b.style().unpolish(b); b.style().polish(b)
        self.on_sel(s)
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); w, h = self.width(), self.height()
        mk = {"MX Master": "mx_master", "MX Master 2S": "mx_master_2s", "MX Master 3": "mx_master_3s", "MX Master 3S": "mx_master_3s", "MX Master 4": "mx_master_4"}.get(self.model, "mx_master_3s")
        sp = os.path.join(APP_DIR, f"{mk}.svg"); bw, bh = 240, 360; rx, ry, rw, rh = (w - bw) / 2.0, (h - bh) / 2.0, float(bw), float(bh)
        if os.path.exists(sp):
            rnd = QSvgRenderer(sp); ds = rnd.defaultSize()
            if ds.width() > 0 and ds.height() > 0: sc = min(bw / ds.width(), bh / ds.height()); rw, rh = ds.width() * sc, ds.height() * sc; rx, ry = (w - rw) / 2.0, (h - rh) / 2.0; rnd.render(p, QRectF(rx, ry, rw, rh))
        ma = self.anchors.get(mk, {})
        for slot, (side, y, a_key, fx, fy) in self.slots.items():
            b = self.btns[slot]; b.move(12 if side == "left" else w - b.width() - 12, y); ax, ay = ma.get(a_key, [fx, fy])
            if slot == "thumb_down": ay = min(0.95, ay + 0.035)
            tx, ty = rx + ax * rw, ry + ay * rh; sx = b.x() + b.width() if side == "left" else b.x(); sy = b.y() + b.height() / 2.0
            sel = (slot == self.sel_slot); p.setPen(QPen(QColor("#A855F7" if sel else "#3B354D"), 2.2 if sel else 1.4)); p.drawLine(QPointF(sx, sy), QPointF(tx, ty))

GESTURE_SHORTCUTS = [
    (tr("Benutzerdefiniert..."), ""),
    (tr("Orbit-Ring (Radial-Menü)"), "orbit_ring"),
    (tr("Mausrad-Modus (Freilauf / Raster)"), "smartshift_toggle"),
    (tr("Horizontal Scrollen Links (◀)"), "hscroll_left"),
    (tr("Horizontal Scrollen Rechts (▶)"), "hscroll_right"),
    (tr("Lautstärke Hoch"), "XF86AudioRaiseVolume"),
    (tr("Lautstärke Runter"), "XF86AudioLowerVolume"),
    (tr("Ton Stumm"), "XF86AudioMute"),
    ("Play / Pause", "XF86AudioPlay"),
    (tr("Vorheriger Track (Media Prev)"), "XF86AudioPrev"),
    (tr("Nächster Track (Media Next)"), "XF86AudioNext"),
    (tr("Mikrofon Stumm"), "mic_mute"),
    (tr("Helligkeit hoch"), "XF86MonBrightnessUp"),
    (tr("Helligkeit runter"), "XF86MonBrightnessDown"),
    (tr("Energieprofil umschalten"), "power_profile_cycle"),
    (tr("Fenster wechseln (Alt+Tab)"), "alt+tab"),
    (tr("Desktop links wechseln"), "ctrl+alt+left"),
    (tr("Desktop rechts wechseln"), "ctrl+alt+right"),
    (tr("Fenster maximieren"), "alt+F10"),
    (tr("Fenster minimieren"), "window_minimize"),
    (tr("Super / Startmenü"), "Super_L"),
    (tr("Kopieren (Strg+C)"), "ctrl+c"),
    (tr("Einfügen (Strg+V)"), "ctrl+v"),
    (tr("Ausschneiden (Strg+X)"), "ctrl+x"),
    (tr("Rückgängig (Strg+Z)"), "ctrl+z"),
    (tr("System-Updates öffnen"), "sys_updates"),
    (tr("System"), "sys_settings"),
    (tr("Computer sperren"), "system_lock"),
    (tr("Computer Standby"), "system_suspend"),
    (tr("Deaktiviert / Natives Verhalten"), "none"),
]

GESTURE_SHORTCUTS = (
    (tr("Benutzerdefiniert..."), ""),
    (tr("Orbit-Ring (Radial-Menü)"), "orbit_ring"),
    (tr("Mausrad-Modus (Freilauf / Raster)"), "smartshift_toggle"),
    (tr("Horizontal Scrollen Links (◀)"), "hscroll_left"),
    (tr("Horizontal Scrollen Rechts (▶)"), "hscroll_right"),
    (tr("Lautstärke Hoch"), "XF86AudioRaiseVolume"),
    (tr("Lautstärke Runter"), "XF86AudioLowerVolume"),
    (tr("Ton Stumm"), "XF86AudioMute"),
    ("Play / Pause", "XF86AudioPlay"),
    (tr("Vorheriger Track (Media Prev)"), "XF86AudioPrev"),
    (tr("Nächster Track (Media Next)"), "XF86AudioNext"),
    (tr("Mikrofon Stumm"), "mic_mute"),
    (tr("Helligkeit hoch"), "XF86MonBrightnessUp"),
    (tr("Helligkeit runter"), "XF86MonBrightnessDown"),
    (tr("Energieprofil umschalten"), "power_profile_cycle"),
    (tr("Fenster wechseln (Alt+Tab)"), "alt+tab"),
    (tr("Desktop links wechseln"), "ctrl+alt+left"),
    (tr("Desktop rechts wechseln"), "ctrl+alt+right"),
    (tr("Fenster maximieren"), "alt+F10"),
    (tr("Fenster minimieren"), "window_minimize"),
    (tr("Super / Startmenü"), "Super_L"),
    (tr("Kopieren (Strg+C)"), "ctrl+c"),
    (tr("Einfügen (Strg+V)"), "ctrl+v"),
    (tr("Ausschneiden (Strg+X)"), "ctrl+x"),
    (tr("Rückgängig (Strg+Z)"), "ctrl+z"),
    (tr("System-Updates öffnen"), "sys_updates"),
    (tr("System"), "sys_settings"),
    (tr("Computer sperren"), "system_lock"),
    (tr("Computer Standby"), "system_suspend"),
    (tr("Deaktiviert / Natives Verhalten"), "none"),
)

def _populate_action_combo(cb, items):
    cb.clear()
    lbl_map = {v: l for l, v in items if v}
    allowed = set(lbl_map.keys())
    cb.addItem(tr("Benutzerdefiniert..."), "")
    cats = (
        (tr("── Allgemein & Spezial ──"), ("gesture_mode", "orbit_ring", "smartshift_toggle", "hscroll_left", "hscroll_right", "none")),
        (tr("── Audio & Medien ──"), ("XF86AudioRaiseVolume", "XF86AudioLowerVolume", "XF86AudioMute", "XF86AudioPlay", "XF86AudioPrev", "XF86AudioNext", "mic_mute")),
        (tr("── System & Einstellungen ──"), ("XF86MonBrightnessUp", "XF86MonBrightnessDown", "power_profile_cycle", "sys_updates", "sys_display", "sys_network", "sys_bluetooth", "sys_sound", "sys_power", "sys_settings", "system_lock", "system_suspend")),
        (tr("── Fenster & Desktop ──"), ("ctrl+alt+left", "ctrl+alt+right", "alt+tab", "alt+F10", "window_minimize", "Super_L")),
        (tr("── Bearbeiten ──"), ("ctrl+c", "ctrl+v", "ctrl+x", "ctrl+z")),
    )
    used = set()
    for title, keys in cats:
        sub = tuple(k for k in keys if k in allowed)
        if not sub: continue
        cb.addItem(title, "__hdr__")
        it = cb.model().item(cb.count() - 1)
        if it: it.setEnabled(False)
        for k in sub:
            cb.addItem("   " + lbl_map[k], k); used.add(k)
    for l, v in items:
        if v and v not in used: cb.addItem(l, v)


