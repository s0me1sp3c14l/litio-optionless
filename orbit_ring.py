#!/usr/bin/env python3
import os, sys, json, math, signal, threading
from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.QtCore import Qt, QPointF, QRectF, QTimer
from PyQt6.QtGui import QPainter, QRegion, QIcon, QColor, QPen, QBrush, QFont, QCursor, QPainterPath

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import haptic_mx4, litio_daemon, i18n

PROFILES_FILE = os.path.expanduser("~/.config/litio-optionless/profiles.json")
PID_FILE = "/tmp/litio_orbit.pid"
DEFAULT_SLOTS = [
    {"label": "Kopieren", "icon": "📋", "action": "ctrl+c"},
    {"label": "Einfügen", "icon": "📥", "action": "ctrl+v"},
    {"label": "Play/Pause", "icon": "⏯", "action": "XF86AudioPlay"},
    {"label": "Nächster", "icon": "⏭", "action": "XF86AudioNext"},
    {"label": "Desktop →", "icon": "🖥", "action": "ctrl+alt+right"},
    {"label": "Fenster", "icon": "🗔", "action": "alt+tab"},
    {"label": "Desktop ←", "icon": "🖥", "action": "ctrl+alt+left"},
    {"label": "Stumm", "icon": "🔇", "action": "XF86AudioMute"},
]

def _find_icon_file(names):
    for nm in names:
        ic = QIcon.fromTheme(nm)
        if not ic.isNull(): return ic
        for base in ("/usr/share/icons/Papirus", "/usr/share/icons/Mint-Y", "/usr/share/icons/hicolor", "/var/lib/flatpak/exports/share/icons/hicolor"):
            for sub in ("48x48/apps", "scalable/apps", "64x64/apps"):
                for ext in (".svg", ".png"):
                    fp = os.path.join(base, sub, nm + ext)
                    if os.path.exists(fp): return QIcon(fp)
    return QIcon()

def _resolve_icon(wm, is_global):
    if is_global or not wm:
        return _find_icon_file(["linuxmint-logo", "distributor-logo", "ubuntu-logo", "fedora-logo-icon", "debian-logo", "archlinux-logo", "start-here"])
    parts = [x.strip(" \"'") for x in wm.replace("-", ".").split(".") if x and x.strip(" \"'").lower() not in ("org", "com", "net", "io", "app", "desktop", "bin")]
    key = (parts[-1] if parts else wm).lower()
    ic = _find_icon_file([key, f"org.{key}.{key.capitalize()}", f"{key}-desktop"])
    return ic if not ic.isNull() else QIcon.fromTheme("application-x-executable")

