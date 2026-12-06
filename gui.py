import math
import time
import os, sys; APP_DIR = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, APP_DIR)
import haptic_mx4
#!/usr/bin/env python3
import i18n
from i18n import tr
import sys, os, re, json, copy, datetime, tempfile, subprocess, xml.etree.ElementTree as ET
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QGridLayout, QVBoxLayout, QLabel,
    QPushButton, QComboBox, QLineEdit, QCheckBox, QCheckBox, QMessageBox, QFrame, QStackedWidget, QListWidget,
    QSystemTrayIcon, QMenu, QInputDialog, QGraphicsOpacityEffect, QGraphicsDropShadowEffect, QSlider, QCheckBox, QFileDialog, QDialog
)
from PyQt6.QtCore import QEvent, QProcess, QObject, pyqtSignal, Qt, pyqtSignal, QPointF, QRect, QRectF, QByteArray, QTimer, QPropertyAnimation, QVariantAnimation, QEasingCurve, QEventLoop
from PyQt6.QtGui import QTransform, QCursor, QShortcut, QKeySequence, QPixmap, QIcon, QPainter, QColor, QPen, QBrush
from PyQt6.QtSvg import QSvgRenderer
from litio_daemon import ensure_config
from bolt_pair import run_bolt_pair
from bolt_scan import get_bolt_names
import threading

_orig_cb_show = QComboBox.showPopup
def _nongrab_cb_show(self):
    _orig_cb_show(self)
    pop = self.view().window() if self.view() else None
    if pop and pop is not self.window() and (pop.windowFlags() & Qt.WindowType.Popup):
        g = pop.geometry()
        pop.setWindowFlags((pop.windowFlags() & ~Qt.WindowType.Popup) | Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        pop.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        pop.setAttribute(Qt.WidgetAttribute.WA_X11DoNotAcceptFocus, True)
        self.view().setMouseTracking(True)
        self.view().setStyleSheet(
            "QListView, QAbstractItemView { background-color: #16131E; border: 1px solid #6D28D9; outline: 0; padding: 4px; selection-background-color: #7E22CE; selection-color: #FFFFFF; } "
            "QListView::item, QAbstractItemView::item { padding: 7px 10px; border-radius: 5px; color: #EDE8F5; border: 1px solid transparent; } "
            "QListView::item:selected, QListView::item:selected:active, QListView::item:selected:!active, QAbstractItemView::item:selected, QAbstractItemView::item:selected:!active { background-color: #6B21A8; border: 1px solid #C084FC; color: #FFFFFF; font-weight: 700; } "
            "QListView::item:hover, QAbstractItemView::item:hover { background-color: #9333EA; border: 1px solid #E9D5FF; color: #FFFFFF; font-weight: 700; }"
        )
        idx = self.view().model().index(self.currentIndex(), self.modelColumn(), self.rootModelIndex())
        if idx.isValid():
            self.view().setCurrentIndex(idx)
            self.view().selectionModel().select(idx, self.view().selectionModel().SelectionFlag.ClearAndSelect)
        pop.setGeometry(g); pop.show()
        app = QApplication.instance()
        if app and not getattr(self, "_ng_flt", None):
            class _NgFlt(QObject):
                def eventFilter(ef_self, obj, ev):
                    if pop.isVisible() and ev.type() == ev.Type.MouseButtonPress:
                        gp = ev.globalPosition().toPoint()
                        if not pop.geometry().contains(gp) and not QRect(self.mapToGlobal(self.rect().topLeft()), self.size()).contains(gp):
                            self.hidePopup()
                    return False
            self._ng_flt = _NgFlt(pop); app.installEventFilter(self._ng_flt)
QComboBox.showPopup = _nongrab_cb_show

_orig_menu_exec = QMenu.exec
def _nongrab_menu_exec(self, *args, **kwargs):
    if not self.parent():
        return _orig_menu_exec(self, *args, **kwargs)
    pos = args[0] if args else QCursor.pos()
    chosen = [None]
    loop = QEventLoop(self)
    self.setWindowFlags((self.windowFlags() & ~Qt.WindowType.Popup) | Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
    self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
    self.setAttribute(Qt.WidgetAttribute.WA_X11DoNotAcceptFocus, True)
    self.setStyleSheet(
        "QMenu { background-color: #16131E; border: 1px solid #6D28D9; border-radius: 8px; padding: 5px; color: #EDE8F5; } "
        "QMenu::item { padding: 7px 14px; border-radius: 5px; color: #EDE8F5; } "
        "QMenu::item:selected, QMenu::item:hover { background-color: #9333EA; color: #FFFFFF; font-weight: 700; } "
        "QMenu::separator { height: 1px; background: #2E293D; margin: 4px 8px; }"
    )
    def _on_trig(act):
        chosen[0] = act
        self.hide()
        if loop.isRunning():
            loop.quit()
    self.triggered.connect(_on_trig)
    self.adjustSize()
    self.move(pos)
    self.show()
    self.raise_()
    app = QApplication.instance()
    class _MenuNgFlt(QObject):
        def eventFilter(ef_self, obj, ev):
            if self.isVisible() and ev.type() == ev.Type.MouseButtonPress:
                gp = ev.globalPosition().toPoint()
                if not self.geometry().contains(gp):
                    self.hide()
                    if loop.isRunning():
                        loop.quit()
            return False
    flt = _MenuNgFlt(self)
    if app:
        app.installEventFilter(flt)
    try:
        loop.exec()
    finally:
        if app:
            app.removeEventFilter(flt)
        try:
            self.triggered.disconnect(_on_trig)
        except Exception:
            pass
    return chosen[0]
QMenu.exec = _nongrab_menu_exec

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_DIR = os.path.expanduser("~/.config/litio-optionless")
PROFILES_FILE = os.path.join(CONFIG_DIR, "profiles.json")
DEVICES_FILE = os.path.join(APP_DIR, "devices.json")
ANCHORS_FILE = os.path.join(APP_DIR, "callout_anchors.json")
MODEL_ORDER = ["MX Master", "MX Master 2S", "MX Master 3", "MX Master 3S", "MX Master 4"]
ACTION_LABELS = {"gesture_click": tr("Daumen-Gestentaste"), "back": tr("Zurück-Taste"), "forward": tr("Vorwärts-Taste"), "thumb_up": tr("Daumenrad Hoch"), "thumb_down": tr("Daumenrad Runter"), "middle_click": tr("Scrollrad-Klick"), "mode_shift": tr("Modus-Taste"), "haptic_panel": tr("Haptik-Panel")}
PRESET_SHORTCUTS = [(tr("Benutzerdefiniert..."), ""), (tr("Gestentaste (4 Maus-Richtungen)"), "gesture_mode"), (tr("Orbit-Ring (Radial-Menü)"), "orbit_ring"), (tr("Mausrad-Modus (Freilauf / Raster)"), "smartshift_toggle"), (tr("Horizontal Scrollen Links (◀)"), "hscroll_left"), (tr("Horizontal Scrollen Rechts (▶)"), "hscroll_right"), (tr("Lautstärke Hoch"), "XF86AudioRaiseVolume"), (tr("Lautstärke Runter"), "XF86AudioLowerVolume"), (tr("Ton Stumm"), "XF86AudioMute"), ("Play / Pause", "XF86AudioPlay"), (tr("Vorheriger Track (Media Prev)"), "XF86AudioPrev"), (tr("Nächster Track (Media Next)"), "XF86AudioNext"), (tr("Fenster wechseln (Alt+Tab)"), "alt+tab"), (tr("Desktop links wechseln"), "ctrl+alt+left"), (tr("Desktop rechts wechseln"), "ctrl+alt+right"), (tr("Helligkeit hoch"), "XF86MonBrightnessUp"), (tr("Helligkeit runter"), "XF86MonBrightnessDown"), (tr("Kopieren (Strg+C)"), "ctrl+c"), (tr("Einfügen (Strg+V)"), "ctrl+v"), (tr("Ausschneiden (Strg+X)"), "ctrl+x"), (tr("Rückgängig (Strg+Z)"), "ctrl+z"), (tr("Fenster maximieren"), "alt+F10"), (tr("Fenster minimieren"), "window_minimize"), (tr("Super / Startmenü"), "Super_L"), (tr("Computer sperren"), "system_lock"), (tr("Computer Standby"), "system_suspend"), (tr("Mikrofon"), "mic_mute"), (tr("Energieprofil umschalten (Rad)"), "power_profile_cycle"), (tr("System-Updates öffnen"), "sys_updates"), (tr("Bildschirmeinstellungen (Rad)"), "sys_display"), (tr("Netzwerkeinstellungen"), "sys_network"), (tr("Bluetooth-Einstellungen"), "sys_bluetooth"), (tr("Sound-Panel öffnen"), "sys_sound"), (tr("Media (Play/Pause & Spulen)"), "sys_media"), (tr("Track Vor/Zurück (Rast-Rad)"), "sys_track_skip"), (tr("Orbit anheften (Pin & Verschieben)"), "orbit_pin"), (tr("Energieoptionen öffnen"), "sys_power"), (tr("System"), "sys_settings"), (tr("Terminal öffnen"), "sys_terminal"), (tr("Global übernehmen (Standard)"), ""), (tr("Deaktiviert / Natives Verhalten"), "none")]
BUBBLE_SPECIAL_LABELS = {
    "sys_sound": tr("Audio"),
    "sys_media": tr("Media (Play/Pause & Spulen)"),
    "sys_track_skip": tr("Track Vor/Zurück (Rast-Rad)"),
    "orbit_pin": tr("Orbit anheften (Pin & Verschieben)"),
    "mic_mute": tr("Mikrofon"),
    "sys_display": tr("Bildschirmhelligkeit"),
    "power_profile_cycle": tr("Energieprofil umschalten"),
}
SUB_PRESET_SHORTCUTS = [(BUBBLE_SPECIAL_LABELS[p[1]], p[1]) if p[1] in BUBBLE_SPECIAL_LABELS else p for p in PRESET_SHORTCUTS if p[1] not in ("gesture_mode", "orbit_ring", "smartshift_toggle", "XF86MonBrightnessUp", "XF86MonBrightnessDown", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "hscroll_left", "hscroll_right", "none")]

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
QPushButton#AccentBtn { background-color: #9333EA; color: #FFFFFF; font-weight: 700; padding: 10px 18px; border-radius: 8px; border: 1px solid #A855F7; }
QPushButton#AccentBtn:hover { background-color: #A855F7; }
QPushButton#SecondaryBtn { background-color: #252133; color: #E8E3F2; font-weight: 600; padding: 9px 14px; border-radius: 8px; border: 1px solid #3A334F; }
QPushButton#SecondaryBtn:hover { background-color: #322C45; }
QPushButton#HotspotBtn { background-color: #1C1926; color: #EDE8F5; border: 1.5px solid #9333EA; border-radius: 14px; padding: 5px 13px; font-size: 12px; font-weight: 600; }
QPushButton#HotspotBtn:hover, QPushButton#HotspotBtn[selected="true"] { background-color: rgba(168, 85, 247, 58); color: #FFFFFF; border: 1.5px solid #C084FC; font-weight: 700; }
QComboBox, QLineEdit { background-color: #121018; border: 1px solid #342E47; border-radius: 7px; padding: 7px 11px; color: #F3F0F8; }
QComboBox:focus, QLineEdit:focus { border: 1.5px solid #A855F7; }
QComboBox QAbstractItemView { background-color: #16131E; border: 1px solid #4C3F6E; selection-background-color: #9333EA; selection-color: #FFFFFF; outline: 0; padding: 4px; }
QComboBox QAbstractItemView::item { padding: 7px 10px; border-radius: 5px; color: #EDE8F5; }
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected { background-color: #9333EA; color: #FFFFFF; font-weight: 700; }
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
    res, seen = [], {}
    has_bolt_usb = "046d:c548" in raw_usb.lower()
    bolt_l = [b.lower() for b in get_bolt_names()] if has_bolt_usb else []
    try: inp_low = open("/proc/bus/input/devices", encoding="utf-8", errors="ignore").read().lower()
    except Exception: inp_low = ""
    bt_low = raw_bt.lower()
    up_blks = [b for b in raw_up.split("Device:") if "mouse" in b.lower() or "mx master" in b.lower() or "hidpp" in b.lower()]
    def _pct_for(m_low, idx):
        matches = [b for b in up_blks if m_low in b.lower() and "percentage:" in b.lower()]
        if matches:
            blk = matches[min(idx, len(matches)-1)]
            mm = re.search(r"percentage:\s*(\d+)%", blk)
            if mm: return int(mm.group(1))
        return 80
    for m in MODEL_ORDER:
        if m not in devices_dict: continue
        ml = m.lower(); pat = rf"{re.escape(ml)}(?!\s*(?:2s|3s|3|4|for)|s)"
        bt_lines = [ln for ln in bt_low.splitlines() if re.search(pat, ln)]
        bslots = [b["slot"] for b in getattr(haptic_mx4, "get_active_bolt_slots", lambda: [])() if re.search(pat, b.get("name", "").lower())] if has_bolt_usb else []
        if not bslots and has_bolt_usb and not bt_lines and (re.search(pat, inp_low) or any(re.search(pat, b.lower()) for b in up_blks)):
            bslots = [1]
        for i, sl_nr in enumerate(bslots):
            idx = seen.get(m, 0); seen[m] = idx + 1
            res.append({"uid": f"{m}|bolt:{sl_nr}", "name": m, "conn": f"Bolt #{sl_nr}", "battery": _pct_for(ml, idx), "bolt_slot": sl_nr})
        for i, bln in enumerate(bt_lines):
            idx = seen.get(m, 0); seen[m] = idx + 1
            mac_m = re.search(r"([0-9a-f]{2}(?::[0-9a-f]{2}){5})", bln)
            full_mac = mac_m.group(1).upper() if mac_m else ""
            tag = full_mac[-5:] if full_mac else f"#{i+1}"
            res.append({"uid": f"{m}|bt:{tag}", "name": m, "conn": f"Bluetooth ({tag})" if len(bt_lines) > 1 else "Bluetooth", "battery": _pct_for(ml, idx), "bt_mac": full_mac})
    cnts = {}
    for d in res: cnts[d["name"]] = cnts.get(d["name"], 0) + 1
    ord_i = {}
    for d in res:
        if cnts[d["name"]] > 1:
            ord_i[d["name"]] = ord_i.get(d["name"], 0) + 1
            d["tag"] = f"#{ord_i[d['name']]} · {d['conn']}"
    now_t = time.monotonic(); gc = globals().setdefault("_MICE_GRACE", {})
    for d in res: gc[d["uid"]] = (now_t, dict(d))
    live = {d["uid"] for d in res}
    for u, (ts, prev_d) in list(gc.items()):
        if u not in live and (now_t - ts) < 12.0: res.append(dict(prev_d))
        elif (now_t - ts) >= 12.0: gc.pop(u, None)
    return res

class DeviceStatusPill(QFrame):
    def __init__(self, conn="Bolt / USB", battery=85, parent=None, on_bolt_click=None, on_bt_click=None):
        super().__init__(parent)
        self.setObjectName("StatusPill"); self.setFixedSize(96, 34); self.conn, self.battery, self.on_bolt_click, self.on_bt_click = conn, battery, on_bolt_click, on_bt_click
        self._sync_bolt_hint()
    def _sync_bolt_hint(self):
        is_bolt = "bolt" in self.conn.lower() and callable(self.on_bolt_click)
        is_bt = "bluetooth" in self.conn.lower() and callable(self.on_bt_click)
        self.setCursor(Qt.CursorShape.PointingHandCursor if (is_bolt or is_bt) else Qt.CursorShape.ArrowCursor)
        self.setToolTip(tr("🔌 Klicken für Logi Bolt Empfänger-Details & belegte Ports") if is_bolt else (tr("🔵 Klicken für Bluetooth-Inspektor & Live-Funktionstest") if is_bt else self.conn))
    def set_status(self, conn, battery): self.conn, self.battery = conn, battery; self._sync_bolt_hint(); self.update()
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            if "bolt" in self.conn.lower() and callable(self.on_bolt_click): self.on_bolt_click(); e.accept(); return
            if "bluetooth" in self.conn.lower() and callable(self.on_bt_click): self.on_bt_click(); e.accept(); return
        super().mousePressEvent(e)
    def paintEvent(self, e):
        super().paintEvent(e); p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        is_bt = "bluetooth" in self.conn.lower(); p.setPen(QPen(QColor("#818CF8" if is_bt else "#A3B83B"), 1.8))
        if is_bt:
            p.drawLine(22, 9, 22, 25); p.drawLine(22, 9, 28, 14); p.drawLine(28, 14, 17, 21); p.drawLine(22, 25, 28, 20); p.drawLine(28, 20, 17, 13)
        else:
            p.drawRoundedRect(16, 11, 14, 12, 3, 3); p.drawLine(20, 17, 26, 17); p.drawLine(23, 14, 23, 20)
        p.setPen(QPen(QColor("#2A2538"), 1)); p.drawLine(44, 7, 44, 27)
        is_inact = (self.conn == "Inaktiv"); pct_v = 50 if is_inact else self.battery; col = QColor("#6E6582") if is_inact else (QColor("#249E57") if pct_v > 45 else (QColor("#B89B28") if pct_v > 20 else QColor("#B83B3B")))
        p.setPen(QPen(col, 1.6)); p.setBrush(Qt.BrushStyle.NoBrush); p.drawRoundedRect(54, 11, 24, 12, 2, 2)
        p.setBrush(QBrush(col)); p.setPen(Qt.PenStyle.NoPen); p.drawRect(79, 14, 2, 6)
        p.drawRect(56, 13, max(2, int(20 * min(100, max(0, pct_v)) / 100.0)), 8)

class DevicePickerCard(QWidget):
    def __init__(self, dev_info, on_pick, parent=None, alias="", on_rename=None, on_bolt_click=None, on_bt_click=None):
        super().__init__(parent)
        self.dev, self.on_pick, self.on_rename, self._scale = dev_info, on_pick, on_rename, 1.0
        self.setFixedSize(260, 340); self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tr("Klicken zum Konfigurieren · Rechtsklick für eigenen Gerätenamen"))
        self.anim = QVariantAnimation(self); self.anim.setDuration(180); self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.valueChanged.connect(lambda v: (setattr(self, "_scale", float(v)), self.update()))
        vl = QVBoxLayout(self); vl.setContentsMargins(12, 218, 12, 10); vl.setSpacing(4); vl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = alias if alias else dev_info["name"]
        lbl = QLabel(title); lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #F3F0F8; background: transparent;"); lbl.setAlignment(Qt.AlignmentFlag.AlignCenter); vl.addWidget(lbl)
        sub_t = dev_info.get("tag", "") if not alias else f"{dev_info['name']} · {dev_info.get('conn', '')}"
        if sub_t:
            tl = QLabel(sub_t); tl.setStyleSheet("font-size: 11px; font-weight: 600; color: #C084FC; background: transparent;"); tl.setAlignment(Qt.AlignmentFlag.AlignCenter); vl.addWidget(tl)
        row = QHBoxLayout(); row.addStretch(); row.addWidget(DeviceStatusPill(dev_info["conn"], dev_info["battery"], on_bolt_click=(lambda d=dev_info: on_bolt_click(d)) if callable(on_bolt_click) else None, on_bt_click=(lambda d=dev_info: on_bt_click(d)) if callable(on_bt_click) else None)); row.addStretch(); vl.addLayout(row)
    def enterEvent(self, e): self.anim.stop(); self.anim.setStartValue(self._scale); self.anim.setEndValue(1.08); self.anim.start()
    def leaveEvent(self, e): self.anim.stop(); self.anim.setStartValue(self._scale); self.anim.setEndValue(1.0); self.anim.start()
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton and self.on_rename: self.on_rename(self.dev); return
        self.on_pick(self.dev, False)
    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton: self.on_pick(self.dev, True)
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        mk = {"MX Master": "mx_master", "MX Master 2S": "mx_master_2s", "MX Master 3": "mx_master_3s", "MX Master 3S": "mx_master_3s", "MX Master 4": "mx_master_4"}.get(self.dev["name"], "mx_master_3s")
        sp = os.path.join(APP_DIR, f"{mk}.svg"); bw, bh = 135 * self._scale, 195 * self._scale; rx, ry = (self.width() - bw) / 2.0, 18 + (195 - bh) / 2.0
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
    def set_model(self, m):
        self.model = m
        if "haptic_panel" in self.btns: self.btns["haptic_panel"].setVisible(m == "MX Master 4")
        if m != "MX Master 4" and self.sel_slot == "haptic_panel": self.sel_slot = "gesture_click"
        self.update()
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
            if slot == "haptic_panel" and self.model != "MX Master 4": continue
            b = self.btns[slot]; b.move(12 if side == "left" else w - b.width() - 12, y); ax, ay = ma.get(a_key, [fx, fy])
            if slot == "thumb_down": ay = min(0.95, ay + 0.035)
            tx, ty = rx + ax * rw, ry + ay * rh; sx = b.x() + b.width() if side == "left" else b.x(); sy = b.y() + b.height() / 2.0
            sel = (slot == self.sel_slot); p.setPen(QPen(QColor("#A855F7" if sel else "#3B354D"), 2.2 if sel else 1.4)); p.drawLine(QPointF(sx, sy), QPointF(tx, ty))

SLOT_SHORTCUTS = (
    (tr("Benutzerdefiniert..."), ""),
    (tr("Gestentaste (4 Maus-Richtungen)"), "gesture_mode"),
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
    (tr("System"), "sys_settings"), (tr("Terminal öffnen"), "sys_terminal"),
    (tr("Computer sperren"), "system_lock"),
    (tr("Computer Standby"), "system_suspend"),
    (tr("Global übernehmen (Standard)"), ""),
    (tr("Deaktiviert / Natives Verhalten"), "none"),
)
GESTURE_SHORTCUTS = tuple((l, v) for l, v in SLOT_SHORTCUTS if v not in ("gesture_mode", "orbit_ring") and "Global übernehmen" not in l)

_DROP_PROCS = []
def _run_color_proc(args, cb):
    p = QProcess(); _DROP_PROCS.append(p)
    def _done(*_a):
        out = bytes(p.readAllStandardOutput()).decode("utf-8", "ignore").strip()
        _DROP_PROCS.remove(p) if p in _DROP_PROCS else None; p.deleteLater()
        m = re.search(r"#([0-9A-Fa-f]{6,8})", out)
        if m: cb("#" + m.group(1).upper())
    p.finished.connect(_done); p.start(args[0], args[1:])

def _pick_screen_color(cb, host=None):
    code = "import time,gi;gi.require_version('Gtk','3.0');from gi.repository import Gtk,Gdk;Gtk.init([]);from Xlib import X,display,cursorfont;time.sleep(0.2);d=display.Display();r=d.screen().root;c=d.create_font_cursor(cursorfont.XC_crosshair);[r.grab_pointer(True,X.ButtonPressMask,X.GrabModeAsync,X.GrabModeAsync,X.NONE,c,X.CurrentTime)==X.GrabSuccess and None for _ in [1]];d.sync();ev=next(e for e in iter(d.next_event,None) if e.type==X.ButtonPress);r.ungrab_pointer(X.CurrentTime);d.sync();pb=Gdk.pixbuf_get_from_window(Gdk.get_default_root_window(),int(ev.root_x),int(ev.root_y),1,1) if ev.detail==1 else None;px=pb.get_pixels() if pb else None;print(f'#{px[0]:02X}{px[1]:02X}{px[2]:02X}' if px else '')"
    _run_color_proc([sys.executable if __import__("importlib.util").util.find_spec("gi") else "/usr/bin/python3", "-c", code], cb)

def _populate_action_combo(cb, items, is_bubble=False):
    cb.clear()
    lbl_map = {v: l for l, v in items if v}
    allowed = set(lbl_map.keys())
    cb.addItem(tr("Benutzerdefiniert..."), "")
    cats = ((
        (tr("── LiTiO Spezial ──"), ("sys_sound", "sys_media", "sys_track_skip", "orbit_pin", "mic_mute", "sys_display", "power_profile_cycle")),
        (tr("── Audio & Medien ──"), ("XF86AudioMute", "XF86AudioPlay", "XF86AudioPrev", "XF86AudioNext")),
        (tr("── System & Einstellungen ──"), ("sys_updates", "sys_network", "sys_bluetooth", "sys_power", "sys_settings", "sys_terminal", "system_lock", "system_suspend")),
    ) if is_bubble else (
        (tr("── Allgemein & Spezial ──"), ("gesture_mode", "orbit_ring", "smartshift_toggle", "hscroll_left", "hscroll_right", "none")),
        (tr("── Audio & Medien ──"), ("XF86AudioRaiseVolume", "XF86AudioLowerVolume", "XF86AudioMute", "XF86AudioPlay", "XF86AudioPrev", "XF86AudioNext", "mic_mute")),
        (tr("── System & Einstellungen ──"), ("XF86MonBrightnessUp", "XF86MonBrightnessDown", "power_profile_cycle", "sys_updates", "sys_display", "sys_network", "sys_bluetooth", "sys_sound", "sys_power", "sys_settings", "sys_terminal", "system_lock", "system_suspend")),
    )) + (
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

def ensure_daemon_running():
    try:
        out = subprocess.check_output(["pgrep", "-f", "litio_daemon.py"], default=True).strip()
        if out: return
    except Exception: pass
    subprocess.Popen(["setsid", sys.executable, "-u", os.path.join(APP_DIR, "litio_daemon.py")], stdout=open((lambda d: (os.makedirs(d, mode=0o700, exist_ok=True), os.path.join(d, "litio.log"))[1])(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir(), f"litio-{os.getuid()}")), "a"), stderr=subprocess.STDOUT)

class LitioOptionlessWindow(QMainWindow):
    bolt_msg = pyqtSignal(str)
    def __init__(self):
        super().__init__(); ensure_daemon_running()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window); self.setWindowTitle("LiTiO"); self.setWindowIcon(QIcon(os.path.join(APP_DIR, "litio-icon.svg"))); self.setFixedSize(1080, 734)
        self.devices = json.load(open(DEVICES_FILE, encoding="utf-8")) if os.path.exists(DEVICES_FILE) else {"MX Master 3S": {"logid_name": "MX Master 3S", "cids": {"gesture": "0xc3", "back": "0x53", "forward": "0x56", "middle": "0x52", "mode_shift": "0xd7"}}}
        os.makedirs(CONFIG_DIR, exist_ok=True); ensure_config()
        self.config = json.load(open(PROFILES_FILE, encoding="utf-8")) if os.path.exists(PROFILES_FILE) else {"language": "de", "profiles": {"Global (Standard)": {"buttons": {}}}}
        self.connected = query_connected_mice(self.devices); self.active_dev = next(iter(self.connected), {"name": "MX Master", "conn": tr("Keine"), "battery": 0}); self.current_profile, self.current_slot = "Global (Standard)", "gesture_click"
        if subprocess.run(["pgrep", "-f", "[l]ogimx_daemon.py"], stdout=subprocess.DEVNULL).returncode != 0:
            QTimer.singleShot(450, ensure_daemon_running)
        shell = QWidget(); shell.setStyleSheet("background-color: #120F1A;")
        sh_vl = QVBoxLayout(shell); sh_vl.setContentsMargins(0, 0, 0, 0); sh_vl.setSpacing(0)
        tbar = QFrame(); tbar.setFixedHeight(34); tbar.setStyleSheet("QFrame { background-color: #0E0B14; border-bottom: 1px solid #241F31; }")
        tbl = QHBoxLayout(tbar); tbl.setContentsMargins(14, 0, 8, 0); tbl.setSpacing(8)
        ico_l = QLabel(); ico_l.setPixmap(QIcon(os.path.join(APP_DIR, "litio-icon.svg")).pixmap(18, 18)); ico_l.setStyleSheet("background: transparent; border: none;"); tbl.addWidget(ico_l)
        ttl_l = QLabel("LiTiO"); ttl_l.setStyleSheet("color: #9C94AD; font-size: 12px; font-weight: 700; background: transparent; border: none;"); tbl.addWidget(ttl_l); tbl.addStretch()
        b_min = QPushButton("—"); b_min.setFixedSize(30, 26); b_min.setStyleSheet("QPushButton { background: transparent; color: #9C94AD; border: none; border-radius: 6px; font-weight: 700; } QPushButton:hover { background: #241F31; color: #F3F0F8; }"); b_min.clicked.connect(self.showMinimized); tbl.addWidget(b_min)
        b_cls = QPushButton("✕"); b_cls.setFixedSize(30, 26); b_cls.setStyleSheet("QPushButton { background: transparent; color: #9C94AD; border: none; border-radius: 6px; font-weight: 700; } QPushButton:hover { background: #991B1B; color: #FFFFFF; }"); b_cls.clicked.connect(self.close); tbl.addWidget(b_cls)
        drag = {"pos": None}
        tbar.mousePressEvent = lambda ev, d=drag: d.update(pos=ev.globalPosition().toPoint() - self.frameGeometry().topLeft()) if ev.button() == Qt.MouseButton.LeftButton else None
        tbar.mouseMoveEvent = lambda ev, d=drag: self.move(ev.globalPosition().toPoint() - d["pos"]) if d["pos"] and (ev.buttons() & Qt.MouseButton.LeftButton) else None
        tbar.mouseReleaseEvent = lambda ev, d=drag: d.update(pos=None)
        sh_vl.addWidget(tbar)
        self._esc_sc = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self._esc_sc.activated.connect(self._handle_esc_overlay)
        self.root_stack = QStackedWidget(); sh_vl.addWidget(self.root_stack, 1); self.setCentralWidget(shell)
        self.root_stack.addWidget(self.build_picker_screen()); self.root_stack.addWidget(self.build_config_screen()); self.setup_tray()
        self.open_device(next(iter(self.connected))) if len(self.connected) == 1 else self.root_stack.setCurrentIndex(0)
    def _make_lang_box(self):
        cb = QComboBox(); cb.setToolTip("Sprache / Language / Idioma / Langue / Lingvo")
        for lc, ln in i18n.LANGUAGES: cb.addItem(ln, lc)
        cb.setCurrentIndex(max(0, cb.findData(i18n.get_lang())))
        def _chg(idx):
            lc = cb.itemData(idx); i18n.set_lang(lc); self.config["language"] = lc
            json.dump(self.config, open(PROFILES_FILE, "w", encoding="utf-8"), indent=2)
            os.execv(sys.executable, [sys.executable] + sys.argv)
        cb.currentIndexChanged.connect(_chg); return cb

    def build_picker_screen(self):
        w = QWidget(); vl = QVBoxLayout(w); vl.setContentsMargins(24, 26, 24, 24)
        hdr = QLabel("LiTiOptionless"); hdr.setStyleSheet("font-size: 22px; font-weight: 800; color: #C084FC;"); hdr.setAlignment(Qt.AlignmentFlag.AlignCenter); vl.addWidget(hdr)
        sub = QLabel(tr("Wähle ein verbundenes Gerät zur Konfiguration")); sub.setStyleSheet("color: #9C94AD; margin-bottom: 8px;"); sub.setAlignment(Qt.AlignmentFlag.AlignCenter); vl.addWidget(sub)
        self.carousel_stage = QWidget(); self.carousel_stage.setFixedSize(1032, 380)
        self.btn_prev = QPushButton("◀", self.carousel_stage); self.btn_prev.setObjectName("SecondaryBtn"); self.btn_prev.setFixedSize(42, 64); self.btn_prev.move(8, 158)
        self.btn_next = QPushButton("▶", self.carousel_stage); self.btn_next.setObjectName("SecondaryBtn"); self.btn_next.setFixedSize(42, 64); self.btn_next.move(982, 158)
        self.btn_prev.clicked.connect(lambda: self._shift_carousel(-1)); self.btn_next.clicked.connect(lambda: self._shift_carousel(1))
        self.carousel_offset = 0; self.scroll_pos = 0.0; self.scroll_target = 0.0; self.scroll_vel = 0.0; self.sel_idx = 0; self.card_widgets = {}; self._card_anims = []
        self._car_tm = QTimer(self); self._car_tm.timeout.connect(self._tick_carousel)
        self.carousel_stage.wheelEvent = lambda ev: self._shift_carousel(-1 if ev.angleDelta().y() > 0 else 1)
        vl.addStretch(); vl.addWidget(self.carousel_stage, 0, Qt.AlignmentFlag.AlignCenter); vl.addStretch()
        self._refresh_picker_cards(animate=False)
        self.scan_timer = QTimer(self); self.scan_timer.timeout.connect(self._poll_devices); self.scan_timer.start(1800)
        foot = QHBoxLayout(); foot.addStretch(); ab = QPushButton(tr("+ Gerät hinzufügen")); ab.setObjectName("SecondaryBtn"); ab.clicked.connect(self.open_add_device_overlay); foot.addWidget(ab); foot.addSpacing(10)
        self.sim_cb = QCheckBox(tr("🧪 Demo-Modus/Profile anlegen")); self.sim_cb.setStyleSheet("color: #B4A8C8; font-weight: 600;"); self.sim_cb.toggled.connect(lambda _: self._refresh_picker_cards(animate=False)); foot.addWidget(self.sim_cb); foot.addSpacing(10)
        self.inact_cb = QCheckBox(tr("👻 Inaktive Profile einblenden")); self.inact_cb.setChecked(bool(self.config.get("show_inactive_profiles", False))); self.inact_cb.setStyleSheet("color: #B4A8C8; font-weight: 600;"); self.inact_cb.toggled.connect(lambda v: (self.config.update({"show_inactive_profiles": bool(v)}), self._save_cfg(), self._refresh_picker_cards(animate=False))); foot.addWidget(self.inact_cb); foot.addSpacing(10)
        if self.inact_cb.isChecked(): QTimer.singleShot(0, lambda: self._refresh_picker_cards(animate=False))
        foot.addWidget(self._make_lang_box()); foot.addSpacing(10)
        self.dongle_dock = QHBoxLayout(); self.dongle_dock.setSpacing(6); foot.addLayout(self.dongle_dock)
        foot.addStretch(); vl.addLayout(foot)
        QTimer.singleShot(0, self._refresh_dongle_dock)
        key_box = QFrame(w); key_box.setGeometry(736, 18, 320, 98)
        key_box.setStyleSheet("QFrame { background-color: #1A1724; border: 1px solid #3B3352; border-radius: 10px; }")
        for idx_k, ln in enumerate((tr("← / →   Auswählen"), tr("Enter / Doppelklick   Öffnen"), tr("Shift+F10 / M / Rechtsklick   Optionen"))):
            lb = QLabel(ln, key_box); lb.setTextFormat(Qt.TextFormat.PlainText)
            lb.setStyleSheet("color: #E2D9F3; font-size: 12px; font-weight: 600; background: transparent; border: none; padding: 0px;")
            lb.setGeometry(14, 10 + idx_k * 26, 294, 22)
        key_box.raise_(); return w
    def _handle_esc_overlay(self):
        if True:
            ovs = [w for w in self.findChildren(QFrame, "SubOv") if w.isVisible()]
            if ovs:
                top_ov = ovs[-1]
                if hasattr(top_ov, "_on_esc"): top_ov._on_esc()
                else: top_ov.deleteLater()
                return

    def _mk_live_canvas(self, m_name, bt_mac="", parent=None, bolt_slot=0):
        class _BtLiveCanvas(QWidget):
            def __init__(self, m_name, bt_mac="", parent=None, bolt_slot=0):
                super().__init__(parent); self.setFixedSize(290, 330); self.setMinimumSize(290, 330); self.m_name = m_name; self.bt_mac = (bt_mac or "").lower().replace(":", ""); self.bolt_slot = int(bolt_slot or 0)
                self.active_ids = {}; self.scroll_off = 0.0; self.scroll_vel = 0.0; self.thumb_dir = 0.0; self.raw_vx = 0.0; self.raw_vy = 0.0; self.vel_x = 0.0; self.vel_y = 0.0; self.acc_x = 0.0; self.acc_y = 0.0; self._stop_ev = False
                self._cache_key = None; self._base_pix = None; self._sh_pix = None
                self.tm = QTimer(self); self.tm.timeout.connect(self._tick); self.tm.start(16)
                threading.Thread(target=self._evdev_loop, daemon=True).start(); threading.Thread(target=self._hidraw_bt_loop, daemon=True).start()
            def cleanup(self): self._stop_ev = True; self.tm.stop()
            def _evdev_loop(self):
                try:
                    import evdev, select
                    devs = []
                    for p_ev in evdev.list_devices():
                        try:
                            d = evdev.InputDevice(p_ev)
                            u = (getattr(d, "uniq", "") or "").lower().replace(":", "")
                            nm = (d.name or "").lower()
                            b_ok = (self.bolt_slot > 0 and any(k in nm for k in ("logitech", "bolt", "mx master", "litio", "logiops")))
                            if (self.bt_mac and u[:10] == self.bt_mac[:10]) or b_ok or (not self.bolt_slot and any(k in nm for k in ("litio", "logiops", "mx master"))): devs.append(d)
                            else: d.close()
                        except Exception: pass
                    if not devs: return
                    bmap = {evdev.ecodes.BTN_LEFT: "mbleft", evdev.ecodes.BTN_RIGHT: "mbright", evdev.ecodes.BTN_MIDDLE: "scrollwheel", evdev.ecodes.KEY_F16: "scrollwheel", evdev.ecodes.BTN_SIDE: "thback", evdev.ecodes.BTN_BACK: "thback", evdev.ecodes.KEY_F14: "thback", evdev.ecodes.BTN_EXTRA: "thfwd", evdev.ecodes.BTN_FORWARD: "thfwd", evdev.ecodes.KEY_F15: "thfwd", evdev.ecodes.KEY_F13: "thmb_gest", evdev.ecodes.KEY_F19: "modeswitch", evdev.ecodes.KEY_F20: "haptic"}
                    while not self._stop_ev:
                        r, _, _ = select.select(devs, [], [], 0.15)
                        for d in r:
                            try:
                                for ev in d.read():
                                    if ev.type == evdev.ecodes.EV_KEY:
                                        if ev.code in bmap: self.active_ids[bmap[ev.code]] = time.monotonic() + (3.0 if ev.value else 0.25)
                                        elif ev.code in (evdev.ecodes.KEY_F17, evdev.ecodes.KEY_F18):
                                            self.active_ids["thumbwheel"] = time.monotonic() + 0.4; self.thumb_dir = 1.0 if ev.code == evdev.ecodes.KEY_F17 else -1.0
                                    elif ev.type == evdev.ecodes.EV_REL:
                                        if ev.code == evdev.ecodes.REL_X: self.raw_vx = max(-60.0, min(60.0, self.raw_vx - ev.value * 0.42))
                                        elif ev.code == evdev.ecodes.REL_Y: self.raw_vy = max(-60.0, min(60.0, self.raw_vy - ev.value * 0.42))
                                        elif ev.code in (evdev.ecodes.REL_WHEEL, evdev.ecodes.REL_WHEEL_HI_RES):
                                            step = ev.value / 120.0 if ev.code == evdev.ecodes.REL_WHEEL_HI_RES else float(ev.value)
                                            self.scroll_vel = max(-6.0, min(6.0, self.scroll_vel - step * 1.1))
                                        elif ev.code in (evdev.ecodes.REL_HWHEEL, evdev.ecodes.REL_HWHEEL_HI_RES):
                                            step_h = ev.value / 120.0 if ev.code == evdev.ecodes.REL_HWHEEL_HI_RES else float(ev.value)
                                            self.active_ids["thumbwheel"] = time.monotonic() + 0.4; self.thumb_dir = 1.0 if step_h > 0 else -1.0
                            except Exception: pass
                    for d in devs:
                        try: d.close()
                        except Exception: pass
                except Exception: pass
            def _hidraw_bt_loop(self):
                try:
                    import glob, select
                    fds = []
                    for p_h in sorted(glob.glob("/dev/hidraw*")):
                        b = os.path.basename(p_h)
                        ue = f"/sys/class/hidraw/{b}/device/uevent"
                        if os.path.exists(ue):
                            ut = open(ue, encoding="utf-8", errors="ignore").read().lower().replace(":", "")
                            is_bolt_rcv = any(p in ut for p in ("0000046d0000c548", "0000046d0000c52b", "046dc548", "046dc52b"))
                            if (self.bolt_slot > 0 and is_bolt_rcv) or (not self.bolt_slot and ((self.bt_mac and self.bt_mac[:10] in ut) or ("0000046d" in ut and "mx master" in ut))):
                                try: fds.append(os.open(p_h, os.O_RDONLY | os.O_NONBLOCK))
                                except Exception: pass
                    if not fds: return
                    cmap = {b"\x00\x52": "scrollwheel", b"\x00\x53": "thback", b"\x00\x56": "thfwd", b"\x00\xc3": "thmb_gest", b"\x00\xc4": "modeswitch", b"\x00\xd7": "modeswitch", b"\x01\xa0": "haptic"}
                    while not self._stop_ev:
                        r, _, _ = select.select(fds, [], [], 0.15)
                        for fd in r:
                            try:
                                d = os.read(fd, 64)
                                if len(d) >= 6 and d[0] in (0x10, 0x11) and (not self.bolt_slot or d[1] == self.bolt_slot) and d[2] >= 0x05 and d[3] == 0x00:
                                    for cb, tid in cmap.items():
                                        if cb in d[4:12]: self.active_ids[tid] = time.monotonic() + 0.55
                            except Exception: pass
                    for fd in fds:
                        try: os.close(fd)
                        except Exception: pass
                except Exception: pass
            def _tick(self):
                pvx, pvy = self.vel_x, self.vel_y
                self.vel_x += (self.raw_vx - self.vel_x) * 0.24; self.vel_y += (self.raw_vy - self.vel_y) * 0.24
                self.raw_vx *= 0.72; self.raw_vy *= 0.72
                dvx, dvy = (self.vel_x - pvx) * 1.4, (self.vel_y - pvy) * 1.4
                self.acc_x += ((self.vel_x * 0.75 + dvx) - self.acc_x) * 0.20; self.acc_y += ((self.vel_y * 0.75 + dvy) - self.acc_y) * 0.20
                if abs(self.acc_x) < 0.08: self.acc_x = 0.0
                if abs(self.acc_y) < 0.08: self.acc_y = 0.0
                self.scroll_off = (self.scroll_off + self.scroll_vel) % 1.0; self.scroll_vel *= 0.88
                if abs(self.scroll_vel) < 0.01: self.scroll_vel = 0.0
                self.thumb_dir *= 0.90
                if abs(self.thumb_dir) < 0.05: self.thumb_dir = 0.0
                self.update()
            def paintEvent(self, e):
                p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform); p.setClipRect(self.rect())
                mk = {"MX Master": "mx_master", "MX Master 2S": "mx_master_2s", "MX Master 3": "mx_master_3s", "MX Master 3S": "mx_master_3s", "MX Master 4": "mx_master_4"}.get(self.m_name, "mx_master_3s")
                sp = os.path.join(APP_DIR, f"{mk}.svg")
                if not os.path.exists(sp): return
                now = time.monotonic(); lit = frozenset(k for k, exp in self.active_ids.items() if exp > now)
                td_state = 1 if self.thumb_dir > 0.15 else (-1 if self.thumb_dir < -0.15 else 0)
                ckey = (mk, lit, td_state)
                if ckey != self._cache_key or self._base_pix is None:
                    raw_svg = open(sp, encoding="utf-8").read()
                    rx_xml = ET.fromstring(raw_svg); sw_grp = None
                    parent_map = {c: p_el for p_el in rx_xml.iter() for c in p_el}
                    for el in list(rx_xml.iter()):
                        eid = el.get("id", "")
                        if eid in ("switches", "hotspots"): el.set("style", "display:inline;opacity:1"); sw_grp = el
                        elif eid == "housing":
                            d_str = el.get("d", ""); closed_d = ("M " + d_str.split("M ")[-1]) if "M " in d_str else d_str
                            h_fill = copy.deepcopy(el); h_fill.set("id", "housing_fill"); h_fill.set("d", closed_d); h_fill.set("style", "fill:#181426;fill-opacity:1;stroke:none")
                            parent_map.get(el, rx_xml).insert(0, h_fill)
                        elif eid in ("mbleft", "mbright", "thback", "thfwd", "thmb_gest", "haptic"):
                            for sub in el.iter():
                                m_col = re.search(r"stroke:(#[0-9a-fA-F]{3,8})", sub.get("style", ""))
                                scol = m_col.group(1) if m_col else (sub.get("stroke") or "#ff00ff")
                                sub.set("style", f"display:inline;opacity:1;fill:{scol};fill-opacity:0.9;stroke:{scol};stroke-width:1.8" if eid in lit else "display:none")
                        elif eid == "modeswitch" and eid in lit:
                            m_col = re.search(r"stroke:(#[0-9a-fA-F]{3,8})", el.get("style", ""))
                            scol = m_col.group(1) if m_col else (el.get("stroke") or "#ff00ff")
                            el.set("style", f"display:inline;opacity:1;fill:{scol};fill-opacity:0.9;stroke:{scol};stroke-width:1.8")
                        elif eid == "thumbwheel" and "thumbwheel" in lit:
                            col_t = "#F5D0FE" if self.thumb_dir >= 0 else "#9333EA"
                            el.set("style", f"opacity:1;fill:none;stroke:{col_t};stroke-width:{'2.6' if self.thumb_dir >= 0 else '2.2'};stroke-linecap:round")
                    if sw_grp is not None and sw_grp in parent_map: parent_map[sw_grp].remove(sw_grp); rx_xml.append(sw_grp)
                    rnd = QSvgRenderer(QByteArray(ET.tostring(rx_xml, encoding="utf-8"))); ds = rnd.defaultSize()
                    if ds.width() > 0 and ds.height() > 0:
                        sc = min(156.0 / ds.width(), 228.0 / ds.height()); nw, nh = int(round(ds.width() * sc)), int(round(ds.height() * sc))
                        bp = QPixmap(nw, nh); bp.fill(Qt.GlobalColor.transparent)
                        pb = QPainter(bp); pb.setRenderHint(QPainter.RenderHint.Antialiasing); rnd.render(pb, QRectF(0, 0, nw, nh)); pb.end()
                        sh_xml = copy.deepcopy(rx_xml)
                        for el in sh_xml.iter():
                            eid = el.get("id", "")
                            if eid in ("switches", "hotspots", "body", "housing"): el.set("style", "display:none")
                            elif eid == "housing_fill": el.set("style", "fill:#A855F7;fill-opacity:1;stroke:none")
                        sh_rnd = QSvgRenderer(QByteArray(ET.tostring(sh_xml, encoding="utf-8")))
                        spix = QPixmap(nw, nh); spix.fill(Qt.GlobalColor.transparent)
                        ps = QPainter(spix); ps.setRenderHint(QPainter.RenderHint.Antialiasing); sh_rnd.render(ps, QRectF(0, 0, nw, nh)); ps.end()
                        sw_id = next((wid for wid in ("scrollwheel", "wheel") if rnd.elementExists(wid)), None); sw_rel = None
                        if sw_id:
                            vb = rnd.viewBoxF(); sb = rnd.transformForElement(sw_id).mapRect(rnd.boundsOnElement(sw_id))
                            if vb.width() > 0 and vb.height() > 0 and sb.width() > 0:
                                sw_rel = QRectF((sb.x() - vb.x()) / vb.width() * nw, (sb.y() - vb.y()) / vb.height() * nh, sb.width() / vb.width() * nw, sb.height() / vb.height() * nh)
                        self._base_pix, self._sh_pix, self._sw_rel, self._cache_key = bp, spix, sw_rel, ckey
                if self._base_pix is not None:
                    nw, nh = self._base_pix.width(), self._base_pix.height()
                    rx, ry = (self.width() - nw) / 2.0, max(32.0, (self.height() - nh) * 0.36)
                    ox = max(-26.0, min(26.0, self.acc_x * 0.72)); oy = max(-24.0, min(24.0, self.acc_y * 0.72)); spd = math.hypot(ox, oy)
                    if spd > 0.35 and self._sh_pix is not None:
                        ang = math.degrees(math.atan2(oy, ox)); cx, cy = rx + nw * 0.5, ry + nh * 0.5; base_a = min(0.52, spd / 34.0)
                        for k_i in range(5, 0, -1):
                            f = k_i / 5.0; st_f = 1.0 + min(0.24, spd * 0.008) * f; sq_f = 1.0 - min(0.06, spd * 0.002) * f
                            tr_m = QTransform(); tr_m.translate(cx + ox * f, cy + oy * f); tr_m.rotate(ang); tr_m.scale(st_f, sq_f); tr_m.rotate(-ang); tr_m.translate(-cx, -cy)
                            p.save(); p.setTransform(tr_m, True); p.setOpacity(base_a * ((1.05 - f * 0.85) ** 1.6)); p.drawPixmap(int(round(rx)), int(round(ry)), self._sh_pix); p.restore()
                    p.drawPixmap(int(round(rx)), int(round(ry)), self._base_pix)
                    if getattr(self, "_sw_rel", None) is not None:
                        sb = self._sw_rel; sx1, sx2 = rx + sb.x() + 1.4, rx + sb.right() - 1.4; sy1, sh_h = ry + sb.y() + 1.8, sb.height() - 3.6
                        if "scrollwheel" in lit:
                            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(255, 0, 255, 195)); p.drawRoundedRect(QRectF(sx1 - 1.4, sy1 - 1.8, (sx2 - sx1) + 2.8, sh_h + 3.6), 2.5, 2.5)
                        p.setPen(QPen(QColor(255, 255, 255, 240) if "scrollwheel" in lit else QColor(216, 180, 254, 155), 1.35))
                        for li in range(4):
                            ly = sy1 + ((li / 4.0 + self.scroll_off) % 1.0) * sh_h
                            p.drawLine(QPointF(sx1, ly), QPointF(sx2, ly))
        return _BtLiveCanvas(m_name, bt_mac, parent, bolt_slot)
    def _refresh_dongle_dock(self):
        if not hasattr(self, "dongle_dock"): return
        while self.dongle_dock.count():
            it = self.dongle_dock.takeAt(0).widget()
            if it: it.deleteLater()
        d_info = haptic_mx4.get_bolt_dongle_info() if hasattr(haptic_mx4, "get_bolt_dongle_info") else None
        if not d_info: return
        d_name = self.config.get("dongle_aliases", {}).get(d_info.get("uid", "046D:C548")) or d_info.get("name", "Logi Bolt")
        p_cnt = sum(1 for s in d_info.get("slots", []) if s.get("paired"))
        btn = QPushButton("🔌")
        btn.setFixedSize(36, 36); btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(f"{d_name} ({d_info.get('usb_id', '046D:C548')}) · {p_cnt}/6 Ports gekoppelt")
        btn.setStyleSheet("QPushButton { background: rgba(168, 85, 247, 28); border: 1.5px solid #C084FC; border-radius: 10px; font-size: 16px; padding: 0; } QPushButton:hover { background: rgba(168, 85, 247, 52); border-color: #22D3EE; }")
        btn.clicked.connect(lambda: self.open_dongle_overlay(None))
        self.dongle_dock.addWidget(btn)

    def open_dongle_overlay(self, target_dev=None):
        info = haptic_mx4.get_bolt_dongle_info() if hasattr(haptic_mx4, "get_bolt_dongle_info") else None
        if not info: return
        d_uid = info.get("uid", "046D:C548"); d_aliases = self.config.setdefault("dongle_aliases", {})
        ov = QFrame(self); ov.setObjectName("SubOv"); ov.setGeometry(0, 0, self.width(), self.height()); ov.setStyleSheet("QFrame#SubOv { background-color: rgba(10, 8, 16, 215); }")
        cw_d, ch_d = (780, 535) if target_dev else (620, 510)
        card = QFrame(ov); card.setObjectName("Card"); card.setFixedSize(cw_d, ch_d); card.move((self.width()-cw_d)//2, (self.height()-ch_d)//2)
        vl = QVBoxLayout(card); vl.setContentsMargins(24, 20, 24, 20); vl.setSpacing(12)
        hrow = QHBoxLayout()
        hdr = QLabel(); hdr.setStyleSheet("font-size: 17px; font-weight: 800; color: #C084FC; background: transparent;"); hrow.addWidget(hdr, 1)
        def _sync_hdr():
            al = d_aliases.get(d_uid, "")
            hdr.setText(f"🔌 {al} ({tr('Logi Bolt USB-Empfänger')})" if al else tr("🔌 Logi Bolt USB-Empfänger"))
        _sync_hdr()
        rb = QPushButton(tr("✏️ Benennen")); rb.setObjectName("SecondaryBtn")
        def _ren_dongle():
            txt, ok = self._ask_text(tr("Dongle benennen"), tr("Eigener Name für diesen Logi Bolt Empfänger (leer = Standard):"), default=d_aliases.get(d_uid, ""))
            if ok:
                if txt.strip(): d_aliases[d_uid] = txt.strip()
                else: d_aliases.pop(d_uid, None)
                self._save_cfg(); _sync_hdr(); self._show_toast(tr("✓ Empfängername gespeichert."))
        rb.clicked.connect(_ren_dongle); hrow.addWidget(rb); vl.addLayout(hrow)
        meta = QLabel(); meta.setStyleSheet("color: #B4A8C8; font-size: 12px; background: #100E15; border: 1px solid #2C273A; border-radius: 8px; padding: 8px 12px;"); vl.addWidget(meta)
        d_body = QHBoxLayout(); d_body.setSpacing(18); d_body.setAlignment(Qt.AlignmentFlag.AlignTop)
        left_col = QVBoxLayout(); left_col.setContentsMargins(0, 0, 0, 0); left_col.setSpacing(6); left_col.setAlignment(Qt.AlignmentFlag.AlignTop)
        if target_dev:
            reg_lbl = QLabel(tr("📋 Tasten-Zuordnung & Register-Legende")); reg_lbl.setFixedHeight(22); reg_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #C084FC; background: transparent;"); left_col.addWidget(reg_lbl)
            reg_box = QGridLayout(); reg_box.setContentsMargins(0, 0, 0, 0); reg_box.setSpacing(4); left_col.addLayout(reg_box)
            left_col.addSpacing(8)
        else:
            reg_box = None
        slots_frm = QFrame(); slots_frm.setFixedHeight(210 if target_dev else 330); slots_frm.setStyleSheet("QFrame { background: #100E15; border: 1px solid #2C273A; border-radius: 10px; }")
        slots_box = QVBoxLayout(slots_frm); slots_box.setContentsMargins(12, 10, 12, 10); slots_box.setSpacing(5)
        left_col.addWidget(slots_frm)
        d_body.addLayout(left_col, 1)
        bolt_stage = QVBoxLayout(); bolt_stage.setContentsMargins(0, 0, 0, 0); bolt_stage.setSpacing(6); bolt_stage.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter); d_body.addLayout(bolt_stage, 0)
        vl.addLayout(d_body)
        busy = {"flag": False}; last_sig = {"val": None}
        def _render_slots(force=False):
            if busy["flag"] or not ov.isVisible(): return
            inf = haptic_mx4.get_bolt_dongle_info() if hasattr(haptic_mx4, "get_bolt_dongle_info") else None
            if not inf: return
            sig = [(x["slot"], x.get("name"), x.get("paired"), x.get("active")) for x in inf.get("slots", [])]
            if not force and sig == last_sig["val"]: return
            last_sig["val"] = sig
            while slots_box.count():
                it = slots_box.takeAt(0)
                if it.layout():
                    while it.layout().count():
                        w_it = it.layout().takeAt(0).widget()
                        if w_it: w_it.deleteLater()
            used = sum(1 for x in inf.get("slots", []) if x.get("paired") or x.get("active"))
            ser_txt = f" · SN {inf['serial']}" if inf.get("serial") else ""
            meta.setText(f"USB ID: {inf.get('vid_pid', '046D:C548')}{ser_txt} · {used}/6 {tr('Ports gekoppelt')}")
            for sl_it in inf.get("slots", []):
                row = QHBoxLayout(); row.setSpacing(10)
                s_nr = sl_it["slot"]; paired = sl_it.get("paired", sl_it.get("active", False)); act = sl_it.get("active", False); d_nm = sl_it.get("name") or f"Port #{s_nr}"
                _sdev = target_dev or {}
                is_cur_dev = bool(_sdev) and paired and (_sdev.get("bolt_slot") == s_nr or _sdev.get("name") == d_nm)
                badge = QLabel(f"Port #{s_nr}"); badge.setFixedWidth(68); badge.setStyleSheet(f"font-weight: 700; color: {'#22D3EE' if is_cur_dev else ('#C084FC' if paired else '#6E6582')}; background: transparent;"); row.addWidget(badge)
                nm = QLabel((f"★ {d_nm}" if is_cur_dev else d_nm) if paired else tr("Freier Steckplatz")); nm.setStyleSheet(f"font-weight: {'700' if is_cur_dev else '500'}; color: {'#22D3EE' if is_cur_dev else ('#F3F0F8' if paired else '#6E6582')}; background: transparent;"); row.addWidget(nm, 1)
                if paired:
                    st = QLabel(tr("● Aktiv") if act else tr("○ Getrennt / Aus")); st.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {'#4ADE80' if act else '#9C94AD'}; background: transparent;"); row.addWidget(st)
                    ub = QPushButton(tr("🔓 Freigeben")); ub.setObjectName("SecondaryBtn"); ub.setFixedHeight(32)
                    def _rel(_, sn=s_nr, mname=d_nm):
                        busy["flag"] = True
                        try:
                            if self._ask_confirm(tr("Dongle-Slot freigeben"), tr("Verbindung zu „{m}“ auf Logi Bolt Slot #{s} wirklich trennen und freigeben?").format(m=mname, s=sn)):
                                ok_u = haptic_mx4.unpair_bolt_slot(sn); self._poll_devices()
                        finally:
                            busy["flag"] = False; _render_slots(force=True)
                    ub.clicked.connect(_rel); row.addWidget(ub)
                slots_box.addLayout(row)
        _render_slots(force=True)
        slots_l = info.get("slots", [])
        act_sl = next((x for x in slots_l if target_dev and x.get("paired") and (target_dev.get("bolt_slot") == x.get("slot") or target_dev.get("name") == x.get("name"))), None) if target_dev else None
        if act_sl and reg_box is not None:
            m_nm = act_sl["name"]; s_no = act_sl["slot"]; b_uid = f"{m_nm}|bolt:{s_no}"
            dp_p = self.config.get("device_profiles", {}).get(b_uid, {})
            gp_b = dp_p.get("Global (Standard)", {}).get("buttons", {}) if dp_p else {}
            gp_o = dp_p.get("Global (Standard)", {}).get("orbit_rings", {}) if dp_p else {}
            cm = self.devices.get(m_nm, {}).get("cids", {})
            b_slots = [("middle_click", tr("Mittelklick"), cm.get("middle", "0x52")), ("back", tr("Zurück"), cm.get("back", "0x53")), ("forward", tr("Vor"), cm.get("forward", "0x56")), ("gesture_click", tr("Gestentaste"), cm.get("gesture", "0xc3")), ("mode_shift", tr("Mode-Shift"), cm.get("mode_shift", "0xd7")), ("thumb_up", tr("Daumenrad ↑"), "HWHEEL+"), ("thumb_down", tr("Daumenrad ↓"), "HWHEEL-")] + ([("haptic_panel", tr("Haptik-Panel"), cm.get("haptic", "0x1a0"))] if m_nm == "MX Master 4" else [])
            for ri, (sk, slbl, ch) in enumerate(b_slots):
                av = f"🌀 Orbit ({len(gp_o.get(sk, []))})" if gp_o.get(sk) else (gp_b.get(sk) or tr("Standard"))
                rl = QLabel(f"<span style='color:#C084FC;font-family:monospace;'>[{ch}]</span> <b>{slbl}:</b> <span style='color:#E2D9F3;'>{av}</span>")
                rl.setStyleSheet("font-size: 11px; background: #14111D; border: 1px solid #262133; border-radius: 5px; padding: 4px 7px;"); reg_box.addWidget(rl, ri // 2, ri % 2)
            lbl_m = QLabel(f"🖱️ Port #{s_no} · {m_nm}"); lbl_m.setFixedHeight(22)
            lbl_m.setStyleSheet("color: #C084FC; font-size: 12px; font-weight: 700; background: transparent;"); lbl_m.setAlignment(Qt.AlignmentFlag.AlignCenter); bolt_stage.addWidget(lbl_m)
            b_cvs = self._mk_live_canvas(m_nm, "", card, bolt_slot=s_no)
            ov.destroyed.connect(b_cvs.cleanup); bolt_stage.addWidget(b_cvs)
        tm = QTimer(ov); tm.timeout.connect(_render_slots); tm.start(2000)
        vl.addStretch(); cb = QPushButton(tr("Schließen")); cb.setObjectName("AccentBtn"); cb.clicked.connect(ov.deleteLater); vl.addWidget(cb, 0, Qt.AlignmentFlag.AlignRight); ov.show(); ov.raise_()
    def open_bluetooth_overlay(self, dev):
        try:
            self._open_bt_ov_impl(dev)
        except Exception:
            import traceback; traceback.print_exc()
    def _open_bt_ov_impl(self, dev):
        ov = QFrame(self); ov.setObjectName("SubOv"); ov.setGeometry(0, 0, self.width(), self.height()); ov.setStyleSheet("QFrame#SubOv { background-color: rgba(10, 8, 16, 220); }")
        card = QFrame(ov); card.setObjectName("Card"); card.setFixedSize(780, 535); card.move((self.width()-780)//2, (self.height()-535)//2)
        vl = QVBoxLayout(card); vl.setContentsMargins(24, 20, 24, 20); vl.setSpacing(12)
        uid = dev.get("uid", dev["name"]); mac = dev.get("bt_mac") or (uid.split("|bt:")[1] if "|bt:" in uid else ""); al = self.config.get("device_aliases", {}).get(uid, "")
        hrow = QHBoxLayout()
        hdr = QLabel(f"🔵 {al} ({dev['name']})" if al else f"🔵 {dev['name']} · Bluetooth Inspektor")
        hdr.setStyleSheet("font-size: 17px; font-weight: 800; color: #818CF8; background: transparent;"); hrow.addWidget(hdr, 1)
        if mac:
            ub = QPushButton(tr("🔓 Entkoppeln")); ub.setObjectName("SecondaryBtn")
            def _unp():
                if self._ask_confirm(tr("Bluetooth entkoppeln"), tr("Bluetooth-Kopplung für „{m}“ ({mac}) wirklich entfernen?").format(m=dev["name"], mac=mac)):
                    if hasattr(haptic_mx4, "unpair_bluetooth_mac"): haptic_mx4.unpair_bluetooth_mac(mac)
                    ov.deleteLater(); self._poll_devices()
            ub.clicked.connect(_unp); hrow.addWidget(ub)
        vl.addLayout(hrow)
        bt_raw = ""
        if mac:
            try: bt_raw = subprocess.check_output(["bluetoothctl", "info", mac], stderr=subprocess.DEVNULL, timeout=0.8).decode("utf-8", "ignore")
            except Exception: pass
        rssi_m = re.search(r"RSSI:\s*(-?\d+)", bt_raw); modal_m = re.search(r"Modalias:\s*(\S+)", bt_raw)
        meta_parts = [f"MAC: {mac or '—'}", f"{tr('Akku')}: {dev.get('battery', 80)}%"]
        if rssi_m: meta_parts.append(f"RSSI: {rssi_m.group(1)} dBm")
        if modal_m: meta_parts.append(f"ID: {modal_m.group(1)}")
        meta = QLabel("  ·  ".join(meta_parts)); meta.setStyleSheet("color: #B4A8C8; font-size: 12px; background: #100E15; border: 1px solid #2C273A; border-radius: 8px; padding: 8px 12px;"); vl.addWidget(meta)
        body = QHBoxLayout(); body.setSpacing(18); body.setAlignment(Qt.AlignmentFlag.AlignTop)
        left = QVBoxLayout(); left.setContentsMargins(0, 0, 0, 0); left.setSpacing(6); left.setAlignment(Qt.AlignmentFlag.AlignTop)
        lt = QLabel(tr("📋 Tasten-Zuordnung & Register-Legende")); lt.setFixedHeight(22); lt.setStyleSheet("font-size: 12px; font-weight: 700; color: #C084FC; background: transparent;"); left.addWidget(lt)
        reg_grid = QGridLayout(); reg_grid.setContentsMargins(0, 0, 0, 0); reg_grid.setSpacing(4); left.addLayout(reg_grid)
        dp_profs = self.config.get("device_profiles", {}).get(uid, {})
        gp_btns = dp_profs.get("Global (Standard)", {}).get("buttons", {}) if dp_profs else {}
        gp_orbs = dp_profs.get("Global (Standard)", {}).get("orbit_rings", {}) if dp_profs else {}
        cids_map = self.devices.get(dev["name"], {}).get("cids", {})
        bt_slots = [("middle_click", tr("Mittelklick"), cids_map.get("middle", "0x52")), ("back", tr("Zurück"), cids_map.get("back", "0x53")), ("forward", tr("Vor"), cids_map.get("forward", "0x56")), ("gesture_click", tr("Gestentaste"), cids_map.get("gesture", "0xc3")), ("mode_shift", tr("Mode-Shift"), cids_map.get("mode_shift", "0xc4")), ("thumb_up", tr("Daumenrad ↑"), "HWHEEL+"), ("thumb_down", tr("Daumenrad ↓"), "HWHEEL-")]
        for ri, (sk, slbl, cid_h) in enumerate(bt_slots):
            act_v = f"🌀 Orbit ({len(gp_orbs.get(sk, []))})" if gp_orbs.get(sk) else (gp_btns.get(sk) or tr("Standard"))
            r_l = QLabel(f"<span style='color:#818CF8;font-family:monospace;'>[{cid_h}]</span> <b>{slbl}:</b> <span style='color:#E2D9F3;'>{act_v}</span>")
            r_l.setStyleSheet("font-size: 11px; background: #14111D; border: 1px solid #262133; border-radius: 5px; padding: 4px 7px;"); reg_grid.addWidget(r_l, ri // 2, ri % 2)
        left.addSpacing(8)
        bt_frm = QFrame(); bt_frm.setFixedHeight(210); bt_frm.setStyleSheet("QFrame { background: #100E15; border: 1px solid #2C273A; border-radius: 10px; }")
        bt_box = QVBoxLayout(bt_frm); bt_box.setContentsMargins(12, 10, 12, 10); bt_box.setSpacing(5)
        bt_hdr = QLabel(tr("🔵 Gekoppelte Bluetooth-Geräte")); bt_hdr.setStyleSheet("font-size: 11px; font-weight: 700; color: #818CF8; background: transparent; border: none;"); bt_box.addWidget(bt_hdr)
        def _fill_bt_devs():
            while bt_box.count() > 1:
                it_w = bt_box.takeAt(1).widget()
                if it_w: it_w.deleteLater()
            try: raw_b = subprocess.check_output(["bluetoothctl", "devices"], stderr=subprocess.DEVNULL, timeout=0.8).decode("utf-8", "ignore")
            except Exception: raw_b = ""
            found = []
            for ln in raw_b.splitlines():
                m_b = re.match(r"Device\s+([0-9A-Fa-f:]{17})\s+(.+)", ln.strip())
                if m_b and any(k in m_b.group(2).lower() for k in ("mx ", "logi", "anywhere", "vertical", "ergo", "master")):
                    found.append((m_b.group(1).upper(), m_b.group(2).strip()))
            if not found and mac: found.append((mac.upper(), dev["name"]))
            for b_mac, b_nm in found[:5]:
                is_cur = (mac and b_mac == mac.upper()) or (dev["name"].lower() in b_nm.lower() or b_nm.lower() in dev["name"].lower())
                r_bt = QLabel(("★ " if is_cur else "• ") + b_nm + f"  <span style='color:#8E85A3;font-family:monospace;'>({b_mac})</span>")
                r_bt.setStyleSheet(f"font-size: 11px; font-weight: {'700' if is_cur else '500'}; color: {'#F3F0F8' if is_cur else '#B4A8C8'}; background: {'rgba(168, 85, 247, 28)' if is_cur else 'transparent'}; border: {'1px solid #C084FC' if is_cur else '1px solid transparent'}; border-radius: 7px; padding: 4px 8px;")
                bt_box.addWidget(r_bt)
            bt_box.addStretch()
        QTimer.singleShot(50, _fill_bt_devs)
        left.addWidget(bt_frm)
        body.addLayout(left, 1)
        bt_stage = QVBoxLayout(); bt_stage.setContentsMargins(0, 0, 0, 0); bt_stage.setSpacing(6); bt_stage.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        lbl_bt_m = QLabel(f"🖱️ Bluetooth · {dev['name']}"); lbl_bt_m.setFixedHeight(22); lbl_bt_m.setStyleSheet("color: #818CF8; font-size: 12px; font-weight: 700; background: transparent;"); lbl_bt_m.setAlignment(Qt.AlignmentFlag.AlignCenter); bt_stage.addWidget(lbl_bt_m)
        canvas = self._mk_live_canvas(dev["name"], mac, card)
        ov.destroyed.connect(canvas.cleanup); bt_stage.addWidget(canvas); body.addLayout(bt_stage, 0)
        vl.addLayout(body)
        cb = QPushButton(tr("Schließen")); cb.setObjectName("AccentBtn"); cb.clicked.connect(ov.deleteLater); vl.addWidget(cb, 0, Qt.AlignmentFlag.AlignRight); ov.show(); ov.raise_()

    def open_about_overlay(self):
        ov = QFrame(self); ov.setObjectName("SubOv"); ov.setGeometry(0, 0, self.width(), self.height()); ov.setStyleSheet("QFrame#SubOv { background-color: rgba(10, 8, 16, 210); }")
        card = QFrame(ov); card.setObjectName("Card"); card.setFixedSize(480, 310); card.move((self.width()-480)//2, (self.height()-310)//2)
        vl = QVBoxLayout(card); vl.setContentsMargins(24, 20, 24, 20); vl.setSpacing(10)
        tl = QLabel(tr("Über") + " LiTiO"); tl.setAlignment(Qt.AlignmentFlag.AlignCenter); tl.setStyleSheet("font-size: 18px; font-weight: 800; color: #C084FC; background: transparent;"); vl.addWidget(tl)
        d1 = QLabel("a LInux raTIonal Optionless tool for Logitech® MX Devices\n\nmade with Gemini, Grass and Tea Earl Grey, hot")
        d1.setAlignment(Qt.AlignmentFlag.AlignCenter); d1.setWordWrap(True); d1.setStyleSheet("color: #E8E3F2; font-size: 13px; background: transparent;"); vl.addWidget(d1)
        lnk = QLabel('<a href="https://github.com/s0me1sp3c14l/litio-optionless" style="color:#C084FC; text-decoration:none;">GitHub · s0me1sp3c14l/litio-optionless</a><br><a href="https://die-partei.social/@s0me1_sp3c14l" style="color:#C084FC; text-decoration:none;">Mastodon · @s0me1_sp3c14l@die-partei.social</a>')
        lnk.setAlignment(Qt.AlignmentFlag.AlignCenter); lnk.setOpenExternalLinks(True); lnk.setStyleSheet("font-size: 13px; font-weight: 600; background: transparent;"); vl.addWidget(lnk)
        cp = QLabel("Chris Loth, 2026"); cp.setAlignment(Qt.AlignmentFlag.AlignCenter); cp.setStyleSheet("color: #9C94AD; font-size: 12px; background: transparent;"); vl.addWidget(cp); vl.addStretch()
        cb = QPushButton(tr("Schließen")); cb.setObjectName("AccentBtn"); cb.clicked.connect(ov.deleteLater); vl.addWidget(cb, 0, Qt.AlignmentFlag.AlignCenter); ov.show()

    def open_add_device_overlay(self):
        ov = QFrame(self); ov.setObjectName("SubOv"); ov.setGeometry(0, 0, self.width(), self.height()); ov.setStyleSheet("background-color: rgba(12, 10, 18, 215);")
        card = QFrame(ov); card.setObjectName("Card"); card.setFixedSize(560, 300); card.move((self.width() - 560) // 2, (self.height() - 300) // 2)
        cl = QVBoxLayout(card); cl.setContentsMargins(24, 22, 24, 22); cl.setSpacing(14)
        h = QLabel(tr("+ Logitech-Maus verbinden (Bolt & Bluetooth)")); h.setStyleSheet("font-size: 17px; font-weight: 700; color: #C084FC; background: transparent;"); cl.addWidget(h)
        info = QLabel(tr("1. Halte die Easy-Switch-Taste (1 / 2 / 3) unter deinem MX-Gerät für 3 Sekunden gedrückt, bis die LED schnell blinkt.\n\n2. Klicke unten auf «Mit Logi Bolt koppeln» (verbindet die Maus über deinen bestehenden USB-A Empfänger) oder auf «Bluetooth». Danach erscheint sie automatisch in LiTiO.")); info.setWordWrap(True); info.setStyleSheet("color: #E8E3F2; background: transparent;"); cl.addWidget(info); cl.addStretch()
        row = QHBoxLayout()
        bolt_b = QPushButton(tr("Mit Logi Bolt koppeln")); bolt_b.setObjectName("AccentBtn"); st_lbl = QLabel(tr("Bereit.")); st_lbl.setWordWrap(True); st_lbl.setStyleSheet("color: #38BDF8; font-weight: 600; background: transparent;"); cl.insertWidget(2, st_lbl)
        def _on_bmsg(m):
            if not ov.isVisible(): return
            st_lbl.setText(m)
            if m.startswith("✅"):
                bolt_b.setEnabled(False); self._poll_devices()
                QTimer.singleShot(900, lambda: ov.deleteLater() if ov.isVisible() else None)
            elif m.startswith("⚠"):
                bolt_b.setEnabled(True); bolt_b.setText(tr("Mit Logi Bolt koppeln"))
        self.bolt_msg.connect(_on_bmsg); ov.destroyed.connect(lambda: self.bolt_msg.disconnect(_on_bmsg))
        def _start_bp():
            bolt_b.setEnabled(False); bolt_b.setText(tr("Suche läuft...")); bolt_b.clearFocus()
            threading.Thread(target=run_bolt_pair, args=(lambda msg: self.bolt_msg.emit(msg),), daemon=True).start()
        bolt_b.clicked.connect(_start_bp); row.addWidget(bolt_b)
        bt_b = QPushButton("Bluetooth"); bt_b.setObjectName("SecondaryBtn"); bt_b.clicked.connect(lambda: subprocess.Popen(("bash", "-c", "blueman-manager || cinnamon-settings bluetooth"))); row.addWidget(bt_b)
        cl_b = QPushButton(tr("Schließen")); cl_b.setObjectName("SecondaryBtn"); cl_b.clicked.connect(ov.deleteLater); row.addWidget(cl_b); cl.addLayout(row); ov.show()

    def _all_picker_devices(self):
        devs = list(self.connected); seen_uids = {d.get("uid") for d in devs}
        if getattr(self, "inact_cb", None) and self.inact_cb.isChecked():
            for uid in self.config.get("device_profiles", {}):
                if uid in seen_uids or uid.endswith("|demo"): continue
                if not any(t in uid for t in ("|bolt:", "|bt:", "|usb:")): continue
                m_name = uid.split("|")[0]
                if m_name in self.devices:
                    b_sl = int(uid.split(":")[1]) if "|bolt:" in uid and uid.split(":")[1].isdigit() else None
                    devs.append({"uid": uid, "name": m_name, "conn": "Inaktiv", "battery": 0, "tag": "Inaktiv", "bolt_slot": b_sl}); seen_uids.add(uid)
        if getattr(self, "sim_cb", None) and self.sim_cb.isChecked():
            present = {d["name"] for d in devs}
            for m in MODEL_ORDER:
                if m in self.devices and m not in present: devs.append({"uid": f"{m}|demo", "name": m, "conn": "Demo", "battery": 100, "tag": "Demo"})
        order_idx = {m: i for i, m in enumerate(MODEL_ORDER)}
        devs.sort(key=lambda d: (order_idx.get(d["name"], 99), 0 if d.get("conn") not in ("Inaktiv", "Demo") else (1 if d.get("conn") == "Inaktiv" else 2), d.get("uid", "")))
        return devs
    def _save_cfg(self):
        au = self.config.get("active_device_uid", "")
        if au and "device_profiles" in self.config:
            self.config["device_profiles"][au] = copy.deepcopy(self.config.get("profiles", {}))
        os.makedirs(CONFIG_DIR, exist_ok=True); os.chmod(CONFIG_DIR, 0o700)
        json.dump(self.config, open(PROFILES_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2); os.chmod(PROFILES_FILE, 0o600)
    def _ask_confirm(self, title, text):
        loop = QEventLoop(self); res = {"ok": False}
        ov = QFrame(self); ov.setObjectName("SubOv"); ov.setGeometry(0, 0, self.width(), self.height()); ov.setStyleSheet("QFrame#SubOv { background-color: rgba(8, 6, 14, 225); }")
        card = QFrame(ov); card.setObjectName("Card"); card.setFixedSize(460, 210); card.move((self.width()-460)//2, (self.height()-210)//2)
        vl = QVBoxLayout(card); vl.setContentsMargins(24, 20, 24, 18); vl.setSpacing(14)
        tl = QLabel(title); tl.setStyleSheet("font-size: 16px; font-weight: 800; color: #C084FC; background: transparent;"); vl.addWidget(tl)
        ml = QLabel(text); ml.setWordWrap(True); ml.setStyleSheet("color: #E8E3F2; font-size: 13px; background: transparent;"); vl.addWidget(ml); vl.addStretch()
        row = QHBoxLayout(); row.addStretch()
        bn = QPushButton(tr("Nein")); bn.setObjectName("SecondaryBtn"); bn.clicked.connect(lambda: (res.update(ok=False), loop.quit())); row.addWidget(bn)
        by = QPushButton(tr("Ja")); by.setObjectName("AccentBtn"); by.clicked.connect(lambda: (res.update(ok=True), loop.quit())); row.addWidget(by)
        vl.addLayout(row); ov.show(); ov.raise_(); loop.exec(); ov.deleteLater()
        return res["ok"]
    def _ask_text(self, title, text, default=""):
        loop = QEventLoop(self); res = {"ok": False, "val": default}
        ov = QFrame(self); ov.setObjectName("SubOv"); ov.setGeometry(0, 0, self.width(), self.height()); ov.setStyleSheet("QFrame#SubOv { background-color: rgba(8, 6, 14, 225); }")
        ov._on_esc = loop.quit
        card = QFrame(ov); card.setObjectName("Card"); card.setFixedSize(520, 240); card.move((self.width()-520)//2, (self.height()-240)//2)
        vl = QVBoxLayout(card); vl.setContentsMargins(24, 20, 24, 18); vl.setSpacing(12)
        tl = QLabel(title); tl.setStyleSheet("font-size: 16px; font-weight: 800; color: #C084FC; background: transparent;"); vl.addWidget(tl)
        ml = QLabel(text); ml.setWordWrap(True); ml.setStyleSheet("color: #E8E3F2; font-size: 13px; background: transparent;"); vl.addWidget(ml)
        ed = QLineEdit(default); ed.selectAll(); ed.returnPressed.connect(lambda: (res.update(ok=True, val=ed.text()), loop.quit())); vl.addWidget(ed); vl.addStretch()
        row = QHBoxLayout(); row.addStretch()
        bn = QPushButton(tr("Abbrechen")); bn.setObjectName("SecondaryBtn"); bn.clicked.connect(loop.quit); row.addWidget(bn)
        by = QPushButton(tr("OK")); by.setObjectName("AccentBtn"); by.clicked.connect(lambda: (res.update(ok=True, val=ed.text()), loop.quit())); row.addWidget(by)
        vl.addLayout(row); ov.show(); ov.raise_(); ed.setFocus(); loop.exec(); ov.deleteLater()
        return res["val"], res["ok"]
    def _ask_item(self, title, text, items, idx=0):
        loop = QEventLoop(self); res = {"ok": False, "val": items[idx] if items else ""}
        ov = QFrame(self); ov.setObjectName("SubOv"); ov.setGeometry(0, 0, self.width(), self.height()); ov.setStyleSheet("QFrame#SubOv { background-color: rgba(8, 6, 14, 225); }")
        ov._on_esc = loop.quit
        card = QFrame(ov); card.setObjectName("Card"); card.setFixedSize(520, 240); card.move((self.width()-520)//2, (self.height()-240)//2)
        vl = QVBoxLayout(card); vl.setContentsMargins(24, 20, 24, 18); vl.setSpacing(12)
        tl = QLabel(title); tl.setStyleSheet("font-size: 16px; font-weight: 800; color: #C084FC; background: transparent;"); vl.addWidget(tl)
        ml = QLabel(text); ml.setWordWrap(True); ml.setStyleSheet("color: #E8E3F2; font-size: 13px; background: transparent;"); vl.addWidget(ml)
        cb = QComboBox(); cb.addItems(list(items)); cb.setCurrentIndex(idx); vl.addWidget(cb); vl.addStretch()
        row = QHBoxLayout(); row.addStretch()
        bn = QPushButton(tr("Abbrechen")); bn.setObjectName("SecondaryBtn"); bn.clicked.connect(loop.quit); row.addWidget(bn)
        by = QPushButton(tr("OK")); by.setObjectName("AccentBtn"); by.clicked.connect(lambda: (res.update(ok=True, val=cb.currentText()), loop.quit())); row.addWidget(by)
        vl.addLayout(row); ov.show(); ov.raise_(); cb.setFocus(); loop.exec(); ov.deleteLater()
        return res["val"], res["ok"]
    def _rename_device(self, dev):
        uid = dev.get("uid", dev["name"]); aliases = self.config.setdefault("device_aliases", {}); menu = QMenu(self)
        a_ren = menu.addAction(tr("✏️ Gerät umbenennen / Alias...")); a_cpy = menu.addAction(tr("📥 Hardwareprofil von anderem Gerät übernehmen...")); a_del = menu.addAction(tr("🗑️ Hardwareprofil löschen"))
        b_sl = dev.get("bolt_slot") or (int(uid.split(":")[1]) if "|bolt:" in uid and uid.split(":")[1].isdigit() else None)
        a_unp = menu.addAction(tr("🔓 Dongle-Slot #{s} freigeben (Unpair)").format(s=b_sl)) if b_sl else None
        bt_mac = dev.get("bt_mac", "")
        a_bt_unp = menu.addAction(tr("🔓 Bluetooth-Gerät entkoppeln (Unpair)")) if bt_mac else None
        act = menu.exec(self.cursor().pos())
        if not act: return
        if act == a_ren:
            txt, ok = self._ask_text(tr("Gerät umbenennen"), tr("Eigener Gerätename / Alias (leer = Standard):"), default=aliases.get(uid, ""))
            if ok:
                if txt.strip(): aliases[uid] = txt.strip()
                else: aliases.pop(uid, None)
                self._save_cfg()
                for k in list(self.card_widgets.keys()): w = self.card_widgets.pop(k); w.hide(); w.setParent(None); w.deleteLater()
                self._refresh_picker_cards(animate=False)
        elif act == a_cpy:
            others = [u for u in self.config.get("device_profiles", {}) if u != uid]
            if not others: self._show_toast(tr("Keine anderen Geräteprofile vorhanden.")); return
            src_u, ok = self._ask_item(tr("Hardwareprofil übernehmen"), tr("Quell-Gerät wählen:"), others, 0)
            if ok and src_u: self._copy_compatible_device_profile(src_u, uid); self._save_cfg(); self._show_toast(tr("Hardwareprofil wurde übernommen."))
        elif act == a_del:
            if self._ask_confirm(tr("Hardwareprofil löschen"), tr("Hardwareprofil für „{u}“ wirklich löschen?").format(u=uid)):
                self.config.get("device_profiles", {}).pop(uid, None); aliases.pop(uid, None); self._save_cfg()
                for k in list(self.card_widgets.keys()): w = self.card_widgets.pop(k); w.hide(); w.setParent(None); w.deleteLater()
                self._refresh_picker_cards(animate=False)
        elif a_unp and act == a_unp:
            m_lbl = aliases.get(uid) or dev["name"]
            if self._ask_confirm(tr("Dongle-Slot freigeben"), tr("Verbindung zu „{m}“ auf Logi Bolt Slot #{s} wirklich trennen und freigeben?").format(m=m_lbl, s=b_sl)):
                ok_u = hasattr(haptic_mx4, "unpair_bolt_slot") and haptic_mx4.unpair_bolt_slot(b_sl); self._poll_devices()
        elif a_bt_unp and act == a_bt_unp:
            if self._ask_confirm(tr("Bluetooth entkoppeln"), tr("Bluetooth-Kopplung für „{m}“ ({mac}) wirklich entfernen?").format(m=dev["name"], mac=bt_mac)):
                ok_b = hasattr(haptic_mx4, "unpair_bluetooth_mac") and haptic_mx4.unpair_bluetooth_mac(bt_mac); self._poll_devices()
    def keyPressEvent(self, e):
        if self.root_stack.currentIndex() == 0:
            if e.key() == Qt.Key.Key_Left: self._shift_carousel(-1); return
            if e.key() == Qt.Key.Key_Right: self._shift_carousel(1); return
            if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                devs = self._all_picker_devices()
                if devs: self.open_device(devs[max(0, min(len(devs)-1, self.sel_idx))]); return
            if (e.key() == Qt.Key.Key_F10 and (e.modifiers() & Qt.KeyboardModifier.ShiftModifier)) or e.key() in (Qt.Key.Key_Menu, Qt.Key.Key_M):
                devs = self._all_picker_devices()
                if devs: self._rename_device(devs[max(0, min(len(devs)-1, self.sel_idx))]); return
        super().keyPressEvent(e)
    def _shift_carousel(self, delta):
        tot = len(self._all_picker_devices())
        if tot <= 0: return
        self.sel_idx = max(0, min(tot - 1, self.sel_idx + delta))
        win_max = max(0, tot - 3)
        cur_w = int(round(self.scroll_target))
        if self.sel_idx < cur_w: self.scroll_target = float(self.sel_idx)
        elif self.sel_idx >= cur_w + 3: self.scroll_target = float(min(win_max, self.sel_idx - 2))
        else: self.scroll_target = float(min(win_max, cur_w))
        if not self._car_tm.isActive(): self._car_tm.start(16)
        self._layout_carousel_cards()
    def _tick_carousel(self):
        diff = self.scroll_target - self.scroll_pos; self.scroll_pos += diff * 0.28
        if abs(diff) < 0.003: self.scroll_pos = self.scroll_target; self._car_tm.stop()
        self._layout_carousel_cards()
    def _refresh_picker_cards(self, animate=True):
        devs = self._all_picker_devices(); total = len(devs); valid_uids = {d.get("uid", d["name"]) for d in devs}
        for uid in list(self.card_widgets.keys()):
            if uid not in valid_uids: w = self.card_widgets.pop(uid); w.hide(); w.setParent(None); w.deleteLater()
        aliases = self.config.get("device_aliases", {})
        for idx, dev in enumerate(devs):
            uid = dev.get("uid", dev["name"])
            if uid not in self.card_widgets:
                c = DevicePickerCard(dev, self._on_card_click, self.carousel_stage, aliases.get(uid, ""), self._rename_device, self.open_dongle_overlay, self.open_bluetooth_overlay)
                c.setObjectName("PickerCard"); c.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True); self.card_widgets[uid] = c
        self.sel_idx = max(0, min(max(0, total - 1), self.sel_idx))
        win_max = max(0, total - 3)
        self.scroll_target = float(max(0, min(win_max, int(round(self.scroll_target)))))
        if not animate: self.scroll_pos = self.scroll_target; self.scroll_vel = 0.0
        elif not self._car_tm.isActive(): self._car_tm.start(16)
        self._layout_carousel_cards()
    def _layout_carousel_cards(self):
        devs = self._all_picker_devices(); total = len(devs)
        self.btn_prev.setVisible(total > 1 and self.sel_idx > 0); self.btn_next.setVisible(total > 1 and self.sel_idx < total - 1)
        cw, step, n = 260, 290, min(3, total)
        left_x = (self.carousel_stage.width() - (n * cw + max(0, n - 1) * (step - cw))) / 2.0
        for idx, dev in enumerate(devs):
            card = self.card_widgets.get(dev.get("uid", dev["name"]))
            if not card: continue
            rel = idx - self.scroll_pos
            if rel < -0.65 or rel > 2.65: card.hide(); continue
            if not card.isVisible(): card.show()
            is_sel = (idx == self.sel_idx)
            card.setStyleSheet("QWidget#PickerCard { background-color: rgba(168, 85, 247, 26); border: 2px solid #C084FC; border-radius: 18px; }" if is_sel else "QWidget#PickerCard { background: transparent; border: 2px solid transparent; border-radius: 18px; }")
            card.move(int(round(left_x + rel * step)), 16 if is_sel else 22)
            if is_sel: card.raise_()
        self.btn_prev.raise_(); self.btn_next.raise_()
    def _poll_devices(self):
        fresh = query_connected_mice(self.devices)
        has_bolt = any("|bolt:" in d.get("uid", "") for d in fresh)
        if not has_bolt:
            try: has_bolt = "046d:c548" in subprocess.check_output(["lsusb"], stderr=subprocess.DEVNULL, timeout=0.6).decode("utf-8", "ignore").lower()
            except Exception: pass
        old_sig = [(d.get("uid"), d.get("conn")) for d in self.connected]
        new_sig = [(d.get("uid"), d.get("conn")) for d in fresh]
        self.connected = fresh
        if self.root_stack.currentIndex() == 0 and new_sig != old_sig:
            self._refresh_picker_cards(animate=False); self._refresh_dongle_dock()
    def _on_card_click(self, dev, force_open=False):
        devs = self._all_picker_devices(); uid = dev.get("uid", dev["name"])
        idx = next((i for i, d in enumerate(devs) if d.get("uid", d["name"]) == uid), -1)
        if idx >= 0 and idx != self.sel_idx and not force_open:
            self._shift_carousel(idx - self.sel_idx); return
        self.open_device(dev)

    def _ensure_dev_profiles(self, uid):
        dp = self.config.setdefault("device_profiles", {})
        if uid not in dp:
            if uid.endswith("|demo"):
                dp[uid] = json.loads(json.dumps(self.config.get("profiles", {})))
                self._copy_compatible_device_profile(uid, uid)
            else:
                loop = QEventLoop(self); choice = {"mode": None}
                ov = QFrame(self); ov.setObjectName("SubOv"); ov.setGeometry(0, 0, self.width(), self.height()); ov.setStyleSheet("QFrame#SubOv { background-color: rgba(8, 6, 14, 225); }")
                ov._on_esc = loop.quit
                card = QFrame(ov); card.setObjectName("Card"); card.setFixedSize(660, 235); card.move((self.width()-660)//2, (self.height()-235)//2)
                vl = QVBoxLayout(card); vl.setContentsMargins(24, 20, 24, 18); vl.setSpacing(12)
                d_title = self.config.get("device_aliases", {}).get(uid) or uid.split("|")[0]
                tl = QLabel(tr("Neues Gerät einrichten ({u})").format(u=d_title)); tl.setStyleSheet("font-size: 16px; font-weight: 800; color: #C084FC; background: transparent;"); vl.addWidget(tl)
                ml = QLabel(tr("Für diese Hardware-Verbindung liegt noch kein Profil vor. Wie möchtest du starten?")); ml.setWordWrap(True); ml.setStyleSheet("color: #E8E3F2; font-size: 13px; background: transparent;"); vl.addWidget(ml); vl.addStretch()
                row = QHBoxLayout(); row.setSpacing(8)
                b_pre = QPushButton(tr("✨ Vordefiniert")); b_pre.setObjectName("AccentBtn"); b_pre.clicked.connect(lambda: (choice.update(mode="pre"), loop.quit())); row.addWidget(b_pre)
                existing = [u for u in dp if not u.endswith("|demo") and any(t in u for t in ("|bolt:", "|bt:", "|usb:"))]
                if existing:
                    b_cpy = QPushButton(tr("📥 Übernehmen...")); b_cpy.setObjectName("SecondaryBtn"); b_cpy.clicked.connect(lambda: (choice.update(mode="cpy"), loop.quit())); row.addWidget(b_cpy)
                b_emp = QPushButton(tr("🧹 Start from Scratch")); b_emp.setStyleSheet("padding: 8px 12px;"); b_emp.setObjectName("SecondaryBtn"); b_emp.clicked.connect(lambda: (choice.update(mode="emp"), loop.quit())); row.addWidget(b_emp)
                b_can = QPushButton(tr("Abbrechen")); b_can.setObjectName("SecondaryBtn"); b_can.clicked.connect(loop.quit); row.addWidget(b_can)
                vl.addLayout(row); ov.show(); ov.raise_(); loop.exec(); ov.deleteLater()
                if not choice["mode"]: return False
                if choice["mode"] == "cpy":
                    src_u, ok = self._ask_item(tr("Hardwareprofil übernehmen"), tr("Quell-Gerät wählen:"), existing, 0)
                    if not ok or not src_u: return False
                    self._copy_compatible_device_profile(src_u, uid)
                elif choice["mode"] == "pre":
                    dp[uid] = json.loads(json.dumps(self.config.get("profiles", {})))
                    self._copy_compatible_device_profile(uid, uid)
                else:
                    dp[uid] = {"Global (Standard)": {"wm_classes": [], "buttons": {}, "gestures": {}, "orbit_rings": {}, "orbit_centers": {}, "orbit_styles": {}}}
        self.config["profiles"] = dp[uid]; self.config["active_device_uid"] = uid
        gp = dp[uid].get("Global (Standard)", {})
        for k in ("orbit_rings", "orbit_centers", "orbit_styles", "orbit_show_labels", "orbit_show_osd", "orbit_sys_color", "orbit_custom_color"):
            self.config[k] = copy.deepcopy(gp[k]) if (k in gp and isinstance(gp[k], (dict, list))) else gp.get(k, {} if k.startswith("orbit_r") or k.startswith("orbit_c") or k.startswith("orbit_s") else True)
        return True
    def open_device(self, dev):
        if self._ensure_dev_profiles(dev.get("uid") or dev["name"]) is False: return
        self.active_dev = dev
        if dev["name"] != "MX Master 4" and self.current_slot == "haptic_panel": self.current_slot = "gesture_click"
        self.mouse_vis.set_model(dev["name"]); self.foot_dev_lbl.setText(dev["name"]); self.foot_pill.set_status(dev["conn"], dev["battery"])
        is_mx4 = (dev["name"] == "MX Master 4")
        if hasattr(self, "tab_btns") and len(self.tab_btns) > 1: self.tab_btns[1].setVisible(is_mx4)
        if not is_mx4 and hasattr(self, "tab_stack") and self.tab_stack.currentIndex() == 1: self.switch_tab(0)
        if hasattr(self, "mx4_box"): self.mx4_box.setVisible(is_mx4 and self.current_slot == "haptic_panel")
        if hasattr(self, "prof_combo"): self._sync_profiles_ui(self.current_profile if self.current_profile in self.config["profiles"] else "Global (Standard)")
        self.on_profile_changed(self.current_profile if self.current_profile in self.config["profiles"] else "Global (Standard)"); json.dump(self.config, open(PROFILES_FILE, "w", encoding="utf-8"), indent=2); self.root_stack.setCurrentIndex(1)
    def build_config_screen(self):
        w = QWidget(); ml = QVBoxLayout(w); ml.setContentsMargins(0, 0, 0, 0); ml.setSpacing(0)
        top = QFrame(); top.setObjectName("TopBar"); top.setFixedHeight(58); tl = QHBoxLayout(top); tl.setContentsMargins(20, 0, 20, 0); tl.setSpacing(8)
        bb = QPushButton(tr("← Geräte")); bb.setObjectName("SecondaryBtn"); bb.clicked.connect(lambda: self.root_stack.setCurrentIndex(0)); tl.addWidget(bb)
        self.tab_btns = []
        for idx, lbl in enumerate([tr("Maus"), tr("Haptik"), tr("Zeigen && Scrollen"), tr("App-Profile")]):
            tb = QPushButton(lbl); tb.setObjectName("TabBtn"); tb.setProperty("active", "true" if idx == 0 else "false"); tb.clicked.connect(lambda _, i=idx: self.switch_tab(i)); tl.addWidget(tb); self.tab_btns.append(tb)
        tl.addStretch(); tl.addWidget(QLabel(tr("Anwendung:")))
        self.prof_combo = QComboBox(); self.prof_combo.setMinimumWidth(200); self.prof_combo.addItems(list(self.config["profiles"].keys())); self.prof_combo.currentTextChanged.connect(self.on_profile_changed); tl.addWidget(self.prof_combo); tl.addWidget(self._make_lang_box()); ml.addWidget(top)
        self.tab_stack = QStackedWidget(); self.tab_stack.addWidget(self.build_mouse_tab()); self.tab_stack.addWidget(self.build_haptic_tab()); self.tab_stack.addWidget(self.build_scroll_tab()); self.tab_stack.addWidget(self.build_profiles_tab()); ml.addWidget(self.tab_stack, 1)
        bot = QFrame(); bot.setObjectName("BottomBar"); bot.setFixedHeight(56); bl = QHBoxLayout(bot); bl.setContentsMargins(24, 0, 24, 0); bl.setSpacing(14)
        logo = QPushButton("LiTiO"); logo.setCursor(Qt.CursorShape.PointingHandCursor); logo.setToolTip(tr("Über"))
        logo.setStyleSheet("QPushButton { background: transparent; border: none; font-size: 20px; font-weight: 900; color: #C084FC; padding: 0 4px; } QPushButton:hover { color: #D8B4FE; }")
        logo.clicked.connect(self.open_about_overlay); bl.addWidget(logo); bl.addStretch()
        self.foot_dev_lbl = QLabel(self.active_dev["name"]); self.foot_dev_lbl.setStyleSheet("font-weight: 600;"); bl.addWidget(self.foot_dev_lbl)
        self.foot_pill = DeviceStatusPill(self.active_dev["conn"], self.active_dev["battery"], on_bolt_click=lambda: self.open_dongle_overlay(self.active_dev), on_bt_click=lambda: self.open_bluetooth_overlay(self.active_dev)); bl.addWidget(self.foot_pill)
        ad = QPushButton(tr("GERÄT HINZUFÜGEN")); ad.setObjectName("SecondaryBtn"); ad.clicked.connect(self.open_add_device_overlay); bl.addWidget(ad); ml.addWidget(bot); return w
    def build_mouse_tab(self):
        p = QWidget(); l = QHBoxLayout(p); l.setContentsMargins(24, 18, 24, 18); l.setSpacing(20)
        self.mouse_vis = MouseVisualWidget(self.select_slot); l.addWidget(self.mouse_vis, 3)
        right = QFrame(); right.setObjectName("Card"); right.setFixedWidth(360); rl = QVBoxLayout(right); rl.setContentsMargins(18, 18, 18, 18); rl.setSpacing(10)
        self.slot_title = QLabel(tr("Daumen-Gestentaste")); self.slot_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #C084FC;"); rl.addWidget(self.slot_title)
        self.preset_combo = QComboBox()
        _populate_action_combo(self.preset_combo, SLOT_SHORTCUTS)
        self.preset_combo.currentIndexChanged.connect(lambda i: self.shortcut_edit.setText(self.preset_combo.itemData(i)) if i > 0 else None); rl.addWidget(self.preset_combo)
        self.shortcut_edit = ShortcutRecorderEdit(); self.shortcut_edit.textChanged.connect(lambda x: (self.gest_box.setVisible(x.strip() == "gesture_mode"), self.orbit_box.setVisible(x.strip() == "orbit_ring"))); rl.addWidget(self.shortcut_edit)
        self.orbit_box = QPushButton(tr("⚙ Orbit-Ring konfigurieren…")); self.orbit_box.setObjectName("SecondaryBtn"); self.orbit_box.clicked.connect(self.open_orbit_overlay); self.orbit_box.setVisible(False); rl.addWidget(self.orbit_box)
        self.gest_box = QPushButton(tr("⚙ 4-Wege-Gesten konfigurieren…")); self.gest_box.setObjectName("SecondaryBtn"); self.gest_box.clicked.connect(self.open_gesture_overlay)
        self.gest_values = {"up": "", "down": "", "left": "", "right": "", "click": ""}; self.gest_box.setVisible(False); rl.addWidget(self.gest_box)
        self.wm_class_edit = QLineEdit(); self.wm_class_edit.setPlaceholderText("WM_CLASS (z.B. inkscape, firefox)"); rl.addWidget(self.wm_class_edit)
        sb = QPushButton(tr("Belegung speichern")); sb.setObjectName("AccentBtn"); sb.clicked.connect(self.save_current_slot); rl.addWidget(sb)
        b_all = QPushButton(tr("📋 Für alle Modelle übernehmen")); b_all.setObjectName("SecondaryBtn"); b_all.clicked.connect(self.apply_profiles_to_all_devices); rl.addWidget(b_all)
        self.ov_box = QLabel(""); self.ov_box.setStyleSheet("background-color: #100E15; border-radius: 8px; padding: 10px; font-family: monospace; font-size: 11px; color: #C084FC;"); self.ov_box.setWordWrap(True); rl.addWidget(self.ov_box)
        self.mx4_box = QWidget(); self.mx4_box.setStyleSheet("background: transparent; border: none;")
        ml4 = QVBoxLayout(self.mx4_box); ml4.setContentsMargins(0, 6, 0, 0); ml4.setSpacing(8)
        hlbl = QLabel(tr("Haptik & Druck")); hlbl.setStyleSheet("font-size: 15px; font-weight: 700; color: #C084FC;"); ml4.addWidget(hlbl)
        hc = self.config.get("mx4_haptic", {"level": 60, "pattern": 1, "force": 4646})
        r1 = QHBoxLayout(); self.h_lvl = QSlider(Qt.Orientation.Horizontal); self.h_lvl.setRange(0, 100); self.h_lvl.setValue(hc.get("level", 60))
        self.h_pat = QComboBox(); [self.h_pat.addItem(tr("Muster {i}").format(i=i), i) for i in range(15)]; self.h_pat.setCurrentIndex(hc.get("pattern", 1))
        hb = QPushButton(tr("Test")); hb.setObjectName("SecondaryBtn"); hb.clicked.connect(self._apply_mx4_haptic)
        r1.addWidget(QLabel(tr("Stärke:"))); r1.addWidget(self.h_lvl); r1.addWidget(self.h_pat); r1.addWidget(hb); ml4.addLayout(r1)
        r2 = QHBoxLayout(); self.f_thr = QSlider(Qt.Orientation.Horizontal); self.f_thr.setRange(1000, 8900); self.f_thr.setValue(hc.get("force", 4646))
        self.f_thr.sliderReleased.connect(self._apply_mx4_haptic)
        r2.addWidget(QLabel(tr("Panel-Druck:"))); r2.addWidget(self.f_thr); ml4.addLayout(r2)
        self.mx4_box.setVisible(self.active_dev.get("name") == "MX Master 4"); rl.addWidget(self.mx4_box); rl.addStretch(); l.addWidget(right); return p
    def _apply_mx4_haptic(self):
        lv, pat, frc = self.h_lvl.value(), self.h_pat.currentData(), self.f_thr.value()
        self.config["mx4_haptic"] = {"level": lv, "pattern": pat, "force": frc}
        json.dump(self.config, open(PROFILES_FILE, "w", encoding="utf-8"), indent=2)
        def _send_h():
            import time
            haptic_mx4.set_haptic_level(lv > 0, lv); time.sleep(0.05)
            haptic_mx4.set_force_threshold(frc); time.sleep(0.05)
            haptic_mx4.play_haptic(pat)
        import threading; threading.Thread(target=_send_h, daemon=True).start()

    def open_orbit_overlay(self):
        import orbit_ring, copy
        ov = QFrame(self); ov.setObjectName("SubOv"); ov.setGeometry(0, 0, self.width(), self.height()); ov.setStyleSheet("background-color: rgba(12, 10, 18, 220);")
        card = QFrame(ov); card.setObjectName("Card"); card.setFixedSize(880, 610); card.move((self.width() - 880) // 2, (self.height() - 610) // 2)
        cl = QVBoxLayout(card); cl.setContentsMargins(24, 20, 24, 20); cl.setSpacing(14)
        top_o = QHBoxLayout(); slot_k = self.current_slot
        hdr = QLabel(f"{tr('Orbit-Ring')} — {ACTION_LABELS.get(slot_k, slot_k)}:"); hdr.setStyleSheet("font-size: 16px; font-weight: 700; color: #C084FC; background: transparent;"); top_o.addWidget(hdr)
        op_cb = QComboBox(); op_cb.addItems(list(self.config["profiles"].keys())); op_cb.setCurrentText(self.prof_combo.currentText()); top_o.addWidget(op_cb)
        tpl_cb = QComboBox(); top_o.addWidget(tpl_cb)
        def _get_sys_tpls():
            base = {k: {"slots": copy.deepcopy(v)} for k, v in orbit_ring.ORBIT_TEMPLATES.items()}
            for k, v in self.config.get("system_orbit_templates", {}).items(): base[k] = copy.deepcopy(v)
            return base
        def _refresh_tpl_cb(sel_item=None):
            tpl_cb.blockSignals(True); tpl_cb.clear(); tpl_cb.addItem(tr("Vorlage laden..."), None)
            for k in _get_sys_tpls(): tpl_cb.addItem(k, ("sys", k))
            for k in self.config.get("user_orbit_templates", {}): tpl_cb.addItem(f"★ {k}", ("user", k))
            if sel_item:
                idx = next((i for i in range(tpl_cb.count()) if tpl_cb.itemData(i) == sel_item), 0)
                tpl_cb.setCurrentIndex(idx)
            tpl_cb.blockSignals(False)
            cur_d = tpl_cb.currentData()
            del_tpl_b.setEnabled(bool(cur_d and cur_d[0] == "user"))
        save_tpl_b = QPushButton("💾"); save_tpl_b.setObjectName("SecondaryBtn"); save_tpl_b.setFixedWidth(36); save_tpl_b.setToolTip(tr("Vorlage speichern / überschreiben")); top_o.addWidget(save_tpl_b)
        del_tpl_b = QPushButton("🗑️"); del_tpl_b.setObjectName("SecondaryBtn"); del_tpl_b.setFixedWidth(36); del_tpl_b.setToolTip(tr("Eigene Orbit-Vorlage löschen (Systemvorlagen geschützt)")); top_o.addWidget(del_tpl_b)
        _refresh_tpl_cb()
        rst_b = QPushButton(tr("Global nutzen")); rst_b.setObjectName("SecondaryBtn"); top_o.addWidget(rst_b); cl.addLayout(top_o)
        def _get_slots(pn):
            pd = self.config["profiles"].get(pn, {})
            raw = pd.get("orbit_rings", {}).get(slot_k) or pd.get("orbit_ring") or self.config["profiles"].get("Global (Standard)", {}).get("orbit_rings", {}).get(slot_k)
            s = copy.deepcopy(raw if raw else self.config.get("orbit_rings", {}).get(slot_k) or self.config.get("orbit_ring", orbit_ring.DEFAULT_SLOTS))
            while len(s) < 8: s.append({"icon": "vec:star", "label": "", "action": ""})
            return s
        slots = _get_slots(op_cb.currentText())
        body = QHBoxLayout(); body.setSpacing(24)
        ctrl = QVBoxLayout(); ctrl.setSpacing(10)
        dirs = [tr("↑ Oben"), tr("↗ Oben-Rechts"), tr("→ Rechts"), tr("↘ Unten-Rechts"), tr("↓ Unten"), tr("↙ Unten-Links"), tr("← Links"), tr("↖ Oben-Links")]
        dlbl = QLabel(f"Bubble 1: {tr('↑ Oben')}"); dlbl.setStyleSheet("color: #E8E3F2; font-weight: 600; background: transparent;"); ctrl.addWidget(dlbl)
        r_top = QHBoxLayout(); ic_cb = QComboBox(); ic_cb.setFixedWidth(78)
        for vk, vlbl in orbit_ring.VEC_ICONS:
            pm = QPixmap(22, 22); pm.fill(Qt.GlobalColor.transparent); qp = QPainter(pm); qp.setRenderHint(QPainter.RenderHint.Antialiasing)
            orbit_ring.draw_orbit_icon(qp, QRectF(0, 0, 22, 22), vk, QColor("#E9D5FF"), 16); qp.end()
            ic_cb.addItem(QIcon(pm), "", vk); ic_cb.setItemData(ic_cb.count()-1, vlbl, Qt.ItemDataRole.ToolTipRole)
        ie = QLineEdit(next(iter(slots)).get("icon", "vec:star")); ie.setFixedWidth(88); ie.setPlaceholderText("vec:...")
        ic_cb.currentIndexChanged.connect(lambda idx: ie.setText(ic_cb.itemData(idx) or ic_cb.itemText(idx))); r_top.addWidget(ic_cb)
        le = QLineEdit(next(iter(slots)).get("label", "")); le.setPlaceholderText(tr("Beschriftung"))
        r_top.addWidget(ie); r_top.addWidget(le); ctrl.addLayout(r_top)
        ic_cb.setToolTip(tr("Passendes Symbol aus der Liste wählen")); ie.setToolTip(tr("Eigenes Emoji oder Zeichen eingeben")); le.setToolTip(tr("Beschriftung der Bubble im Orbit-Ring"))
        pre = QComboBox(); pre.setToolTip(tr("Vordefinierte Aktion auswählen"))
        _populate_action_combo(pre, SUB_PRESET_SHORTCUTS, is_bubble=True)
        ctrl.addWidget(pre); ae = ShortcutRecorderEdit(); ae.setToolTip(tr("Klicken und Tastenkombination drücken oder Befehl eingeben"))
        init_act = next(iter(slots)).get("action", ""); ae.setText(init_act)
        ctrl.addWidget(ae)
        clbl = QLabel(tr("Mitte / Halten (ohne Bubble):")); clbl.setStyleSheet("color: #B4A8C8; font-size: 12px; background: transparent;"); ctrl.addWidget(clbl)
        crow = QHBoxLayout(); ce_cb = QComboBox(); [ce_cb.addItem(l, v) for l, v in [(tr("Vorlage..."), ""), (tr("Strg halten (Zoom)"), "Control_L"), (tr("Leertaste (Verschieben)"), "space"), (tr("Umschalt halten"), "Shift_L"), (tr("Alt halten"), "Alt_L")]]
        ce = QLineEdit(); ce.setPlaceholderText("z. B. Control_L oder space")
        _pd0 = self.config["profiles"].get(op_cb.currentText(), {})
        init_c = _pd0.get("orbit_centers", {}).get(slot_k) or _pd0.get("orbit_center") or (self.config.get("orbit_centers", {}).get(slot_k, "") if op_cb.currentText() == "Global (Standard)" else "")
        ce.setText(init_c); _ci0 = ce_cb.findData(init_c); ce_cb.setCurrentIndex(_ci0 if _ci0 >= 0 else 0)
        ce_cb.currentIndexChanged.connect(lambda i: ce.setText(ce_cb.itemData(i)) if i > 0 else None)
        crow.addWidget(ce_cb); crow.addWidget(ce); ctrl.addLayout(crow)
        tip_lbl = QLabel(""); tip_lbl.setWordWrap(True); tip_lbl.setStyleSheet("color: #C084FC; font-size: 11px; font-style: italic; background: transparent;"); ctrl.addWidget(tip_lbl)
        wm_row = QHBoxLayout(); wm_lbl = QLabel(tr("Mausrad bei Hover:")); wm_lbl.setStyleSheet("color: #B4A8C8; font-size: 12px; background: transparent;")
        wm_cb = QComboBox()
        for wl, wv in [(tr("Freilauf (schnelles Durchziehen)"), "freespin"), (tr("Raste (präzise Schritte)"), "ratchet"), (tr("Nativ (unverändert)"), "native")]:
            wm_cb.addItem(wl, wv)
        wm_row.addWidget(wm_lbl); wm_row.addWidget(wm_cb, 1); ctrl.addLayout(wm_row)
        sp_col_btn = QPushButton(tr("🎨 Farbgebung...")); sp_col_btn.setObjectName("SecondaryBtn"); wm_row.addWidget(sp_col_btn)
        def _open_sp_color():
            it = slots[pad.sel]; snap_it = copy.deepcopy(it); act_s = it.get("action", "")
            is_vol = act_s in ("XF86AudioMute", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "fine_vol_up", "fine_vol_down", "sys_sound")
            is_pwr = act_s in ("power_profile_cycle", "sys_power")
            is_med = (act_s == "sys_media")
            is_skip = (act_s == "sys_track_skip")
            h_dlg = 568 if is_vol else (445 if is_pwr else (430 if (is_med or is_skip) else 340))
            sub = QFrame(ov); sub.setObjectName("SubOv"); sub.setGeometry(0, 0, ov.width(), ov.height()); sub.paintEvent = lambda ev, w=sub: QPainter(w).fillRect(w.rect(), QColor(10, 8, 16, 215))
            sc = QFrame(sub); sc.setObjectName("Card"); sc.setFixedSize(650, h_dlg); sc.move((ov.width()-650)//2, (ov.height()-h_dlg)//2)
            sl_v = QVBoxLayout(sc); sl_v.setContentsMargins(20, 16, 20, 16); sl_v.setSpacing(10)
            st = QLabel(tr("Farbgebung: Bubble/Gauge")); st.setStyleSheet("font-size: 15px; font-weight: 700; color: #C084FC; background: transparent;"); sl_v.addWidget(st)
            sb_h = QHBoxLayout(); sb_h.setSpacing(18); prv = orbit_ring.SpecialBubblePreview(it, hex_ed.text().strip()); prv.setStyleSheet("background-color: #120F1A; border-radius: 18px;"); sb_h.addWidget(prv)
            sr = QVBoxLayout(); sr.setSpacing(6); eds = []
            def _mk_row(title, key, def_hex):
                lb = QLabel(tr(title)); lb.setStyleSheet("color: #B4A8C8; font-size: 12px; background: transparent;"); sr.addWidget(lb)
                rw = QHBoxLayout(); cur_v = it.get(key) or def_hex
                ed = QLineEdit(cur_v); ed.setPlaceholderText(def_hex); ed.setMaxLength(9); rw.addWidget(ed, 1); eds.append((ed, key, def_hex))
                ed.textChanged.connect(lambda v, k=key: (it.update({k: v.strip()}), prv.update(), pad.update()))
                b_c = QPushButton("🎨 " + tr("Wählen")); b_c.setMinimumWidth(110); b_c.setToolTip(tr("Farbwähler & Pipette öffnen")); b_c.setObjectName("SecondaryBtn")
                def _open_cd(checked=False, e=ed, d_hx=def_hex):
                    ic = orbit_ring._parse_hex_rgba(e.text()) or orbit_ring._parse_hex_rgba(d_hx) or QColor("#A855F7"); box = []
                    gc = f"import gi;gi.require_version('Gtk','3.0');from gi.repository import Gtk,Gdk;Gtk.init([]);cp=Gtk.CssProvider();cp.load_from_data(b'window,dialog{{background-color:#161221;color:#EDE8F5;}}headerbar{{background:#120E1A;color:#C084FC;border-bottom:1px solid #2D2640;}}entry{{background:#221C30;color:#FFFFFF;border:1px solid #3A334F;border-radius:8px;padding:6px;}}button{{background:#252133;color:#E8E3F2;border:1px solid #3A334F;border-radius:8px;padding:7px 14px;font-weight:600;}}button:hover{{background:#322C45;}}button.suggested-action{{background:#9333EA;color:#FFFFFF;border:none;font-weight:700;}}button.suggested-action:hover{{background:#A855F7;}}');Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),cp,800);dlg=Gtk.ColorChooserDialog(title='LiTiO Farbauswahl');dlg.set_use_alpha(True);dlg.set_keep_above(True);dlg.set_property('show-editor',True);c=Gdk.RGBA({ic.red()/255.0:.6f},{ic.green()/255.0:.6f},{ic.blue()/255.0:.6f},{ic.alpha()/255.0:.6f});dlg.set_rgba(c);dlg.show_all();dlg.set_rgba(c);dlg.present();res=dlg.run();rc=dlg.get_rgba();dlg.destroy();print(f'#{{int(round(rc.red*255)):02X}}{{int(round(rc.green*255)):02X}}{{int(round(rc.blue*255)):02X}}{{int(round(rc.alpha*255)):02X}}' if res==Gtk.ResponseType.OK else '')"
                    def _worker():
                        res = subprocess.run([sys.executable if __import__("importlib.util").util.find_spec("gi") else "/usr/bin/python3", "-c", gc], capture_output=True, text=True)
                        box.append((res.stdout.strip(), res.stderr.strip()))
                    threading.Thread(target=_worker, daemon=True).start()
                    tm = QTimer(self); tm.timeout.connect(lambda: (tm.stop(), e.setText(box[0][0]) if box[0][0] else None) if box else None); tm.start(60)
                b_c.clicked.connect(_open_cd); rw.addWidget(b_c); sr.addLayout(rw); return ed
            def_glow_c = orbit_ring._special_bubble_glow(act_s)
            def_glow_hx = f"#{def_glow_c.red():02X}{def_glow_c.green():02X}{def_glow_c.blue():02X}" if def_glow_c else "#A855F7"
            if is_skip:
                _mk_row("Lichtkranz-Farbe (Hover-Outline / #RRGGBBAA):", "skip_ring_color", "#06B6D4")
                _mk_row("Leuchtpunkt-Farbe (Skip-Indikator / #RRGGBBAA):", "skip_dot_color", "#F43F5E")
            elif is_med:
                _mk_row("Ring-Farbe 1 (Vorwärts / #RRGGBBAA):", "seek_color_1", "#06B6D4")
                _mk_row("Ring-Farbe 2 (Rückwärts / #RRGGBBAA):", "seek_color_2", "#EC4899")
            elif is_pwr:
                _mk_row("Stufe 1 · Energiesparen (#RRGGBBAA):", "pwr_low_color", "#22C55E")
                _mk_row("Stufe 2 · Ausbalanciert (#RRGGBBAA):", "pwr_mid_color", "#EAB308")
                _mk_row("Stufe 3 · Höchstleistung (#RRGGBBAA):", "pwr_high_color", "#EF4444")
            else:
                _mk_row("Balken & Glow-Outline (#RRGGBBAA):" if orbit_ring.get_bubble_wheel_class(act_s)[1] else "Glow-Outline bei Hover (#RRGGBBAA):", "glow_color", def_glow_hx)
            _mk_row("Bubble-Füllung / Hintergrund (#RRGGBBAA):", "fill_color", "#9333EA")
            od_cb = None; spk_cb = None; od_rat_cb = None
            if is_vol:
                od_cb = QCheckBox(tr("⚡ Overdrive-Effekt (> 100 %) aktivieren")); od_cb.setChecked(it.get("overdrive_enabled", True))
                od_cb.toggled.connect(lambda v: (it.update({"overdrive_enabled": v}), prv.update(), pad.update())); sr.addWidget(od_cb)
                _mk_row("Overdrive-Farbe (> 100 %, #RRGGBBAA):", "overdrive_color", "#FF1EAD")
                _mk_row("Bubble-Hover bei Overdrive (> 100 %, #RRGGBBAA):", "overdrive_bubble_color", "#FF1EAD")
                spk_cb = QCheckBox(tr("✨ Funken-Effekt (Sparkle) an der Spitze")); spk_cb.setChecked(it.get("overdrive_sparkle", True))
                spk_cb.toggled.connect(lambda v: (it.update({"overdrive_sparkle": v}), prv.update(), pad.update())); sr.addWidget(spk_cb)
                od_rat_cb = QCheckBox(tr("🔒 Bei Overdrive (> 100 %) einrasten")); od_rat_cb.setChecked(it.get("overdrive_ratchet", False))
                od_rat_cb.toggled.connect(lambda v: it.update({"overdrive_ratchet": v})); sr.addWidget(od_rat_cb)
            rs_b = QPushButton(tr("Standardfarben wiederherstellen")); rs_b.setObjectName("SecondaryBtn")
            def _reset_cols():
                for e, k, d_hx in eds: it.pop(k, None); e.setText(d_hx)
                if od_cb: od_cb.setChecked(True)
                if spk_cb: spk_cb.setChecked(True)
                if od_rat_cb: od_rat_cb.setChecked(False)
            rs_b.clicked.connect(_reset_cols); sr.addWidget(rs_b); sr.addStretch()
            sb_h.addLayout(sr, 1); sl_v.addLayout(sb_h)
            def _cancel_sp():
                it.clear(); it.update(snap_it); pad.update(); sub.deleteLater()
            sub._on_esc = _cancel_sp
            brow_sp = QHBoxLayout(); brow_sp.addStretch()
            cn_b = QPushButton(tr("Abbrechen")); cn_b.setObjectName("SecondaryBtn"); cn_b.clicked.connect(_cancel_sp); brow_sp.addWidget(cn_b)
            ok_b = QPushButton(tr("Fertig")); ok_b.setObjectName("AccentBtn"); ok_b.clicked.connect(sub.deleteLater); brow_sp.addWidget(ok_b)
            sl_v.addLayout(brow_sp); sub.show()
        sp_col_btn.clicked.connect(_open_sp_color)
        def _upd_tip(act_s, cur_slot=None):
            sp_info = orbit_ring.get_bubble_wheel_class(act_s)[1]
            is_sp = bool(sp_info)
            wm_lbl.setVisible(is_sp); wm_cb.setVisible(is_sp); sp_col_btn.setVisible(True)
            if is_sp:
                d_wm = (cur_slot or {}).get("wheel_mode") or ("ratchet" if sp_info.get("ratchet") else "freespin")
                wi = wm_cb.findData(d_wm)
                wm_cb.blockSignals(True); wm_cb.setCurrentIndex(wi if wi >= 0 else 0); wm_cb.blockSignals(False)
            if act_s in ("XF86AudioMute", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "fine_vol_up", "fine_vol_down", "sys_sound"):
                tip_lbl.setText(tr("💡 Scrollrad-Steuerung: Im Orbit auf dieser Bubble schweben & drehen regelt die Lautstärke live."))
            elif act_s in ("mic_mute", "mic_vol_up", "mic_vol_down"):
                tip_lbl.setText(tr("💡 Scrollrad-Steuerung: Im Orbit auf dieser Bubble schweben & drehen regelt den Mikrofon-Pegel live."))
            elif act_s in ("XF86MonBrightnessUp", "XF86MonBrightnessDown", "sys_display"):
                tip_lbl.setText(tr("💡 Scrollrad-Steuerung: Im Orbit auf dieser Bubble schweben & drehen regelt die Helligkeit live."))
            elif act_s == "orbit_pin":
                tip_lbl.setText(tr("💡 Klick heftet den Orbit an: Er lässt sich frei verschieben und bleibt beim Auslösen von Bubbles offen."))
            elif act_s == "sys_media":
                tip_lbl.setText(tr("💡 Scrollrad-Steuerung: Im Orbit auf dieser Bubble schweben & drehen spult Audio/Video vorwärts und zurück."))
            elif act_s == "sys_track_skip":
                tip_lbl.setText(tr("💡 Rast-Rad-Steuerung: Aktiviert die Scrollrad-Rastung bei Hover – hoch springt einen Track vor, runter einen zurück."))
            elif act_s in ("power_profile_cycle", "sys_power"):
                tip_lbl.setText(tr("💡 Scrollrad-Steuerung: Im Orbit auf dieser Bubble schweben & drehen schaltet das Energieprofil um."))
            else: tip_lbl.setText("")
        _upd_tip(init_act, next(iter(slots)))
        def _get_style(pn):
            pd = self.config["profiles"].get(pn, {}); gp = self.config["profiles"].get("Global (Standard)", {})
            st = pd.get("orbit_styles", {}).get(slot_k) or gp.get("orbit_styles", {}).get(slot_k) or {}
            return {
                "show_labels": st.get("show_labels", pd.get("orbit_show_labels", gp.get("orbit_show_labels", self.config.get("orbit_show_labels", True)))),
                "show_osd": st.get("show_osd", pd.get("orbit_show_osd", gp.get("orbit_show_osd", self.config.get("orbit_show_osd", True)))),
                "sys_color": st.get("sys_color", pd.get("orbit_sys_color", gp.get("orbit_sys_color", self.config.get("orbit_sys_color", False)))),
                "custom_color": st.get("custom_color", pd.get("orbit_custom_color", gp.get("orbit_custom_color", self.config.get("orbit_custom_color", "")))),
            }
        init_st = _get_style(op_cb.currentText())
        chk_lbl = QCheckBox(tr("Beschriftungen unter Bubbles anzeigen")); chk_lbl.setChecked(init_st["show_labels"])
        chk_osd = QCheckBox(tr("System-OSD zusätzlich anzeigen")); chk_osd.setChecked(init_st["show_osd"])
        chk_col = QCheckBox(tr("Farbintegration System")); chk_col.setChecked(init_st["sys_color"])
        hr = QHBoxLayout(); hl = QLabel(tr("Eigene Farbe (HEX / Alpha):")); hl.setStyleSheet("color: #B4A8C8; font-size: 12px; background: transparent;"); hex_ed = QLineEdit(init_st["custom_color"]); hex_ed.setPlaceholderText("#RRGGBBAA"); hex_ed.setMaxLength(9); hex_ed.setFixedWidth(140); hr.addWidget(hl); hr.addWidget(hex_ed); hr.addStretch(); ctrl.addWidget(chk_lbl); ctrl.addWidget(chk_osd); ctrl.addWidget(chk_col); ctrl.addLayout(hr); ctrl.addStretch()
        def _fill_presets(pn):
            pre.blockSignals(True); pre.clear()
            plist = next((v for k, v in orbit_ring.APP_ORBIT_PRESETS.items() if k in pn.lower()), SUB_PRESET_SHORTCUTS)
            _populate_action_combo(pre, [(tr(l), s) for l, s in plist], is_bubble=True)
            idx = pre.findData(ae.text()); pre.setCurrentIndex(idx if idx > 0 else 0); pre.blockSignals(False)
        _fill_presets(op_cb.currentText())
        def _pick(i):
            dlbl.setText(f"Bubble {i+1}: {tr(dirs[i])}")
            ie.blockSignals(True); le.blockSignals(True); ae.blockSignals(True)
            ie.setText(slots[i].get("icon", "•")); le.setText(slots[i].get("label", "")); ae.setText(slots[i].get("action", ""))
            idx = pre.findData(slots[i].get("action", "")); pre.blockSignals(True); pre.setCurrentIndex(idx if idx > 0 else 0); pre.blockSignals(False)
            ie.blockSignals(False); le.blockSignals(False); ae.blockSignals(False); _upd_tip(slots[i].get("action", ""), slots[i])
        pad = orbit_ring.OrbitVisualPad(slots, _pick, chk_lbl.isChecked(), chk_col.isChecked(), hex_ed.text().strip()); body.addWidget(pad)
        chk_col.toggled.connect(lambda v: (setattr(pad, "use_sys_color", v), pad.update())); hex_ed.textChanged.connect(lambda v: (setattr(pad, "custom_color", v.strip()), pad.update()))
        chk_lbl.toggled.connect(lambda v: (setattr(pad, "show_labels", v), pad.update()))
        ie.textChanged.connect(lambda v: (slots[pad.sel].update({"icon": v}), pad.update()))
        le.textChanged.connect(lambda v: (slots[pad.sel].update({"label": v}), pad.update()))
        ae.textChanged.connect(lambda v: (slots[pad.sel].update({"action": v}), _upd_tip(v, slots[pad.sel]), pad.refresh_gauge()))
        wm_cb.currentIndexChanged.connect(lambda i: slots[pad.sel].update({"wheel_mode": wm_cb.itemData(i)}))
        pre.currentIndexChanged.connect(lambda i: (ae.setText(pre.itemData(i)), ie.setText("vec:track_skip") if pre.itemData(i) == "sys_track_skip" else None) if i > 0 else None)
        body.addLayout(ctrl, 1); cl.addLayout(body)
        br = QHBoxLayout(); br.addStretch()
        def _reload_prof(pn):
            slots[:] = _get_slots(pn); pad.slots = slots; pad.update(); _fill_presets(pn); _pick(pad.sel)
            _pdn = self.config["profiles"].get(pn, {})
            cv = _pdn.get("orbit_centers", {}).get(slot_k) or _pdn.get("orbit_center") or (self.config.get("orbit_centers", {}).get(slot_k, "") if pn == "Global (Standard)" else "")
            ce.setText(cv); _cin = ce_cb.findData(cv); ce_cb.setCurrentIndex(_cin if _cin >= 0 else 0); st_n = _get_style(pn); chk_lbl.setChecked(st_n["show_labels"]); chk_osd.setChecked(st_n["show_osd"]); chk_col.setChecked(st_n["sys_color"]); hex_ed.setText(st_n["custom_color"])
        def _apply_tpl(idx):
            data = tpl_cb.itemData(idx)
            del_tpl_b.setEnabled(bool(data and data[0] == "user"))
            if not data: return
            kind, tname = data
            td = (_get_sys_tpls() if kind == "sys" else self.config.get("user_orbit_templates", {})).get(tname, {})
            slots[:] = copy.deepcopy(td.get("slots", orbit_ring.DEFAULT_SLOTS))
            if "center" in td: ce.setText(td.get("center", ""))
            if "show_labels" in td: chk_lbl.setChecked(td.get("show_labels", True))
            if "show_osd" in td: chk_osd.setChecked(td.get("show_osd", True))
            if "sys_color" in td: chk_col.setChecked(td.get("sys_color", False))
            if "custom_color" in td: hex_ed.setText(td.get("custom_color", ""))
            pad.slots = slots; pad.update(); _pick(pad.sel)
        def _save_user_tpl():
            cur_d = tpl_cb.currentData(); def_nm = cur_d[1] if cur_d else ""
            tname, ok = self._ask_text(tr("Orbit-Vorlage speichern"), tr("Name (Systemvorlagen-Name = Systemvorlage anpassen, neuer Name = eigene Vorlage):"), default=def_nm)
            if ok and tname.strip():
                nm = tname.strip(); payload = {"slots": copy.deepcopy(slots), "center": ce.text().strip(), "show_labels": chk_lbl.isChecked(), "show_osd": chk_osd.isChecked(), "sys_color": chk_col.isChecked(), "custom_color": hex_ed.text().strip()}
                if nm in _get_sys_tpls():
                    self.config.setdefault("system_orbit_templates", {})[nm] = payload; sel = ("sys", nm)
                else:
                    self.config.setdefault("user_orbit_templates", {})[nm] = payload; sel = ("user", nm)
                self._save_cfg(); _refresh_tpl_cb(sel); self._show_toast(tr("✓ Vorlage „{n}“ gespeichert.").format(n=nm))
        def _del_user_tpl():
            cur_d = tpl_cb.currentData(); ut = self.config.get("user_orbit_templates", {})
            if not cur_d or cur_d[0] != "user" or cur_d[1] not in ut: return
            tname = cur_d[1]
            if self._ask_confirm(tr("Orbit-Vorlage löschen"), tr("Eigene Vorlage „{n}“ wirklich löschen?").format(n=tname)):
                ut.pop(tname, None); self._save_cfg(); _refresh_tpl_cb(None); self._show_toast(tr("✓ Vorlage „{n}“ gelöscht.").format(n=tname))
        save_tpl_b.clicked.connect(_save_user_tpl); del_tpl_b.clicked.connect(_del_user_tpl)
        def _reset_glob():
            pn = op_cb.currentText()
            if pn != "Global (Standard)":
                self.config["profiles"][pn].get("orbit_rings", {}).pop(slot_k, None)
                self.config["profiles"][pn].pop("orbit_ring", None); _reload_prof(pn)
        op_cb.currentTextChanged.connect(_reload_prof); tpl_cb.currentIndexChanged.connect(_apply_tpl); rst_b.clicked.connect(_reset_glob)
        def _save():
            pn = op_cb.currentText()
            trg = self.config["profiles"][pn]
            trg.setdefault("orbit_rings", {})[slot_k] = slots
            trg.setdefault("orbit_centers", {})[slot_k] = ce.text().strip()
            gp = self.config["profiles"].setdefault("Global (Standard)", {})
            st_obj = {"show_labels": chk_lbl.isChecked(), "show_osd": chk_osd.isChecked(), "sys_color": chk_col.isChecked(), "custom_color": hex_ed.text().strip()}
            trg.setdefault("orbit_styles", {})[slot_k] = copy.deepcopy(st_obj)
            self.config.setdefault("orbit_styles", {})[slot_k] = copy.deepcopy(st_obj)
            if pn == "Global (Standard)":
                self.config["orbit_rings"] = copy.deepcopy(gp.get("orbit_rings", {})); self.config["orbit_centers"] = copy.deepcopy(gp.get("orbit_centers", {}))
            trg.setdefault("buttons", {})[slot_k] = "orbit_ring"
            self._save_cfg()
            if hasattr(self, "on_slot_selected"): self.on_slot_selected(slot_k)
            ov.deleteLater()
            self._show_toast(tr("✓ Orbit für „{t}“ übernommen.").format(t=ACTION_LABELS.get(slot_k, slot_k)))
        sb = QPushButton(tr("Für „{t}“ übernehmen").format(t=ACTION_LABELS.get(slot_k, slot_k))); sb.setObjectName("AccentBtn"); sb.clicked.connect(_save)
        cb = QPushButton(tr("Abbrechen")); cb.setObjectName("SecondaryBtn"); cb.clicked.connect(ov.deleteLater)
        br.addWidget(cb); br.addWidget(sb); cl.addLayout(br); ov.show()

    def open_gesture_overlay(self):
        ov = QFrame(self); ov.setGeometry(0, 0, self.width(), self.height()); ov.setStyleSheet("background-color: rgba(12, 10, 18, 215);")
        card = QFrame(ov); card.setObjectName("Card"); card.setFixedSize(740, 436); card.move((self.width() - 740) // 2, (self.height() - 436) // 2)
        cl = QVBoxLayout(card); cl.setContentsMargins(24, 20, 24, 20); cl.setSpacing(14)
        hdr = QLabel(f"{tr('4-Wege-Gesten')} — {ACTION_LABELS.get(self.current_slot, self.current_slot)}"); hdr.setStyleSheet("font-size: 17px; font-weight: 700; color: #C084FC; background: transparent;"); cl.addWidget(hdr)
        body = QHBoxLayout(); body.setSpacing(24); pad = GestureVisualPad(lambda d: _sel(d)); pad.model = self.mouse_vis.model; pad.set_values(self.gest_values); body.addWidget(pad)
        ctrl = QVBoxLayout(); ctrl.setSpacing(10); dlbl = QLabel(f"{tr('Richtung')} {tr('↑ Hoch')}:"); dlbl.setStyleSheet("color: #E8E3F2; font-weight: 600; background: transparent;"); ctrl.addWidget(dlbl)
        pre = QComboBox()
        _populate_action_combo(pre, GESTURE_SHORTCUTS)
        ctrl.addWidget(pre); ded = ShortcutRecorderEdit(); ctrl.addWidget(ded); ctrl.addStretch(); body.addLayout(ctrl, 1); cl.addLayout(body)
        names = {"up": tr("↑ Hoch"), "down": tr("↓ Runter"), "left": tr("← Links"), "right": tr("→ Rechts"), "click": "● Klick (ohne Bewegung)"}
        def _sel(d): dlbl.setText(f"{tr('Richtung')} {names.get(d, d)}:"); gv = self.gest_values.get(d, ""); gi = pre.findData(gv); pre.blockSignals(True); pre.setCurrentIndex(gi if gi > 0 else 0); pre.blockSignals(False); ded.blockSignals(True); ded.setText(gv); ded.blockSignals(False)
        _sel("up")
        def _chg(txt): self.gest_values[pad.sel_dir] = txt.strip(); pad.set_values(self.gest_values)
        pre.currentIndexChanged.connect(lambda i: ded.setText(pre.itemData(i)) if i > 0 else None); ded.textChanged.connect(_chg); _sel(pad.sel_dir)
        foot = QHBoxLayout(); foot.addStretch(); no_b = QPushButton(tr("Abbrechen")); no_b.setObjectName("SecondaryBtn"); no_b.clicked.connect(ov.deleteLater); foot.addWidget(no_b); ok_b = QPushButton(tr("Speichern")); ok_b.setObjectName("AccentBtn"); ok_b.clicked.connect(lambda: (self.save_current_slot(), ov.deleteLater())); foot.addWidget(ok_b); cl.addLayout(foot); ov.show()
    def build_scroll_tab(self):
        p = QWidget(); l = QVBoxLayout(p); l.setContentsMargins(28, 24, 28, 24); c = QFrame(); c.setObjectName("Card"); cl = QVBoxLayout(c); cl.setContentsMargins(24, 22, 24, 22); cl.setSpacing(16)
        h = QLabel(tr("Zeigen & Scrollen")); h.setStyleSheet("font-size: 17px; font-weight: 700; color: #C084FC;"); cl.addWidget(h)
        dpi_val = int(self.config.get("dpi", 1200))
        self.dpi_lbl = QLabel(tr("Zeigergeschwindigkeit (DPI): {v} DPI").format(v=dpi_val)); self.dpi_lbl.setStyleSheet("font-weight: 600;"); cl.addWidget(self.dpi_lbl)
        self.dpi_slider = QSlider(Qt.Orientation.Horizontal); self.dpi_slider.setRange(400, 4000); self.dpi_slider.setSingleStep(100); self.dpi_slider.setValue(dpi_val)
        self.dpi_slider.valueChanged.connect(lambda v: self.dpi_lbl.setText(tr("Zeigergeschwindigkeit (DPI): {v} DPI").format(v=v))); cl.addWidget(self.dpi_slider)
        ss_val = int(self.config.get("smartshift", {}).get("threshold", 15))
        self.ss_lbl = QLabel(tr("SmartShift Freilauf-Schwelle: {v}").format(v=ss_val)); self.ss_lbl.setStyleSheet("font-weight: 600;"); cl.addWidget(self.ss_lbl)
        self.ss_slider = QSlider(Qt.Orientation.Horizontal); self.ss_slider.setRange(5, 50); self.ss_slider.setValue(ss_val)
        self.ss_slider.valueChanged.connect(lambda v: self.ss_lbl.setText(tr("SmartShift Freilauf-Schwelle: {v}").format(v=v))); cl.addWidget(self.ss_slider)
        tq_val = max(10, min(100, round(int(self.config.get("smartshift", {}).get("torque", 50)) / 10) * 10))
        self.tq_lbl = QLabel(tr("Scrollrad-Widerstand (Raster-Drehmoment): {v}%").format(v=tq_val)); self.tq_lbl.setStyleSheet("font-weight: 600;"); cl.addWidget(self.tq_lbl)
        self.tq_slider = QSlider(Qt.Orientation.Horizontal); self.tq_slider.setRange(1, 10); self.tq_slider.setTickInterval(1); self.tq_slider.setTickPosition(QSlider.TickPosition.TicksBelow); self.tq_slider.setValue(tq_val // 10)
        self.tq_slider.valueChanged.connect(lambda v: self.tq_lbl.setText(tr("Scrollrad-Widerstand (Raster-Drehmoment): {v}%").format(v=v * 10))); cl.addWidget(self.tq_slider)
        self.inv_scroll_cb = QCheckBox(tr("Natürliches Scrollen (Scrollrad-Richtung invertieren)")); self.inv_scroll_cb.setChecked(bool(self.config.get("invert_scroll", False))); cl.addWidget(self.inv_scroll_cb)
        self.hw_btn = QPushButton(tr("Einstellungen übernehmen & in Hardware schreiben").replace("&", "&&")); self.hw_btn.setObjectName("AccentBtn"); self.hw_btn.clicked.connect(self.apply_hw); cl.addWidget(self.hw_btn); cl.addStretch(); l.addWidget(c); return p
    def build_profiles_tab(self):
        p = QWidget(); l = QVBoxLayout(p); l.setContentsMargins(28, 24, 28, 24); c = QFrame(); c.setObjectName("Card"); cl = QVBoxLayout(c); cl.setContentsMargins(24, 22, 24, 22); cl.setSpacing(14)
        h = QLabel(tr("Anwendungs-Profile & Import / Export")); h.setStyleSheet("font-size: 17px; font-weight: 700; color: #C084FC;"); cl.addWidget(h)
        self.prof_list = QListWidget(); self.prof_list.addItems(list(self.config["profiles"].keys())); cl.addWidget(self.prof_list)
        r1 = QHBoxLayout()
        ab = QPushButton(tr("+ Neues Profil")); ab.setObjectName("AccentBtn"); ab.clicked.connect(self.add_profile); r1.addWidget(ab)
        self.pick_win_btn = QPushButton(tr("⊕ Fensterklasse per Klick erfassen")); self.pick_win_btn.setObjectName("SecondaryBtn"); self.pick_win_btn.clicked.connect(self.start_window_pick); r1.addWidget(self.pick_win_btn)
        dp = QPushButton(tr("Duplizieren")); dp.setObjectName("SecondaryBtn"); dp.clicked.connect(self.dup_profile); r1.addWidget(dp); cl.addLayout(r1)
        r2 = QHBoxLayout()
        ex = QPushButton("↓ Profil exportieren (.json)"); ex.setObjectName("SecondaryBtn"); ex.clicked.connect(self.export_profile); r2.addWidget(ex)
        im = QPushButton("↑ Profil importieren (.json)"); im.setObjectName("SecondaryBtn"); im.clicked.connect(self.import_profile); r2.addWidget(im)
        db = QPushButton(tr("Profil löschen")); db.setObjectName("SecondaryBtn"); db.clicked.connect(self.del_profile); r2.addWidget(db); cl.addLayout(r2)
        l.addWidget(c); return p
    def save_hover_cfg(self, *_):
        if getattr(self, "_loading_hover", False): return
        pd = self.config["profiles"][self.prof_combo.currentText()]
        pd["hover_haptic"] = {"enabled": self.hover_en.isChecked(), "buttons": self.h_btn.isChecked(), "tabs": self.h_tab.isChecked(), "links": self.h_lnk.isChecked(), "pattern": self.hv_pat.currentData(), "level": self.hv_lvl.value() if hasattr(self, "hv_lvl") else 25}
        json.dump(self.config, open(PROFILES_FILE, "w", encoding="utf-8"), indent=2)

    def build_haptic_tab(self):
        import shutil, haptic_mx4
        w = QWidget(); lay = QHBoxLayout(w); lay.setContentsMargins(28, 22, 28, 22); lay.setSpacing(20)
        c1 = QFrame(); c1.setObjectName("Card"); l1 = QVBoxLayout(c1); l1.setContentsMargins(20, 18, 20, 18); l1.setSpacing(12)
        h1 = QLabel(tr("Haptisches UI-Feedback (Hover)")); h1.setStyleSheet("font-size: 16px; font-weight: 700; color: #C084FC;"); l1.addWidget(h1)
        d1 = QLabel(tr("Löst beim Überfahren von Bedienelementen im aktiven Profil einen dezenten Mikrotick aus.")); d1.setWordWrap(True); d1.setStyleSheet("color: #B4A8C8;"); l1.addWidget(d1)
        self.hover_en = QCheckBox(tr("Hover-Haptik für aktuelles Profil aktivieren")); self.hover_en.setStyleSheet("color: #E8E3F2; font-weight: 600;"); l1.addWidget(self.hover_en)
        self.h_btn = QCheckBox(tr("Schaltflächen & Toolbar-Icons")); self.h_tab = QCheckBox(tr("Browser-Tabs & Menüs")); self.h_lnk = QCheckBox(tr("Web-Links (z. B. in Firefox)"))
        for cb in (self.h_btn, self.h_tab, self.h_lnk): cb.setStyleSheet("color: #B4A8C8;"); l1.addWidget(cb)
        pr = QHBoxLayout(); pr.addWidget(QLabel(tr("Tick-Muster:"))); self.hv_pat = QComboBox(); [self.hv_pat.addItem(tr("Muster {i}").format(i=i), i) for i in range(15)]; pr.addWidget(self.hv_pat); l1.addLayout(pr)
        for cb in (self.hover_en, self.h_btn, self.h_tab, self.h_lnk): cb.toggled.connect(self.save_hover_cfg)
        self.hv_pat.currentIndexChanged.connect(self.save_hover_cfg)
        sr = QHBoxLayout(); sr.addWidget(QLabel(tr("Hover-Intensität:"))); self.hv_lvl = QSlider(Qt.Orientation.Horizontal); self.hv_lvl.setRange(0, 100); self.hv_lvl.setValue(25)
        self.hv_lvl.sliderReleased.connect(lambda: (self.save_hover_cfg(), haptic_mx4.play_pulse(self.hv_pat.currentData(), self.hv_lvl.value(), self.h_lvl.value())))
        sr.addWidget(self.hv_lvl); l1.addLayout(sr); l1.addStretch(); lay.addWidget(c1, 1)
        c2 = QFrame(); c2.setObjectName("Card"); l2 = QVBoxLayout(c2); l2.setContentsMargins(20, 18, 20, 18); l2.setSpacing(10)
        h2 = QLabel(tr("Mail & Messenger Vibrationsalarm")); h2.setStyleSheet("font-size: 16px; font-weight: 700; color: #C084FC;"); l2.addWidget(h2)
        d2 = QLabel(tr("Weist eingehenden Desktop-Benachrichtigungen erkannter Apps ein eigenes Haptik-Muster zu.")); d2.setWordWrap(True); d2.setStyleSheet("color: #B4A8C8;"); l2.addWidget(d2)
        apps = [("thunderbird", "Thunderbird (Mail)", ["thunderbird"]), ("element", "Element / Matrix", ["element-desktop", "element"]), ("telegram", "Telegram", ["telegram-desktop", "telegram", "Telegram", "org.telegram.desktop"]), ("signal", "Signal", ["signal-desktop"]), ("discord", "Discord", ["discord"]), ("slack", "Slack", ["slack"]), ("other", tr("Sonstige Benachrichtigungen"), [])]
        pats = [(tr("Aus"), -1)] + [(tr("Muster {i}").format(i=i), i) for i in range(15)]
        ncfg = self.config.setdefault("notify_haptic", {})
        for key, title, bins in apps:
            if bins and not any(shutil.which(b) or any(os.path.exists(os.path.expanduser(d + b)) for d in ("/snap/bin/", "/var/lib/flatpak/exports/bin/", "~/.local/share/flatpak/exports/bin/", "~/Telegram/", "/opt/telegram/")) for b in bins): continue
            row = QHBoxLayout(); lbl = QLabel(title); lbl.setStyleSheet("color: #E8E3F2;"); row.addWidget(lbl, 1)
            cb = QComboBox(); [cb.addItem(pl, pv) for pl, pv in pats]; cur = ncfg.get(key, -1); idx = cb.findData(cur); cb.setCurrentIndex(idx if idx >= 0 else 0)
            tb = QPushButton("▶"); tb.setObjectName("SecondaryBtn"); tb.setFixedWidth(34); tb.setToolTip(tr("Muster testen"))
            def _chg(_, k=key, box=cb): self.config.setdefault("notify_haptic", {})[k] = box.currentData(); json.dump(self.config, open(PROFILES_FILE, "w", encoding="utf-8"), indent=2)
            def _tst(_, box=cb): haptic_mx4.play_pulse(box.currentData(), self.nt_lvl.value(), self.h_lvl.value(), priority=True) if box.currentData() >= 0 else None
            cb.currentIndexChanged.connect(_chg); tb.clicked.connect(_tst); row.addWidget(cb); row.addWidget(tb); l2.addLayout(row)
        nr = QHBoxLayout(); nr.addWidget(QLabel(tr("Alarm-Intensität:"))); self.nt_lvl = QSlider(Qt.Orientation.Horizontal); self.nt_lvl.setRange(0, 100); self.nt_lvl.setValue(int(ncfg.get("notify_level", 85)))
        def _nt_rel():
            self.config.setdefault("notify_haptic", {})["notify_level"] = self.nt_lvl.value()
            json.dump(self.config, open(PROFILES_FILE, "w", encoding="utf-8"), indent=2)
            haptic_mx4.play_pulse(4, self.nt_lvl.value(), self.h_lvl.value())
        self.nt_lvl.sliderReleased.connect(_nt_rel); nr.addWidget(self.nt_lvl); l2.addLayout(nr); l2.addStretch()
        ab = QPushButton(tr("Haptik-Einstellungen übernehmen")); ab.setObjectName("AccentBtn")
        ab.clicked.connect(lambda: (self.save_hover_cfg(), haptic_mx4.play_haptic(1), self.status_lbl.setText(tr("Haptik-Einstellungen gespeichert & aktiv!"))))
        l2.addWidget(ab); lay.addWidget(c2, 1)
        return w

    def switch_tab(self, idx):
        self.tab_stack.setCurrentIndex(idx)
        for i, b in enumerate(self.tab_btns): b.setProperty("active", "true" if i == idx else "false"); b.style().unpolish(b); b.style().polish(b)
    def on_profile_changed(self, name):
        self._loading_hover = True; hc = self.config["profiles"].get(name, {}).get("hover_haptic", {})
        if hasattr(self, "hover_en"): self.hover_en.setChecked(bool(hc.get("enabled", False))); self.h_btn.setChecked(bool(hc.get("buttons", True))); self.h_tab.setChecked(bool(hc.get("tabs", True))); self.h_lnk.setChecked(bool(hc.get("links", False))); self.hv_pat.setCurrentIndex(int(hc.get("pattern", 0))); self.hv_lvl.setValue(int(hc.get("level", 25)))
        self._loading_hover = False
        self.current_profile = name; pd = self.config["profiles"].get(name, {}); self.wm_class_edit.setText(", ".join(pd.get("wm_classes", []))); self.wm_class_edit.setEnabled(name != "Global (Standard)"); self.select_slot(self.current_slot)
    def select_slot(self, slot):
        self.current_slot = slot; self.slot_title.setText(ACTION_LABELS.get(slot, slot))
        if hasattr(self, "mx4_box"): self.mx4_box.setVisible(self.active_dev.get("name") == "MX Master 4" and slot == "haptic_panel"); pd = self.config["profiles"].get(self.current_profile, {})
        self.shortcut_edit.setText(pd.get("buttons", {}).get(slot, "")); idx = self.preset_combo.findData(self.shortcut_edit.text().strip()); self.preset_combo.blockSignals(True); self.preset_combo.setCurrentIndex(idx if idx > 0 else 0); self.preset_combo.blockSignals(False); gd = pd.get("gestures", {}).get(slot, {})
        self.gest_values = {k: (gd.get(k, "") if isinstance(gd, dict) else "") for k in ("up", "down", "left", "right", "click")}
        btns = pd.get("buttons", {}); self.ov_box.setText("\n".join([f"{ACTION_LABELS.get(k, k)}: {btns.get(k, 'none')}" for k in (["haptic_panel"] if self.active_dev.get("name") == "MX Master 4" else []) + ["gesture_click", "back", "forward", "thumb_up", "thumb_down", "middle_click", "mode_shift"]]))
    def save_current_slot(self):
        pd = self.config["profiles"][self.current_profile]
        if self.current_profile != "Global (Standard)": pd["wm_classes"] = [c.strip().lower() for c in self.wm_class_edit.text().split(",") if c.strip()]
        sc = self.shortcut_edit.text().strip()
        if not sc and self.current_profile != "Global (Standard)":
            pd.setdefault("buttons", {}).pop(self.current_slot, None)
            pd.get("gestures", {}).pop(self.current_slot, None)
        else:
            pd.setdefault("buttons", {})[self.current_slot] = sc or "none"
        if sc == "gesture_mode": pd.setdefault("gestures", {})[self.current_slot] = {"enabled": True, **self.gest_values}
        json.dump(self.config, open(PROFILES_FILE, "w", encoding="utf-8"), indent=2); self.select_slot(self.current_slot)
    def _sync_profiles_ui(self, select_name=None):
        json.dump(self.config, open(PROFILES_FILE, "w", encoding="utf-8"), indent=2)
        names = list(self.config["profiles"].keys())
        self.prof_list.clear(); self.prof_list.addItems(names)
        self.prof_combo.blockSignals(True); self.prof_combo.clear(); self.prof_combo.addItems(names); self.prof_combo.blockSignals(False)
        if select_name and select_name in names: self.prof_combo.setCurrentText(select_name)
    def add_profile(self):
        n, ok = self._ask_text(tr("Neues Profil"), tr("Profilname:"))
        if ok and n.strip():
            self.config["profiles"][n.strip()] = {"wm_classes": [n.strip().lower()], "buttons": {}, "gestures": {}}
            self._sync_profiles_ui(n.strip())
    def _copy_compatible_device_profile(self, src_uid, dst_uid):
        dp = self.config.setdefault("device_profiles", {})
        if src_uid not in dp: return
        src = copy.deepcopy(dp[src_uid]); old_dst = copy.deepcopy(dp.get(dst_uid, {}))
        dst_is_mx4 = dst_uid.startswith("MX Master 4")
        for pname, pd in src.items():
            old_pd = old_dst.get(pname, {})
            if not dst_is_mx4:
                pd.get("buttons", {}).pop("haptic_panel", None); pd.get("gestures", {}).pop("haptic_panel", None)
                pd.get("orbit_rings", {}).pop("haptic_panel", None); pd.get("orbit_styles", {}).pop("haptic_panel", None)
                pd.pop("hover_haptic", None)
            else:
                for sec in ("buttons", "gestures", "orbit_rings", "orbit_styles"):
                    if "haptic_panel" not in pd.get(sec, {}) and "haptic_panel" in old_pd.get(sec, {}):
                        pd.setdefault(sec, {})["haptic_panel"] = old_pd[sec]["haptic_panel"]
                if "hover_haptic" in old_pd and not src_uid.startswith("MX Master 4"):
                    pd["hover_haptic"] = old_pd["hover_haptic"]
        dp[dst_uid] = src
    def apply_profiles_to_all_devices(self):
        cur_u = self.active_dev.get("uid") or self.active_dev["name"]
        dp = self.config.setdefault("device_profiles", {})
        uids = set(dp.keys()) | {d.get("uid") or d["name"] for d in self._all_picker_devices()} | set(MODEL_ORDER)
        for u in uids:
            if u != cur_u: self._copy_compatible_device_profile(cur_u, u)
        self._save_cfg()
        self._show_toast(tr("Kompatible Einstellungen wurden als eigenständige Kopie auf alle Modelle übernommen."))
    def dup_profile(self):
        it = self.prof_list.currentItem()
        if not it: return
        src = it.text(); n, ok = self._ask_text(tr("Profil duplizieren"), tr("Neuer Name:"), default=f"{src} (Kopie)")
        if ok and n.strip():
            self.config["profiles"][n.strip()] = json.loads(json.dumps(self.config["profiles"][src]))
            self._sync_profiles_ui(n.strip())
    def del_profile(self):
        it = self.prof_list.currentItem()
        if not it or it.text() == "Global (Standard)": return
        ans = QMessageBox.question(self, tr("Profil löschen"), f"Möchtest du das Profil „{it.text()}“ wirklich unwiderruflich löschen?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if ans == QMessageBox.StandardButton.Yes:
            del self.config["profiles"][it.text()]; self._sync_profiles_ui("Global (Standard)")
    def start_window_pick(self):
        self._pick_sec = 3; self.pick_win_btn.setEnabled(False); self.pick_win_btn.setText("Wechsle ins Fenster (3s)...")
        self._pick_tmr = QTimer(self); self._pick_tmr.timeout.connect(self._tick_window_pick); self._pick_tmr.start(1000)
    def _tick_window_pick(self):
        self._pick_sec -= 1
        if self._pick_sec > 0: self.pick_win_btn.setText(tr("Wechsle ins Fenster ({s}s)...").format(s=self._pick_sec)); return
        self._pick_tmr.stop(); self.pick_win_btn.setEnabled(True); self.pick_win_btn.setText(tr("⊕ Fensterklasse per Klick erfassen"))
        try:
            wid = subprocess.check_output(["xdotool", "getactivewindow"], stderr=subprocess.DEVNULL).decode().strip()
            raw = subprocess.check_output(["xprop", "-id", wid, "WM_CLASS"], stderr=subprocess.DEVNULL).decode()
            parts = re.findall(r'"([^"]+)"', raw); wm = parts[-1].lower() if parts else ""
            if wm and "gui.py" not in wm:
                pname = parts[-1] if parts else wm
                self.config["profiles"][pname] = {"wm_classes": [wm], "buttons": {}, "gestures": {}}
                self._sync_profiles_ui(pname); self.on_profile_changed(pname)
        except Exception: pass
    def export_profile(self):
        it = self.prof_list.currentItem(); pname = it.text() if it else self.current_profile
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", pname).strip("_").lower() or "profil"
        default_fn = f"{datetime.date.today().strftime('%Y%m%d')}_litio_{safe}.json"
        path, _ = QFileDialog.getSaveFileName(self, tr("Profil exportieren"), os.path.expanduser(f"~/{default_fn}"), "JSON (*.json)")
        if path:
            json.dump({"litio_profile": pname, "data": self.config["profiles"][pname]}, open(path, "w", encoding="utf-8"), indent=2)
    def import_profile(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Profil importieren"), os.path.expanduser("~"), "JSON (*.json)")
        if not path: return
        raw = json.load(open(path, encoding="utf-8"))
        if "litio_profile" in raw and "data" in raw:
            self.config["profiles"][raw["litio_profile"]] = raw["data"]; self._sync_profiles_ui(raw["litio_profile"])
        elif isinstance(raw, dict):
            for k, v in raw.items():
                if isinstance(v, dict) and "buttons" in v: self.config["profiles"][k] = v
            self._sync_profiles_ui()
    def show_toast(self, msg):
        from PyQt6.QtWidgets import QGraphicsOpacityEffect
        from PyQt6.QtCore import QPropertyAnimation
        t = QLabel(msg, self); t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        t.setStyleSheet("background: rgba(124, 58, 237, 235); color: #FFFFFF; font-weight: 700; font-size: 13px; padding: 10px 22px; border-radius: 18px; border: 1px solid rgba(255,255,255,65);")
        t.adjustSize(); t.move((self.width() - t.width()) // 2, self.height() - t.height() - 56); t.show()
        eff = QGraphicsOpacityEffect(t); t.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", t); anim.setDuration(260); anim.setStartValue(0.0); anim.setEndValue(1.0); anim.start()
        def _out():
            a2 = QPropertyAnimation(eff, b"opacity", t); a2.setDuration(360); a2.setStartValue(1.0); a2.setEndValue(0.0); a2.finished.connect(t.deleteLater); a2.start()
        QTimer.singleShot(1600, _out)

    def apply_hw(self):
        ensure_daemon_running()
        dpi = self.dpi_slider.value(); thr = self.ss_slider.value(); tq = self.tq_slider.value() * 10; inv = self.inv_scroll_cb.isChecked()
        tq_hw = max(25, min(255, int(tq * 2.55)))
        self.config["dpi"] = dpi; self.config["invert_scroll"] = inv; self.config["smartshift"] = {"on": True, "threshold": thr, "torque": tq}
        json.dump(self.config, open(PROFILES_FILE, "w", encoding="utf-8"), indent=2)
        inv_s = "true" if inv else "false"; blocks = []
        for m_name, d in self.devices.items():
            if "4" in m_name: continue
            c = d["cids"]; tq_s = f" torque: {tq_hw};" if "3" in m_name else ""
            ss_line = f"    smartshift: {{ on: true; threshold: {thr};{tq_s} }};\n"
            blocks.append(f'{{\n    name: "{d.get("logid_name", m_name)}";\n{ss_line}    hiresscroll: {{ hires: false; invert: {inv_s}; target: false; }};\n    dpi: {dpi};\n    thumbwheel: {{ divert: false; invert: false; left: {{ mode: "OnInterval"; interval: 2; action: {{ type: "Keypress"; keys: ["KEY_F17"]; }}; }}; right: {{ mode: "OnInterval"; interval: 2; action: {{ type: "Keypress"; keys: ["KEY_F18"]; }}; }}; }};\n    buttons: (\n        {{ cid: {c["gesture"]}; action = {{ type: "Keypress"; keys: ["KEY_F13"]; }}; }},\n        {{ cid: {c["back"]}; action = {{ type: "Keypress"; keys: ["KEY_F14"]; }}; }},\n        {{ cid: {c["forward"]}; action = {{ type: "Keypress"; keys: ["KEY_F15"]; }}; }},\n        {{ cid: {c["middle"]}; action = {{ type: "Keypress"; keys: ["KEY_F16"]; }}; }},\n        {{ cid: {c["mode_shift"]}; action = {{ type: "Keypress"; keys: ["KEY_F19"]; }}; }}\n    );\n}}')
        os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=CONFIG_DIR, prefix=".logid_cfg_", mode="w", encoding="utf-8", delete=False) as tf:
            tf.write("devices: (\n" + ",\n".join(blocks) + "\n);\n")
            tmp_cfg = tf.name
        try:
            os.chmod(tmp_cfg, 0o600)
            if subprocess.run(["pkexec", "bash", "-c", "install -m 644 \"$1\" /etc/logid.cfg && systemctl restart logid", "_", tmp_cfg]).returncode != 0: return
        finally:
            try: os.unlink(tmp_cfg)
            except Exception: pass
        subprocess.run(["pkill", "-f", "[l]itio_daemon.py"], stderr=subprocess.DEVNULL)
        QTimer.singleShot(450, ensure_daemon_running)
        QTimer.singleShot(650, lambda t=thr: haptic_mx4.queue_smartshift_cmd("apply", True, t)); self.show_toast(tr("✓ Gespeichert! Profile aktiv"))
    def setup_tray(self):
        self.tray = QSystemTrayIcon(QIcon(os.path.join(APP_DIR, "litio-icon.svg")), self); self.tray.setToolTip("LiTiO"); m = QMenu(); m.addAction(tr("Öffnen"), self.showNormal); m.addAction(tr("Beenden"), QApplication.instance().quit); self.tray.setContextMenu(m)
        self.tray.activated.connect(lambda r: (self.showNormal(), self._center_on_screen(), self.raise_(), self.activateWindow()) if r in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick) else None)
        self.tray.show()
    def _center_on_screen(self):
        scr = QApplication.primaryScreen()
        if scr:
            fg = self.frameGeometry(); fg.moveCenter(scr.availableGeometry().center()); self.move(fg.topLeft())
    def closeEvent(self, ev):
        ev.ignore(); self.hide()
if __name__ == "__main__":
    import socket
    from PyQt6.QtCore import QSocketNotifier
    _lock_sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    try:
        _lock_sock.bind("\0litio_optionless_single_instance")
    except OSError:
        try: _lock_sock.sendto(b"show", "\0litio_optionless_single_instance")
        except Exception: pass
        sys.exit(0)
    app = QApplication(sys.argv); app.setApplicationName("LiTiO"); app.setDesktopFileName("litio-optionless"); app.setStyleSheet(STYLESHEET); w = LitioOptionlessWindow()
    _sn = QSocketNotifier(_lock_sock.fileno(), QSocketNotifier.Type.Read, app)
    def _on_wake():
        try: _lock_sock.recv(64)
        except Exception: pass
        w.showNormal(); w._center_on_screen(); w.raise_(); w.activateWindow()
    _sn.activated.connect(_on_wake)
    if "--minimized" not in sys.argv: w.show(); w._center_on_screen()
    sys.exit(app.exec())