class OrbitRingOverlay(QWidget):
    def __init__(self, slots, center_act="", app_icon=None, show_labels=True, show_osd=True):
        super().__init__()
        self.slots, self.hovered, self.center_act, self._c_held = slots if slots else DEFAULT_SLOTS, -1, center_act, False
        self.app_icon = app_icon if app_icon else QIcon(); self.show_labels = show_labels; self.show_osd = show_osd
        if self.center_act:
            litio_daemon.execute_action(self.center_act, 3, True); self._c_held = True
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.X11BypassWindowManagerHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(440, 440)
        pos = QCursor.pos(); scr = QApplication.primaryScreen().availableGeometry()
        self.move(max(scr.left() + 8, min(pos.x() - 220, scr.right() - 448)), max(scr.top() + 8, min(pos.y() - 220, scr.bottom() - 448)))
        self.setMouseTracking(True)
        outer = QRegion(0, 0, 440, 440)
        inner = QRegion(128, 128, 184, 184, QRegion.RegionType.Ellipse)
        self.setMask(outer.subtracted(inner).united(QRegion(152, 188, 136, 64)))

    def _update_hover(self, gx, gy):
        dx, dy = (gx - self.x()) - 220, (gy - self.y()) - 220
        dist = math.hypot(dx, dy)
        idx = int(((math.degrees(math.atan2(dy, dx)) + 90 + 22.5) % 360) // 45) % len(self.slots) if 92 <= dist <= 212 else -1
        if idx != self.hovered:
            self.hovered = idx
            if self.center_act:
                if idx == -1 and not self._c_held: litio_daemon.execute_action(self.center_act, 3, True); self._c_held = True
                elif idx >= 0 and self._c_held: litio_daemon.execute_action(self.center_act, 3, False); self._c_held = False
            self._refresh_gauge()
            if idx >= 0: threading.Thread(target=lambda: haptic_mx4.play_haptic(0), daemon=True).start()
            self.update()

    def trigger_and_close(self):
        if self.hovered >= 0:
            act = self.slots[self.hovered].get("action", "")
            self.hide(); QApplication.processEvents(); litio_daemon.execute_action(act, 3, True)
        QApplication.quit()

    def mouseMoveEvent(self, ev): self._update_hover(int(ev.globalPosition().x()), int(ev.globalPosition().y()))
    def mousePressEvent(self, ev): self.trigger_and_close() if (ev.button() == Qt.MouseButton.LeftButton and self.hovered >= 0) else QApplication.quit()
    def _refresh_gauge(self):
        if not (0 <= self.hovered < len(self.slots)): self._gauge = None; return
        act = self.slots[self.hovered].get("action", "")
        kind = "vol" if act in ("XF86AudioMute", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "fine_vol_up", "fine_vol_down", "sys_sound") else ("mic" if act in ("mic_mute", "mic_vol_up", "mic_vol_down") else ("bri" if act in ("XF86MonBrightnessUp", "XF86MonBrightnessDown", "sys_display") else None))
        if not kind: self._gauge = None; return
        def _poll(k=kind):
            try:
                if k in ("vol", "mic"):
                    trg = "@DEFAULT_SINK@" if k == "vol" else "@DEFAULT_SOURCE@"
                    cmd = "get-sink-volume" if k == "vol" else "get-source-volume"
                    import re
                    out = litio_daemon.subprocess.check_output(["pactl", cmd, trg], text=True, env={**os.environ, "LC_ALL": "C"})
                    m = re.search(r"(\d+)%", out); val = min(100, int(m.group(1))) if m else 0
                else:
                    import glob
                    bdirs = glob.glob("/sys/class/backlight/*")
                    if bdirs:
                        bd = next(iter(bdirs))
                        cur = int(open(f"{bd}/brightness").read().strip())
                        mx = max(1, int(open(f"{bd}/max_brightness").read().strip()))
                    else:
                        cur = int(litio_daemon.subprocess.check_output(["brightnessctl", "g"], text=True).strip())
                        mx = max(1, int(litio_daemon.subprocess.check_output(["brightnessctl", "m"], text=True).strip()))
                    val = min(100, int(round(cur * 100 / mx)))
                self._gauge = (k, val); QTimer.singleShot(0, self.update)
            except Exception: pass
        threading.Thread(target=_poll, daemon=True).start()

    def wheelEvent(self, ev):
        up = ev.angleDelta().y() > 0
        if 0 <= self.hovered < len(self.slots):
            act = self.slots[self.hovered].get("action", "")
            if act in ("XF86AudioMute", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "fine_vol_up", "fine_vol_down", "sys_sound"):
                litio_daemon.execute_action("fine_vol_up" if up else "fine_vol_down", 3, True, show_osd=self.show_osd); QTimer.singleShot(60, self._refresh_gauge); return
            if act in ("mic_mute", "mic_vol_up", "mic_vol_down"):
                litio_daemon.execute_action("mic_vol_up" if up else "mic_vol_down", 3, True, show_osd=self.show_osd); QTimer.singleShot(60, self._refresh_gauge); return
            if act in ("XF86MonBrightnessUp", "XF86MonBrightnessDown", "sys_display"):
                litio_daemon.execute_action("bri_up" if up else "bri_down", 3, True, show_osd=self.show_osd); QTimer.singleShot(60, self._refresh_gauge); return
            if act in ("power_profile_cycle", "sys_power"):
                litio_daemon.execute_action("power_profile_cycle", 3, True); return
        if getattr(self, "_c_held", False) and self.center_act:
            if self.center_act == "Control_L":
                litio_daemon.subprocess.Popen(["xdotool", "key", "--clearmodifiers", "ctrl+plus" if up else "ctrl+minus"])
            else:
                litio_daemon.subprocess.Popen(["xdotool", "click", "4" if up else "5"])
    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key.Key_Escape: QApplication.quit()

    def paintEvent(self, ev):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ring = QPainterPath(); ring.addEllipse(QPointF(220, 220), 186, 186)
        hole = QPainterPath(); hole.addEllipse(QPointF(220, 220), 104, 104)
        p.setPen(QPen(QColor(147, 51, 234, 135), 2)); p.setBrush(QBrush(QColor(18, 15, 25, 218)))
        p.drawPath(ring.subtracted(hole))
        g = getattr(self, "_gauge", None)
        if g:
            kind, val = g
            glow, edge, core, hi = {
                "vol": (QColor(168, 85, 247, 70), QColor("#3B0764"), QColor("#A855F7"), QColor(243, 232, 255, 115)),
                "mic": (QColor(14, 165, 233, 70), QColor("#0C4A6E"), QColor("#0EA5E9"), QColor(224, 242, 254, 115)),
                "bri": (QColor(234, 179, 8, 70),  QColor("#713F12"), QColor("#EAB308"), QColor(254, 249, 195, 115)),
            }[kind]
            arc_r, span = QRectF(75, 75, 290, 290), -int(round(val * 3.6 * 16))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for col_i, w_i in ((glow, 42), (edge, 33), (core, 24), (hi, 6)):
                p.setPen(QPen(col_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                st_deg = (90 - max(0, self.hovered) * (360 / max(1, len(self.slots)))) % 360
                p.drawArc(arc_r, int(round(st_deg * 16)), span)
            fnt = QFont("Sans", 30, QFont.Weight.Bold); fnt.setItalic(True); p.setFont(fnt)
            p.setPen(QColor("#0B0812"))
            for dx_o, dy_o in ((-2,0),(2,0),(0,-2),(0,2),(-1,-1),(1,1),(-1,1),(1,-1)):
                p.drawText(QRectF(152 + dx_o, 188 + dy_o, 136, 64), Qt.AlignmentFlag.AlignCenter, f"{val}%")
            p.setPen(QColor("#FFFFFF")); p.drawText(QRectF(152, 188, 136, 64), Qt.AlignmentFlag.AlignCenter, f"{val}%")
        b_pos = []
        for i, item in enumerate(self.slots):
            rad = math.radians(i * (360 / len(self.slots)) - 90)
            bx, by = 220 + math.cos(rad) * 145, 220 + math.sin(rad) * 145; act = (i == self.hovered)
            rb = 50 if act else 45; b_pos.append((bx, by, rb, act, item))
            p.setPen(QPen(QColor("#F3E8FF" if act else "#7E22CE"), 2.8 if act else 1.8))
            p.setBrush(QBrush(QColor("#9333EA" if act else "#221C30")))
            p.drawEllipse(QPointF(bx, by), rb, rb)
            p.setPen(QColor("#FFFFFF")); p.setFont(QFont("Sans", 23 if act else 21))
            p.drawText(QRectF(bx - rb, by - rb, rb * 2, rb * 2), Qt.AlignmentFlag.AlignCenter, item.get("icon", "•"))

        if not getattr(self, "show_labels", True): return
        lf = QFont("Sans", 9, QFont.Weight.Bold); lf.setItalic(True); p.setFont(lf)
        for bx, by, rb, act, item in b_pos:
            lbl = i18n.tr(item.get("label", "")); lr = QRectF(max(4.0, min(304.0, bx - 66)), by + rb - 15, 132, 30)
            p.setPen(QColor("#0B0812"))
            for dx_o, dy_o in ((-1,0),(1,0),(0,-1),(0,1)):
                p.drawText(lr.translated(dx_o, dy_o), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, lbl)
            p.setPen(QColor("#F3E8FF" if act else "#D8B4FE"))
            p.drawText(lr, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, lbl)

class OrbitVisualPad(QWidget):
    def __init__(self, slots, on_pick, show_labels=True):
        super().__init__(); self.slots, self.on_pick, self.sel, self.show_labels = slots, on_pick, 0, show_labels
        self.setFixedSize(310, 310); self.setCursor(Qt.CursorShape.PointingHandCursor)
    def mousePressEvent(self, ev):
        for i in range(8):
            rad = math.radians(i * 45 - 90)
            if math.hypot(ev.position().x() - (155 + math.cos(rad) * 102), ev.position().y() - (155 + math.sin(rad) * 102)) <= 38:
                self.sel = i; self.on_pick(i); self.update(); break
    def paintEvent(self, ev):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ring = QPainterPath(); ring.addEllipse(QPointF(155, 155), 132, 132); hole = QPainterPath(); hole.addEllipse(QPointF(155, 155), 72, 72)
        p.setPen(QPen(QColor(147, 51, 234, 120), 1.5)); p.setBrush(QBrush(QColor(22, 18, 30, 210))); p.drawPath(ring.subtracted(hole))
        b_pos = []
        for i, item in enumerate(self.slots[:8]):
            rad = math.radians(i * 45 - 90); bx, by = 155 + math.cos(rad) * 102, 155 + math.sin(rad) * 102; act = (i == self.sel); rb = 36 if act else 33; b_pos.append((bx, by, rb, act, item))
            p.setPen(QPen(QColor("#F3E8FF" if act else "#7E22CE"), 2.2 if act else 1.4)); p.setBrush(QBrush(QColor("#9333EA" if act else "#231E30"))); p.drawEllipse(QPointF(bx, by), rb, rb)
            p.setPen(QColor("#FFFFFF")); p.setFont(QFont("Sans", 17 if act else 15)); p.drawText(QRectF(bx - rb, by - rb, rb * 2, rb * 2), Qt.AlignmentFlag.AlignCenter, item.get("icon", "•"))
        if not getattr(self, "show_labels", True): return
        lf = QFont("Sans", 7, QFont.Weight.Bold); lf.setItalic(True); p.setFont(lf)
        for bx, by, rb, act, item in b_pos:
            lbl = i18n.tr(item.get("label", "")); lr = QRectF(max(2.0, min(224.0, bx - 42)), by + rb - 11, 84, 24); p.setPen(QColor("#0B0812"))
            for dx_o, dy_o in ((-1,0),(1,0),(0,-1),(0,1)): p.drawText(lr.translated(dx_o, dy_o), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, lbl)
            p.setPen(QColor("#F3E8FF" if act else "#D8B4FE")); p.drawText(lr, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, lbl)

def get_active_orbit_slots(cfg, slot=""):
    wm = litio_daemon.active_wm_class()
    for pname, pdata in cfg.get("profiles", {}).items():
        if pname == "Global (Standard)": continue
        wmc = pdata.get("wm_class", "").strip().lower()
        if wmc and wmc in wm:
            sl = (pdata.get("orbit_rings", {}).get(slot) if slot else None) or pdata.get("orbit_ring")
            ca = (pdata.get("orbit_centers", {}).get(slot) if slot else None) or pdata.get("orbit_center", "")
            if sl: return sl, ca, _resolve_icon(wm, False)
    g_sl = (cfg.get("orbit_rings", {}).get(slot) if slot else None) or cfg.get("orbit_ring", DEFAULT_SLOTS)
    g_ca = (cfg.get("orbit_centers", {}).get(slot) if slot else None) or cfg.get("orbit_center", "")
    return g_sl, g_ca, _resolve_icon(wm, True)

if __name__ == "__main__":
    open(PID_FILE, "w").write(str(os.getpid()))
    app = QApplication(sys.argv)
    cfg = json.load(open(PROFILES_FILE, encoding="utf-8")) if os.path.exists(PROFILES_FILE) else {}
    slot_arg = next(iter(sys.argv[1:]), "")
    sl, ca, ic = get_active_orbit_slots(cfg, slot_arg)
    w = OrbitRingOverlay(sl, ca, ic, cfg.get("orbit_show_labels", True), cfg.get("orbit_show_osd", True))
    signal.signal(signal.SIGUSR1, lambda *_: QTimer.singleShot(0, w.trigger_and_close))
    signal.signal(signal.SIGTERM, lambda *_: QTimer.singleShot(0, QApplication.quit))
    t = QTimer(); t.timeout.connect(lambda: w._update_hover(QCursor.pos().x(), QCursor.pos().y())); t.start(25)
    w.show(); w.activateWindow()
    try: sys.exit(app.exec())
    finally:
        if getattr(w, "_c_held", False) and w.center_act: litio_daemon.execute_action(w.center_act, 3, False)
        if os.path.exists(PID_FILE): os.remove(PID_FILE)

ORBIT_TEMPLATES = {
    "Standard (System & Medien)": DEFAULT_SLOTS,
    "Systemsteuerung": [
        {"icon": "🔊", "label": "Audio", "action": "XF86AudioMute"},
        {"icon": "🎙️", "label": "Mikrofon", "action": "mic_mute"},
        {"icon": "🖥️", "label": "Bildschirme", "action": "sys_display"},
        {"icon": "🌐", "label": "Netzwerk", "action": "sys_network"},
        {"icon": "🔋", "label": "Energie", "action": "power_profile_cycle"},
        {"icon": "🔄", "label": "Updates", "action": "sys_updates"},
        {"icon": "📶", "label": "Bluetooth", "action": "sys_bluetooth"},
        {"icon": "⚙️", "label": "Einstellungen", "action": "sys_settings"},
    ],
    "Inkscape-Werkzeuge": [
        {"icon": "↖️", "label": "Auswahl", "action": "s"},
        {"icon": "✒️", "label": "Bezier", "action": "b"},
        {"icon": "🖌️", "label": "Kalligrafie", "action": "c"},
        {"icon": "✏️", "label": "Freihand", "action": "p"},
        {"icon": "🎯", "label": "Knoten", "action": "n"},
        {"icon": "🔤", "label": "Text", "action": "t"},
        {"icon": "💧", "label": "Pipette", "action": "d"},
        {"icon": "🖼️", "label": "Seite einpassen", "action": "5"},
    ],
    "Grafik & Brushes": [
        {"icon": "🖌️", "label": "Pinsel", "action": "p"},
        {"icon": "🧽", "label": "Radierer", "action": "e"},
        {"icon": "🪣", "label": "Füllen", "action": "g"},
        {"icon": "💧", "label": "Pipette", "action": "o"},
        {"icon": "↩️", "label": "Rückgängig", "action": "Ctrl+z"},
        {"icon": "↪️", "label": "Wiederholen", "action": "Ctrl+y"},
        {"icon": "➕", "label": "Zoom +", "action": "Ctrl+plus"},
        {"icon": "➖", "label": "Zoom -", "action": "Ctrl+minus"},
    ],
}

APP_ORBIT_PRESETS = {
    "inkscape": [
        ("Benutzerdefiniert ...", ""),
        ("Auswahl-Werkzeug (S)", "s"),
        ("Knoten-Werkzeug (N)", "n"),
        ("Bezier-Stift (B)", "b"),
        ("Kalligrafie-Pinsel (C)", "c"),
        ("Freihand-Linie (P)", "p"),
        ("Text-Werkzeug (T)", "t"),
        ("Pipette (D)", "d"),
        ("Rechteck (R)", "r"),
        ("Ellipse / Kreis (E)", "e"),
        ("Seite einpassen (5)", "5"),
        ("100% Zoom (1)", "1"),
        ("Duplizieren (Strg+D)", "Ctrl+d"),
        ("Gruppieren (Strg+G)", "Ctrl+g"),
        ("Gruppierung aufheben (Strg+Umschalt+G)", "Ctrl+Shift+g"),
        ("Pfad vereinigen (Strg++)", "Ctrl+plus"),
        ("Pfad Differenz (Strg+-)", "Ctrl+minus"),
        ("Rückgängig (Strg+Z)", "Ctrl+z"),
    ]
}
