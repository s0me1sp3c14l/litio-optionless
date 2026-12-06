import os, re, stat, tempfile
def _get_secure_rt():
    base = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
    rt = os.path.join(base, f"litio-{os.getuid()}")
    os.makedirs(rt, mode=0o700, exist_ok=True)
    st = os.lstat(rt)
    if stat.S_ISLNK(st.st_mode) or st.st_uid != os.getuid():
        raise RuntimeError(f"Unsafe runtime directory: {rt}")
    os.chmod(rt, 0o700)
    return rt
_RT = _get_secure_rt()
import itertools
#!/usr/bin/env python3
import os, sys, json, math, signal, threading
from PyQt6.QtWidgets import QApplication, QWidget, QLabel
from PyQt6.QtCore import Qt, QPointF, QRectF, QTimer
from PyQt6.QtGui import QPixmap, QPainter, QRegion, QIcon, QColor, QPen, QBrush, QFont, QCursor, QPainterPath, QRadialGradient

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import haptic_mx4, litio_daemon, i18n

PROFILES_FILE = os.path.expanduser("~/.config/litio-optionless/profiles.json")
PID_FILE = os.path.join(_RT, "litio_orbit.pid")
import time
VEC_ICONS = [("vec:volume","Audio"),("vec:mic","Mikrofon"),("vec:mute","Stumm"),("vec:display","Bildschirm"),("vec:network","Netzwerk"),("vec:bluetooth","Bluetooth"),("vec:power","Energie"),("vec:updates","Updates"),("vec:settings","System / Zahnrad"),("vec:laptop","Laptop / System"),("vec:brightness","Helligkeit"),("vec:copy","Kopieren"),("vec:paste","Einfügen"),("vec:cut","Ausschneiden"),("vec:undo","Rückgängig"),("vec:play","Play/Pause"),("vec:next","Weiter"),("vec:prev","Zurück"),("vec:track_skip","Track Vor/Zurück"),("vec:window","Fenster"),("vec:lock","Sperren"),("vec:search","Suche"),("vec:folder","Ordner"),("vec:bolt","Schnellaktion"),("vec:star","Favorit"),("vec:pin","Anheften / Pin")]

def draw_orbit_icon(p, rect, icon_str, col, px=22):
    if not str(icon_str).startswith("vec:"):
        p.setPen(col); p.setFont(QFont("Sans", px)); p.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(icon_str or "•")); return
    k = icon_str.split(":", 1).pop(); cx, cy, r = rect.center().x(), rect.center().y(), px * 0.56
    p.save(); p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(col, max(1.8, px * 0.1), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    if k in ("volume", "mute"):
        p.drawPolygon([QPointF(cx-r*0.75,cy-r*0.3),QPointF(cx-r*0.35,cy-r*0.3),QPointF(cx+r*0.1,cy-r*0.72),QPointF(cx+r*0.1,cy+r*0.72),QPointF(cx-r*0.35,cy+r*0.3),QPointF(cx-r*0.75,cy+r*0.3)])
        if k == "volume": p.drawArc(QRectF(cx-r*0.1,cy-r*0.42,r*0.65,r*0.84),-50*16,100*16); p.drawArc(QRectF(cx-r*0.25,cy-r*0.72,r*1.05,r*1.44),-50*16,100*16)
        else: p.drawLine(QPointF(cx+r*0.35,cy-r*0.3),QPointF(cx+r*0.85,cy+r*0.3)); p.drawLine(QPointF(cx+r*0.85,cy-r*0.3),QPointF(cx+r*0.35,cy+r*0.3))
    elif k == "mic": p.drawRoundedRect(QRectF(cx-r*0.26,cy-r*0.78,r*0.52,r*0.92),r*0.26,r*0.26); p.drawArc(QRectF(cx-r*0.54,cy-r*0.45,r*1.08,r*0.95),180*16,180*16); p.drawLine(QPointF(cx,cy+r*0.5),QPointF(cx,cy+r*0.85))
    elif k == "display": p.drawRoundedRect(QRectF(cx-r*0.82,cy-r*0.65,r*1.64,r*1.05),3,3); p.drawLine(QPointF(cx,cy+r*0.4),QPointF(cx,cy+r*0.75)); p.drawLine(QPointF(cx-r*0.4,cy+r*0.75),QPointF(cx+r*0.4,cy+r*0.75))
    elif k == "laptop": p.drawRoundedRect(QRectF(cx-r*0.68,cy-r*0.56,r*1.36,r*0.88),2,2); p.drawLine(QPointF(cx-r*0.86,cy+r*0.44),QPointF(cx+r*0.86,cy+r*0.44))
    elif k == "network": p.drawArc(QRectF(cx-r*0.85,cy-r*0.55,r*1.7,r*1.5),40*16,100*16); p.drawArc(QRectF(cx-r*0.52,cy-r*0.22,r*1.04,r*0.95),40*16,100*16); p.setBrush(col); p.drawEllipse(QPointF(cx,cy+r*0.48),r*0.12,r*0.12)
    elif k == "bluetooth":
        pts = [QPointF(cx-r*0.35,cy-r*0.38),QPointF(cx+r*0.38,cy+r*0.38),QPointF(cx,cy+r*0.78),QPointF(cx,cy-r*0.78),QPointF(cx+r*0.38,cy-r*0.38),QPointF(cx-r*0.35,cy+r*0.38)]
        for a, b in zip(pts, pts[1:]): p.drawLine(a, b)
    elif k == "power": p.drawArc(QRectF(cx-r*0.72,cy-r*0.72,r*1.44,r*1.44),125*16,290*16); p.drawLine(QPointF(cx,cy-r*0.82),QPointF(cx,cy-r*0.1))
    elif k == "updates": p.drawArc(QRectF(cx-r*0.72,cy-r*0.72,r*1.44,r*1.44),30*16,290*16); p.drawLine(QPointF(cx+r*0.62,cy-r*0.35),QPointF(cx+r*0.62,cy-r*0.72)); p.drawLine(QPointF(cx+r*0.62,cy-r*0.35),QPointF(cx+r*0.26,cy-r*0.35))
    elif k == "brightness": p.drawEllipse(QPointF(cx,cy),r*0.34,r*0.34); [p.drawLine(QPointF(cx+math.cos(math.radians(a))*r*0.54,cy+math.sin(math.radians(a))*r*0.54),QPointF(cx+math.cos(math.radians(a))*r*0.8,cy+math.sin(math.radians(a))*r*0.8)) for a in range(0,360,45)]
    elif k == "settings": p.drawEllipse(QPointF(cx,cy),r*0.26,r*0.26); p.drawEllipse(QPointF(cx,cy),r*0.56,r*0.56); [p.drawLine(QPointF(cx+math.cos(math.radians(a))*r*0.56,cy+math.sin(math.radians(a))*r*0.56),QPointF(cx+math.cos(math.radians(a))*r*0.82,cy+math.sin(math.radians(a))*r*0.82)) for a in range(0,360,45)]
    elif k == "copy": p.drawRoundedRect(QRectF(cx-r*0.2,cy-r*0.2,r*0.85,r*0.95),2,2); p.drawLine(QPointF(cx-r*0.55,cy+r*0.45),QPointF(cx-r*0.55,cy-r*0.65)); p.drawLine(QPointF(cx-r*0.55,cy-r*0.65),QPointF(cx+r*0.35,cy-r*0.65))
    elif k == "paste": p.drawRoundedRect(QRectF(cx-r*0.58,cy-r*0.52,r*1.16,r*1.32),3,3); p.drawRoundedRect(QRectF(cx-r*0.28,cy-r*0.74,r*0.56,r*0.32),2,2)
    elif k == "cut": p.drawEllipse(QPointF(cx-r*0.42,cy+r*0.45),r*0.24,r*0.24); p.drawEllipse(QPointF(cx+r*0.42,cy+r*0.45),r*0.24,r*0.24); p.drawLine(QPointF(cx-r*0.26,cy+r*0.26),QPointF(cx+r*0.45,cy-r*0.68)); p.drawLine(QPointF(cx+r*0.26,cy+r*0.26),QPointF(cx-r*0.45,cy-r*0.68))
    elif k == "undo": p.drawArc(QRectF(cx-r*0.55,cy-r*0.35,r*1.2,r*1.1),0*16,180*16); p.drawLine(QPointF(cx-r*0.55,cy-r*0.35),QPointF(cx-r*0.82,cy-r*0.08)); p.drawLine(QPointF(cx-r*0.55,cy-r*0.35),QPointF(cx-r*0.28,cy-r*0.08))
    elif k == "play": p.drawPolygon([QPointF(cx-r*0.65,cy-r*0.55),QPointF(cx-r*0.05,cy),QPointF(cx-r*0.65,cy+r*0.55)]); p.drawLine(QPointF(cx+r*0.25,cy-r*0.52),QPointF(cx+r*0.25,cy+r*0.52)); p.drawLine(QPointF(cx+r*0.62,cy-r*0.52),QPointF(cx+r*0.62,cy+r*0.52))
    elif k in ("next", "prev"): s = 1 if k == "next" else -1; p.drawPolygon([QPointF(cx-s*r*0.55,cy-r*0.55),QPointF(cx+s*r*0.25,cy),QPointF(cx-s*r*0.55,cy+r*0.55)]); p.drawLine(QPointF(cx+s*r*0.52,cy-r*0.52),QPointF(cx+s*r*0.52,cy+r*0.52))
    elif k == "track_skip": p.drawLine(QPointF(cx-r*0.76,cy-r*0.44),QPointF(cx-r*0.76,cy+r*0.44)); p.drawPolygon([QPointF(cx-r*0.14,cy-r*0.44),QPointF(cx-r*0.64,cy),QPointF(cx-r*0.14,cy+r*0.44)]); p.drawPolygon([QPointF(cx+r*0.14,cy-r*0.44),QPointF(cx+r*0.64,cy),QPointF(cx+r*0.14,cy+r*0.44)]); p.drawLine(QPointF(cx+r*0.76,cy-r*0.44),QPointF(cx+r*0.76,cy+r*0.44))
    elif k == "window": p.drawRoundedRect(QRectF(cx-r*0.75,cy-r*0.62,r*1.5,r*1.24),3,3); p.drawLine(QPointF(cx-r*0.75,cy-r*0.25),QPointF(cx+r*0.75,cy-r*0.25))
    elif k == "lock": p.drawRoundedRect(QRectF(cx-r*0.55,cy-r*0.12,r*1.1,r*0.88),3,3); p.drawArc(QRectF(cx-r*0.34,cy-r*0.72,r*0.68,r*0.85),0*16,180*16)
    elif k == "search": p.drawEllipse(QPointF(cx-r*0.15,cy-r*0.15),r*0.48,r*0.48); p.drawLine(QPointF(cx+r*0.2,cy+r*0.2),QPointF(cx+r*0.72,cy+r*0.72))
    elif k == "folder": p.drawPolygon([QPointF(cx-r*0.75,cy-r*0.55),QPointF(cx-r*0.15,cy-r*0.55),QPointF(cx+r*0.05,cy-r*0.32),QPointF(cx+r*0.75,cy-r*0.32),QPointF(cx+r*0.75,cy+r*0.62),QPointF(cx-r*0.75,cy+r*0.62)])
    elif k == "pin": p.drawLine(QPointF(cx-r*0.35,cy-r*0.55),QPointF(cx+r*0.35,cy-r*0.55)); p.drawLine(QPointF(cx-r*0.22,cy-r*0.55),QPointF(cx-r*0.32,cy+r*0.05)); p.drawLine(QPointF(cx+r*0.22,cy-r*0.55),QPointF(cx+r*0.32,cy+r*0.05)); p.drawLine(QPointF(cx-r*0.52,cy+r*0.05),QPointF(cx+r*0.52,cy+r*0.05)); p.drawLine(QPointF(cx,cy+r*0.05),QPointF(cx,cy+r*0.72))
    elif k == "bolt": p.drawPolygon([QPointF(cx+r*0.15,cy-r*0.8),QPointF(cx-r*0.45,cy+r*0.08),QPointF(cx+r*0.02,cy+r*0.08),QPointF(cx-r*0.15,cy+r*0.8),QPointF(cx+r*0.45,cy-r*0.08),QPointF(cx-r*0.02,cy-r*0.08)])
    else: p.drawEllipse(QPointF(cx,cy),r*0.65,r*0.65); p.drawEllipse(QPointF(cx,cy),r*0.18,r*0.18)
    p.restore()

DEFAULT_SLOTS = [
        {"icon": "vec:volume", "label": "Audio", "action": "sys_sound"},
        {"icon": "vec:updates", "label": "Updates", "action": "sys_updates"},
        {"icon": "vec:brightness", "label": "Helligkeit", "action": "XF86MonBrightnessUp"},
        {"icon": "vec:bluetooth", "label": "Bluetooth", "action": "sys_bluetooth"},
        {"icon": "vec:settings", "label": "System", "action": "sys_settings"},
        {"icon": "vec:network", "label": "Netzwerk", "action": "sys_network"},
        {"icon": "vec:mic", "label": "Mikrofon", "action": "mic_mute"},
        {"icon": "vec:bolt", "label": "Energie", "action": "sys_power"},
    ]

ORBIT_TEMPLATES = {
    "Medien": [
        {
                "icon": "vec:brightness",
                "label": "Hellligkeit",
                "action": "XF86MonBrightnessUp"
        },
        {
                "icon": "vec:next",
                "label": "weiter",
                "action": "XF86AudioNext"
        },
        {
                "icon": "vec:mic",
                "label": "Mikrofon",
                "action": "mic_mute"
        },
        {
                "icon": "vec:lock",
                "label": "Sperren",
                "action": "system_lock"
        },
        {
                "icon": "vec:bolt",
                "label": "Energie",
                "action": "sys_power"
        },
        {
                "icon": "vec:bluetooth",
                "label": "Bluetooth",
                "action": "sys_bluetooth"
        },
        {
                "icon": "vec:volume",
                "label": "Audio",
                "action": "XF86AudioMute"
        },
        {
                "icon": "vec:prev",
                "label": "zurück",
                "action": "XF86AudioPrev"
        }
],
    "Standard (System & Medien)": DEFAULT_SLOTS,
    "Systemsteuerung": [
        {"icon": "vec:volume", "label": "Audio", "action": "sys_sound"},
        {"icon": "vec:updates", "label": "Updates", "action": "sys_updates"},
        {"icon": "vec:brightness", "label": "Helligkeit", "action": "XF86MonBrightnessUp"},
        {"icon": "vec:bluetooth", "label": "Bluetooth", "action": "sys_bluetooth"},
        {"icon": "vec:settings", "label": "System", "action": "sys_settings"},
        {"icon": "vec:network", "label": "Netzwerk", "action": "sys_network"},
        {"icon": "vec:mic", "label": "Mikrofon", "action": "mic_mute"},
        {"icon": "vec:bolt", "label": "Energie", "action": "sys_power"},
    ],
    "Inkscape-Werkzeuge": [
        {"icon": "↖️", "label": "Auswahl", "action": "s"},
        {"icon": "vec:cut", "label": "Bezier", "action": "b"},
        {"icon": "vec:bolt", "label": "Kalligrafie", "action": "c"},
        {"icon": "✏️", "label": "Freihand", "action": "p"},
        {"icon": "🎯", "label": "Knoten", "action": "n"},
        {"icon": "vec:folder", "label": "Text", "action": "t"},
        {"icon": "vec:updates", "label": "Pipette", "action": "d"},
        {"icon": "🖼️", "label": "Seite einpassen", "action": "5"},
    ],
    "Grafik & Brushes": [
        {"icon": "vec:bolt", "label": "Pinsel", "action": "p"},
        {"icon": "🧽", "label": "Radierer", "action": "e"},
        {"icon": "🪣", "label": "Füllen", "action": "g"},
        {"icon": "vec:updates", "label": "Pipette", "action": "o"},
        {"icon": "vec:undo", "label": "Rückgängig", "action": "Ctrl+z"},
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


class SpecialBubblePreview(QWidget):
    def __init__(self, slot_item, base_hex=""):
        super().__init__(); self.item, self.base_hex, self._pwr_idx = slot_item, base_hex, 0; self.setFixedSize(195, 195)
        self.setCursor(Qt.CursorShape.PointingHandCursor); self.setToolTip("Klicken zum Wechseln der Vorschau-Stufe")
        self.setAutoFillBackground(True); pal = self.palette(); pal.setColor(self.backgroundRole(), QColor("#16131E")); self.setPalette(pal)
        
    def mousePressEvent(self, ev): self._pwr_idx = (self._pwr_idx + 1) % 3; self.update()
    def paintEvent(self, ev):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        th = _orbit_theme(False, self.base_hex); act = self.item.get("action", "")
        is_vol = act in ("XF86AudioMute", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "fine_vol_up", "fine_vol_down", "sys_sound")
        is_pwr = act in ("power_profile_cycle", "sys_power")
        pwr_cols = [_parse_hex_rgba(self.item.get(k, "")) or QColor(d) for k, d in (("pwr_low_color","#22C55E"),("pwr_mid_color","#EAB308"),("pwr_high_color","#EF4444"))]
        c = pwr_cols[self._pwr_idx] if is_pwr else (_special_bubble_glow(act, None, self.item.get("glow_color", ""), self.item) or QColor("#A855F7"))
        p.setPen(QPen(th["ring_pen"], 2)); p.setBrush(QBrush(QColor(18, 15, 25, 255))); p.drawRoundedRect(4, 4, 187, 187, 18, 18)
        has_g = bool(get_bubble_wheel_class(act)[1]) and act not in ("sys_media", "media_seek_fwd", "media_seek_back", "sys_track_skip", "orbit_pin"); t_now = time.monotonic()
        if has_g:
            cx, cy, gr, deg = 16.0, 170.0, 122.0, 66.0
            arc_r = QRectF(cx - gr, cy - gr, gr * 2, gr * 2); p.setBrush(Qt.BrushStyle.NoBrush)
            pulse_p = 1.0
            for col_i, w_i in ((QColor(c.red(),c.green(),c.blue(),int(95*pulse_p)), 32), (c.darker(220), 24), (QColor(c.red(),c.green(),c.blue(),int(255*pulse_p)), 17), (c.lighter(165), 4)):
                p.setPen(QPen(col_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawArc(arc_r, int(deg*16), -54*16)
            if is_vol and self.item.get("overdrive_enabled", True):
                od_c = _parse_hex_rgba(self.item.get("overdrive_color", "")) or QColor("#FF1EAD")
                spk_on = self.item.get("overdrive_sparkle", True)
                flick = 1.0
                fade_deg, full_deg = 12.0, 38.0
                for step_i in range(6):
                    a_f = (step_i + 1) / 6.0; seg_st = deg - (fade_deg * step_i / 6.0); seg_sp = -(fade_deg / 6.0 + 0.5)
                    for col_i, w_i in ((QColor(od_c.red(), od_c.green(), od_c.blue(), int(130*a_f)), 32), (QColor(od_c.red(), od_c.green(), od_c.blue(), int(245*a_f)), 17), (QColor(255,255,255,int(180*a_f)), 4)):
                        p.setPen(QPen(col_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)); p.drawArc(arc_r, int(round(seg_st*16)), int(round(seg_sp*16)))
                tip_start = deg - fade_deg; tip_len = full_deg - fade_deg
                for col_i, w_i in ((QColor(od_c.red(), od_c.green(), od_c.blue(), 145), 32), (od_c.darker(230), 24), (od_c, 17), (QColor(255,255,255,210), 4)):
                    p.setPen(QPen(col_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawArc(arc_r, int(round(tip_start*16)), -int(round(tip_len*16)))
                if spk_on:
                    tip_deg = deg - full_deg; p.setPen(Qt.PenStyle.NoPen)
                    for si in range(7):
                        ph = (si * 0.14) % 0.85; a_rad = math.radians(tip_deg + (si - 3) * 3.2)
                        r_sp = gr + (si % 3 - 1) * 7.5
                        sx_p, sy_p = cx + math.cos(a_rad) * r_sp, cy - math.sin(a_rad) * r_sp
                        p.setBrush(QBrush(QColor(od_c.lighter(170).red(), od_c.lighter(170).green(), od_c.lighter(170).blue(), int(255*(1.0-ph)))))
                        p.drawEllipse(QPointF(sx_p, sy_p), 2.5*(1.0-0.5*ph), 2.5*(1.0-0.5*ph))
            rad = math.radians(deg); bx, by, rb = cx + math.cos(rad) * gr, cy - math.sin(rad) * gr, 33.0
        else: bx, by, rb = 97.5, 97.5, 42.0
        rg = QRadialGradient(QPointF(bx, by), rb); b0 = _parse_hex_rgba(self.item.get("fill_color", "")) or QColor(th["bub_act"])
        a0 = b0.alpha() if len(str(self.item.get("fill_color","")).strip().lstrip("#"))==8 else 248; rg.setColorAt(0.0, QColor(b0.red(), b0.green(), b0.blue(), a0)); rg.setColorAt(0.65, QColor(b0.red(), b0.green(), b0.blue(), int(a0*0.86))); rg.setColorAt(1.0, QColor(b0.red(), b0.green(), b0.blue(), int(a0*0.60)))
        bh_c = (_parse_hex_rgba(self.item.get("overdrive_bubble_color", "")) or QColor("#FF1EAD")) if (is_vol and self.item.get("overdrive_enabled", True)) else c
        p.setPen(QPen(QColor(bh_c.red(), bh_c.green(), bh_c.blue(), 105), 10.0)); p.drawEllipse(QPointF(bx, by), rb, rb)
        p.setPen(QPen(bh_c, 2.5)); p.setBrush(QBrush(rg)); p.drawEllipse(QPointF(bx, by), rb, rb)
        if act == "sys_track_skip":
            rc = _parse_hex_rgba(self.item.get("skip_ring_color", "")) or QColor("#06B6D4")
            dc = _parse_hex_rgba(self.item.get("skip_dot_color", "")) or QColor("#F43F5E")
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(rc.red(), rc.green(), rc.blue(), 85), 8.5)); p.drawEllipse(QPointF(bx, by), rb + 1.5, rb + 1.5)
            p.setPen(QPen(rc, 2.8)); p.drawEllipse(QPointF(bx, by), rb + 1.5, rb + 1.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(dc.red(), dc.green(), dc.blue(), 110)); p.drawEllipse(QPointF(bx, by - rb - 1.5), 8.5, 8.5)
            p.setBrush(dc); p.drawEllipse(QPointF(bx, by - rb - 1.5), 4.8, 4.8)
            p.setBrush(QColor(255, 255, 255, 225)); p.drawEllipse(QPointF(bx, by - rb - 1.5), 2.0, 2.0)
        if act == "sys_media":
            sc1 = _parse_hex_rgba(self.item.get("seek_color_1", "")) or QColor("#06B6D4")
            sc2 = _parse_hex_rgba(self.item.get("seek_color_2", "")) or QColor("#EC4899")
            sr = QRectF(bx - rb, by - rb, rb * 2, rb * 2); p.setBrush(Qt.BrushStyle.NoBrush)
            for idx_s, sc_i in enumerate((sc1, sc2)):
                st_a = 45 + idx_s * 180
                p.setPen(QPen(QColor(sc_i.red(), sc_i.green(), sc_i.blue(), 110), 8.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawArc(sr, st_a * 16, 130 * 16)
                p.setPen(QPen(sc_i, 3.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawArc(sr, st_a * 16, 130 * 16)
        draw_orbit_icon(p, QRectF(bx-rb, by-rb, rb*2, rb*2), self.item.get("icon", "vec:volume"), QColor("#FFFFFF"), 21)
        if is_pwr:
            p.setFont(QFont("Sans", 11, QFont.Weight.Bold)); p.setPen(QColor("#D8CEE8")); p.drawText(QRectF(14, 152, 92, 26), Qt.AlignmentFlag.AlignLeft, f"Stufe {self._pwr_idx+1}/3")
        p.end()

class OrbitVisualPad(QWidget):
    def __init__(self, slots, on_pick, show_labels=True, use_sys_color=False, custom_color=""):
        super().__init__(); self.slots, self.on_pick, self.sel, self.show_labels, self.use_sys_color, self.custom_color, self._gauge = slots, on_pick, 0, show_labels, use_sys_color, custom_color, None
        self.setFixedSize(350, 350); self.setCursor(Qt.CursorShape.PointingHandCursor); self.refresh_gauge()
    def refresh_gauge(self):
        act = self.slots[self.sel].get("action", "") if 0 <= self.sel < len(self.slots) else ""
        kind = "vol" if act in ("XF86AudioMute","XF86AudioRaiseVolume","XF86AudioLowerVolume","fine_vol_up","fine_vol_down","sys_sound") else ("mic" if act in ("mic_mute","mic_vol_up","mic_vol_down") else ("bri" if act in ("XF86MonBrightnessUp","XF86MonBrightnessDown","sys_display") else ("pwr" if act in ("power_profile_cycle","sys_power") else None)))
        if not kind: self._gauge = None; self.update(); return
        def _poll(k=kind):
            try:
                import re, glob, shutil
                if k in ("vol", "mic"):
                    out = litio_daemon.subprocess.check_output(["pactl", "get-sink-volume" if k=="vol" else "get-source-volume", "@DEFAULT_SINK@" if k=="vol" else "@DEFAULT_SOURCE@"], text=True, env={**os.environ, "LC_ALL": "C"})
                    m = re.search(r"(\d+)%", out); self._gauge = (k, min(150 if k=="vol" else 100, int(m.group(1))) if m else 0)
                elif k == "pwr":
                    lst = litio_daemon.subprocess.check_output(["powerprofilesctl", "list"], text=True, stderr=litio_daemon.subprocess.DEVNULL) if shutil.which("powerprofilesctl") else ""
                    avail = [x for x in ("power-saver","balanced","performance") if f"{x}:" in lst] or ["power-saver","balanced"]
                    pm = litio_daemon.subprocess.check_output(["powerprofilesctl", "get"], text=True).strip() if shutil.which("powerprofilesctl") else "balanced"
                    self._gauge = ("pwr", int(round(((avail.index(pm) if pm in avail else 0) + 1) * 100 / len(avail))), i18n.tr({"power-saver":"Energiesparen","balanced":"Ausbalanciert","performance":"Leistung"}.get(pm, pm)))
                else:
                    bdirs = glob.glob("/sys/class/backlight/*")
                    cur, mx = (int(open(f"{next(iter(bdirs))}/brightness").read()), max(1, int(open(f"{next(iter(bdirs))}/max_brightness").read()))) if bdirs else (50, 100)
                    self._gauge = ("bri", min(100, int(round(cur * 100 / mx))))
                QTimer.singleShot(0, self.update)
            except Exception: pass
        threading.Thread(target=_poll, daemon=True).start()
    def mousePressEvent(self, ev):
        for i in range(8):
            rad = math.radians(i * 45 - 90)
            if math.hypot(ev.position().x()-(175+math.cos(rad)*115), ev.position().y()-(175+math.sin(rad)*115)) <= 40: self.sel = i; self.refresh_gauge(); self.on_pick(i); self.update(); break
    def paintEvent(self, ev):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); th = _orbit_theme(getattr(self, "use_sys_color", False), getattr(self, "custom_color", "")); asc = th["bub_act"].alpha() / 255.0
        ring = QPainterPath(); ring.addEllipse(QPointF(175,175),148,148); hole = QPainterPath(); hole.addEllipse(QPointF(175,175),82,82)
        p.setPen(QPen(th["ring_pen"], 1.5)); p.setBrush(QBrush(QColor(18,15,25,int(218*max(0.35,asc))))); p.drawPath(ring.subtracted(hole))
        g = getattr(self, "_gauge", None)
        if g:
            kind, val, *rest = g; g_txt = next(iter(rest), f"{val}%")
            glow, edge, core, hi = _gauge_colors_for(self.slots[self.sel] if 0 <= self.sel < len(self.slots) else None, kind, val, th, getattr(self, "use_sys_color", False)) #,QColor("#14532D"),QColor("#22C55E"),QColor(220,252,231,130)) if val<=40 else ((QColor(234,179,8,85),QColor("#713F12"),QColor("#EAB308"),QColor(254,249,195,130)) if val<90 else (QColor(239,68,68,125),QColor("#7F1D1D"),QColor("#EF4444"),QColor(254,202,202,165)))) if kind=="pwr" else ((th["g_glow"],th["g_edge"],th["g_core"],th["g_hi"]) if getattr(self,"use_sys_color",False) else {"vol":(QColor(168,85,247,70),QColor("#3B0764"),QColor("#A855F7"),QColor(243,232,255,115)),"mic":(QColor(14,165,233,70),QColor("#0C4A6E"),QColor("#0EA5E9"),QColor(224,242,254,115)),"bri":(QColor(234,179,8,70),QColor("#713F12"),QColor("#EAB308"),QColor(254,249,195,115))}[kind])
            p.setBrush(Qt.BrushStyle.NoBrush)
            for col_i, w_i in ((glow,28),(edge,21),(core,15),(hi,4)): p.setPen(QPen(col_i,w_i,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap)); p.drawArc(QRectF(60,60,230,230),int(((90-self.sel*45)%360)*16),-int(round(min(359.0, val*(3.58 if kind=="pwr" else 3.3))*16)))
        b_pos = []
        for i, item in enumerate(self.slots[:8]):
            rad = math.radians(i*45-90); bx, by = 175+math.cos(rad)*115, 175+math.sin(rad)*115; act = (i==self.sel); rb = 40 if act else 36; b_pos.append((bx,by,rb,act,item))
            bc = (_parse_hex_rgba(item.get("fill_color", "")) or QColor(th["bub_act"])) if act else QColor("#221C30"); rg = QRadialGradient(QPointF(bx,by),rb); c1,c2,c3 = QColor(bc),QColor(bc),QColor(bc); has_fa = act and len(str(item.get("fill_color","")).strip().lstrip("#"))==8; a0 = bc.alpha() if has_fa else int((244 if act else 226)*asc); c1.setAlpha(a0); c2.setAlpha(int(a0*(0.844 if act else 0.805))); c3.setAlpha(int(a0*(0.566 if act else 0.509))); rg.setColorAt(0.0,c1); rg.setColorAt(0.65,c2); rg.setColorAt(1.0,c3); sp = (_special_bubble_glow(item.get("action",""), g, item.get("glow_color","")) or QColor(th["bub_act_pen"])) if act else None; p.setBrush(Qt.BrushStyle.NoBrush); (p.setPen(QPen(QColor(sp.red(),sp.green(),sp.blue(),68),8.5)), p.drawEllipse(QPointF(bx,by),rb,rb), p.setPen(QPen(QColor(sp.red(),sp.green(),sp.blue(),142),4.5)), p.drawEllipse(QPointF(bx,by),rb,rb), p.setPen(QPen(sp,2.4))) if sp else p.setPen(QPen(th["bub_act_pen"] if act else th["bub_pen"],2.4 if act else 1.5)); p.setBrush(QBrush(rg)); p.drawEllipse(QPointF(bx,by),rb,rb)
            draw_orbit_icon(p, QRectF(bx-rb,by-rb,rb*2,rb*2), item.get("icon","•"), QColor("#FFFFFF") if act else th["lbl_act"], 17 if act else 15)
        if not getattr(self, "show_labels", True): return
        lf = QFont("Sans",7,QFont.Weight.Bold); lf.setItalic(True); p.setFont(lf)
        for bx, by, rb, act, item in b_pos:
            lbl = i18n.tr(item.get("label","")); lr = QRectF(max(4.0,min(242.0,bx-52)),by+rb-12,104,26); p.setPen(QColor("#0B0812"))
            for dx_o, dy_o in ((-1,0),(1,0),(0,-1),(0,1)): p.drawText(lr.translated(dx_o,dy_o),Qt.AlignmentFlag.AlignHCenter|Qt.AlignmentFlag.AlignTop|Qt.TextFlag.TextWordWrap,lbl)
            p.setPen(th["lbl_act"] if act else th["lbl"]); p.drawText(lr,Qt.AlignmentFlag.AlignHCenter|Qt.AlignmentFlag.AlignTop|Qt.TextFlag.TextWordWrap,lbl)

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

VEC_ICONS = [("vec:volume","Audio"),("vec:mic","Mikrofon"),("vec:mute","Stumm"),("vec:display","Bildschirm"),("vec:network","Netzwerk"),("vec:bluetooth","Bluetooth"),("vec:power","Energie"),("vec:updates","Updates"),("vec:settings","System / Zahnrad"),("vec:laptop","Laptop / System"),("vec:brightness","Helligkeit"),("vec:copy","Kopieren"),("vec:paste","Einfügen"),("vec:cut","Ausschneiden"),("vec:undo","Rückgängig"),("vec:play","Play/Pause"),("vec:next","Weiter"),("vec:prev","Zurück"),("vec:window","Fenster"),("vec:lock","Sperren"),("vec:search","Suche"),("vec:folder","Ordner"),("vec:bolt","Schnellaktion"),("vec:star","Favorit")]

def draw_orbit_icon(p, rect, icon_str, col, px=22):
    if not str(icon_str).startswith("vec:"):
        p.setPen(col); p.setFont(QFont("Sans", px)); p.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(icon_str or "vec:star")); return
    k = icon_str.split(":", 1)[1]; cx, cy, r = rect.center().x(), rect.center().y(), px * 0.56
    p.save(); p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(col, max(1.8, px * 0.1), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    if k in ("volume", "mute"):
        p.drawPolygon([QPointF(cx-r*0.75,cy-r*0.3),QPointF(cx-r*0.35,cy-r*0.3),QPointF(cx+r*0.1,cy-r*0.72),QPointF(cx+r*0.1,cy+r*0.72),QPointF(cx-r*0.35,cy+r*0.3),QPointF(cx-r*0.75,cy+r*0.3)])
        if k == "volume": p.drawArc(QRectF(cx-r*0.1,cy-r*0.42,r*0.65,r*0.84),-50*16,100*16); p.drawArc(QRectF(cx-r*0.25,cy-r*0.72,r*1.05,r*1.44),-50*16,100*16)
        else: p.drawLine(QPointF(cx+r*0.35,cy-r*0.3),QPointF(cx+r*0.85,cy+r*0.3)); p.drawLine(QPointF(cx+r*0.85,cy-r*0.3),QPointF(cx+r*0.35,cy+r*0.3))
    elif k == "mic": p.drawRoundedRect(QRectF(cx-r*0.26,cy-r*0.78,r*0.52,r*0.92),r*0.26,r*0.26); p.drawArc(QRectF(cx-r*0.54,cy-r*0.45,r*1.08,r*0.95),180*16,180*16); p.drawLine(QPointF(cx,cy+r*0.5),QPointF(cx,cy+r*0.85))
    elif k == "display": p.drawRoundedRect(QRectF(cx-r*0.82,cy-r*0.65,r*1.64,r*1.05),3,3); p.drawLine(QPointF(cx,cy+r*0.4),QPointF(cx,cy+r*0.75)); p.drawLine(QPointF(cx-r*0.4,cy+r*0.75),QPointF(cx+r*0.4,cy+r*0.75))
    elif k == "network": p.drawArc(QRectF(cx-r*0.85,cy-r*0.55,r*1.7,r*1.5),40*16,100*16); p.drawArc(QRectF(cx-r*0.52,cy-r*0.22,r*1.04,r*0.95),40*16,100*16); p.setBrush(col); p.drawEllipse(QPointF(cx,cy+r*0.48),r*0.12,r*0.12)
    elif k == "bluetooth":
        pts = [QPointF(cx-r*0.35,cy-r*0.38),QPointF(cx+r*0.38,cy+r*0.38),QPointF(cx,cy+r*0.78),QPointF(cx,cy-r*0.78),QPointF(cx+r*0.38,cy-r*0.38),QPointF(cx-r*0.35,cy+r*0.38)]
        for a, b in zip(pts, pts[1:]): p.drawLine(a, b)
    elif k == "power": p.drawArc(QRectF(cx-r*0.72,cy-r*0.72,r*1.44,r*1.44),125*16,290*16); p.drawLine(QPointF(cx,cy-r*0.82),QPointF(cx,cy-r*0.1))
    elif k == "updates": p.drawArc(QRectF(cx-r*0.72,cy-r*0.72,r*1.44,r*1.44),30*16,290*16); p.drawLine(QPointF(cx+r*0.62,cy-r*0.35),QPointF(cx+r*0.62,cy-r*0.72)); p.drawLine(QPointF(cx+r*0.62,cy-r*0.35),QPointF(cx+r*0.26,cy-r*0.35))
    elif k == "brightness":
        p.drawEllipse(QPointF(cx,cy),r*0.34,r*0.34)
        for a in range(0,360,45): rd=math.radians(a); p.drawLine(QPointF(cx+math.cos(rd)*r*0.54,cy+math.sin(rd)*r*0.54),QPointF(cx+math.cos(rd)*r*0.8,cy+math.sin(rd)*r*0.8))
    elif k == "settings":
        p.drawEllipse(QPointF(cx,cy),r*0.26,r*0.26); p.drawEllipse(QPointF(cx,cy),r*0.56,r*0.56)
        for a in range(0,360,45): rd=math.radians(a); p.drawLine(QPointF(cx+math.cos(rd)*r*0.56,cy+math.sin(rd)*r*0.56),QPointF(cx+math.cos(rd)*r*0.82,cy+math.sin(rd)*r*0.82))
    elif k == "laptop":
        p.drawRoundedRect(QRectF(cx-r*0.68,cy-r*0.56,r*1.36,r*0.88),2,2); p.drawLine(QPointF(cx-r*0.86,cy+r*0.44),QPointF(cx+r*0.86,cy+r*0.44))
    elif k == "copy": p.drawRoundedRect(QRectF(cx-r*0.2,cy-r*0.2,r*0.85,r*0.95),2,2); p.drawLine(QPointF(cx-r*0.55,cy+r*0.45),QPointF(cx-r*0.55,cy-r*0.65)); p.drawLine(QPointF(cx-r*0.55,cy-r*0.65),QPointF(cx+r*0.35,cy-r*0.65))
    elif k == "paste": p.drawRoundedRect(QRectF(cx-r*0.58,cy-r*0.52,r*1.16,r*1.32),3,3); p.drawRoundedRect(QRectF(cx-r*0.28,cy-r*0.74,r*0.56,r*0.32),2,2)
    elif k == "cut": p.drawEllipse(QPointF(cx-r*0.42,cy+r*0.45),r*0.24,r*0.24); p.drawEllipse(QPointF(cx+r*0.42,cy+r*0.45),r*0.24,r*0.24); p.drawLine(QPointF(cx-r*0.26,cy+r*0.26),QPointF(cx+r*0.45,cy-r*0.68)); p.drawLine(QPointF(cx+r*0.26,cy+r*0.26),QPointF(cx-r*0.45,cy-r*0.68))
    elif k == "undo": p.drawArc(QRectF(cx-r*0.55,cy-r*0.35,r*1.2,r*1.1),0*16,180*16); p.drawLine(QPointF(cx-r*0.55,cy-r*0.35),QPointF(cx-r*0.82,cy-r*0.08)); p.drawLine(QPointF(cx-r*0.55,cy-r*0.35),QPointF(cx-r*0.28,cy-r*0.08))
    elif k == "play": p.drawPolygon([QPointF(cx-r*0.65,cy-r*0.55),QPointF(cx-r*0.05,cy),QPointF(cx-r*0.65,cy+r*0.55)]); p.drawLine(QPointF(cx+r*0.25,cy-r*0.52),QPointF(cx+r*0.25,cy+r*0.52)); p.drawLine(QPointF(cx+r*0.62,cy-r*0.52),QPointF(cx+r*0.62,cy+r*0.52))
    elif k in ("next", "prev"): s = 1 if k == "next" else -1; p.drawPolygon([QPointF(cx-s*r*0.55,cy-r*0.55),QPointF(cx+s*r*0.25,cy),QPointF(cx-s*r*0.55,cy+r*0.55)]); p.drawLine(QPointF(cx+s*r*0.52,cy-r*0.52),QPointF(cx+s*r*0.52,cy+r*0.52))
    elif k == "window": p.drawRoundedRect(QRectF(cx-r*0.75,cy-r*0.62,r*1.5,r*1.24),3,3); p.drawLine(QPointF(cx-r*0.75,cy-r*0.25),QPointF(cx+r*0.75,cy-r*0.25))
    elif k == "lock": p.drawRoundedRect(QRectF(cx-r*0.55,cy-r*0.12,r*1.1,r*0.88),3,3); p.drawArc(QRectF(cx-r*0.34,cy-r*0.72,r*0.68,r*0.85),0*16,180*16)
    elif k == "search": p.drawEllipse(QPointF(cx-r*0.15,cy-r*0.15),r*0.48,r*0.48); p.drawLine(QPointF(cx+r*0.2,cy+r*0.2),QPointF(cx+r*0.72,cy+r*0.72))
    elif k == "folder": p.drawPolygon([QPointF(cx-r*0.75,cy-r*0.55),QPointF(cx-r*0.15,cy-r*0.55),QPointF(cx+r*0.05,cy-r*0.32),QPointF(cx+r*0.75,cy-r*0.32),QPointF(cx+r*0.75,cy+r*0.62),QPointF(cx-r*0.75,cy+r*0.62)])
    elif k == "bolt": p.drawPolygon([QPointF(cx+r*0.15,cy-r*0.8),QPointF(cx-r*0.45,cy+r*0.08),QPointF(cx+r*0.02,cy+r*0.08),QPointF(cx-r*0.15,cy+r*0.8),QPointF(cx+r*0.45,cy-r*0.08),QPointF(cx-r*0.02,cy-r*0.08)])
    else: p.drawEllipse(QPointF(cx,cy),r*0.65,r*0.65); p.drawEllipse(QPointF(cx,cy),r*0.18,r*0.18)
    p.restore()

WHEEL_BUBBLE_CLASSES = {
    "audio_vol":     {"actions": ("XF86AudioMute", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "fine_vol_up", "fine_vol_down", "sys_sound"), "up": "fine_vol_up", "down": "fine_vol_down", "delay": 60, "ratchet": False},
    "mic_vol":       {"actions": ("mic_mute", "mic_vol_up", "mic_vol_down"), "up": "mic_vol_up", "down": "mic_vol_down", "delay": 60, "ratchet": False},
    "brightness":    {"actions": ("XF86MonBrightnessUp", "XF86MonBrightnessDown", "sys_display", "sys_display"), "up": "bri_up", "down": "bri_down", "delay": 60, "ratchet": False},
    "power_profile": {"actions": ("power_profile_cycle", "sys_power"), "up": "power_profile_up", "down": "power_profile_down", "delay": 240, "ratchet": True, "debounce": 0.30},
    "media_seek":    {"actions": ("sys_media", "media_seek_fwd", "media_seek_back"), "up": "media_seek_fwd", "down": "media_seek_back", "delay": 55, "ratchet": False},
    "track_skip":    {"actions": ("sys_track_skip",), "up": "XF86AudioNext", "down": "XF86AudioPrev", "delay": 120, "ratchet": True, "debounce": 0.14},
}

def _special_bubble_glow(act_s, gauge_state=None, custom_hex="", slot_item=None):
    it = slot_item or {}
    c = _parse_hex_rgba(custom_hex or it.get("glow_color", ""))
    if act_s in ("XF86AudioMute", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "fine_vol_up", "fine_vol_down", "sys_sound"):
        if gauge_state and gauge_state[0] == "vol" and gauge_state[1] > 100 and it.get("overdrive_enabled", True):
            return _parse_hex_rgba(it.get("overdrive_bubble_color", "")) or _parse_hex_rgba(it.get("overdrive_color", "")) or QColor("#FF1EAD")
        return c or QColor("#A855F7")
    if act_s == "orbit_pin":
        return c or QColor("#F59E0B")
    if act_s == "sys_track_skip":
        return c or _parse_hex_rgba(it.get("skip_ring_color", "")) or QColor("#06B6D4")
    if act_s in ("sys_media", "media_seek_fwd", "media_seek_back"):
        return c or _parse_hex_rgba(it.get("seek_color_1", "")) or QColor("#06B6D4")
    if act_s in ("mic_mute", "mic_vol_up", "mic_vol_down"):
        return c or QColor("#0EA5E9")
    if act_s in ("XF86MonBrightnessUp", "XF86MonBrightnessDown", "sys_display"):
        return c or QColor("#EAB308")
    if act_s in ("power_profile_cycle", "sys_power"):
        c_lo = _parse_hex_rgba(it.get("pwr_low_color", "")) or QColor("#22C55E")
        c_md = _parse_hex_rgba(it.get("pwr_mid_color", "")) or QColor("#EAB308")
        c_hi = _parse_hex_rgba(it.get("pwr_high_color", "")) or QColor("#EF4444")
        if gauge_state and gauge_state[0] == "pwr":
            v = gauge_state[1]
            return c_lo if v <= 40 else (c_md if v < 90 else c_hi)
        return c_lo
    return c
def get_bubble_wheel_class(act):
    for cname, spec in WHEEL_BUBBLE_CLASSES.items():
        if act in spec["actions"]: return cname, spec
    return None, None

def _get_system_accent():
    cmap = {"aqua": "#1F9EDE", "blue": "#3584E4", "teal": "#009688", "green": "#2EB398", "sand": "#C5A059", "orange": "#E95420", "red": "#E01B24", "pink": "#E66199", "purple": "#9141AC", "slate": "#64748B", "grey": "#77767B", "yaru": "#E95420"}
    for cmd in (["gsettings", "get", "org.gnome.desktop.interface", "accent-color"], ["gsettings", "get", "org.cinnamon.desktop.interface", "gtk-theme"], ["gsettings", "get", "org.gnome.desktop.interface", "gtk-theme"], ["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName"]):
        try:
            out = litio_daemon.subprocess.check_output(cmd, text=True, stderr=litio_daemon.subprocess.DEVNULL).strip().strip("'\"").lower()
            for k, hx in cmap.items():
                if k in out: return QColor(hx)
        except Exception: pass
    try:
        kde = os.path.expanduser("~/.config/kdeglobals")
        if os.path.exists(kde):
            for ln in open(kde, encoding="utf-8", errors="ignore"):
                if ln.startswith("AccentColor="):
                    rgb = [int(x) for x in ln.split("=")[1].strip().split(",")[:3]]
                    return QColor(*rgb)
    except Exception: pass
    pal_c = QApplication.palette().highlight().color()
    return pal_c if pal_c.isValid() and pal_c.saturation() > 30 else QColor("#9333EA")

def _parse_hex_rgba(hx):
    h = str(hx or "").strip().lstrip("#")
    return QColor(int(h[0:2],16), int(h[2:4],16), int(h[4:6],16), int(h[6:8],16) if len(h)==8 else 255) if len(h) in (6,8) and all(c in "0123456789abcdefABCDEF" for c in h) else None

def _gauge_colors_for(slot_item, kind, val, th, use_sys):
    c = _parse_hex_rgba((slot_item or {}).get("glow_color", ""))
    if c and kind != "pwr":
        return (QColor(c.red(), c.green(), c.blue(), 80), c.darker(220), c, c.lighter(165))
    if kind == "pwr":
        it = slot_item or {}
        pulse = 0.72 + 0.28 * math.sin(time.monotonic() * 7.5) if val >= 100 else 1.0
        c_lo = _parse_hex_rgba(it.get("pwr_low_color", "")) or QColor("#22C55E")
        c_md = _parse_hex_rgba(it.get("pwr_mid_color", "")) or QColor("#EAB308")
        c_hi = _parse_hex_rgba(it.get("pwr_high_color", "")) or QColor("#EF4444")
        if val <= 40: return (QColor(c_lo.red(), c_lo.green(), c_lo.blue(), 85), c_lo.darker(240), c_lo, c_lo.lighter(170))
        if val < 90: return (QColor(c_md.red(), c_md.green(), c_md.blue(), 85), c_md.darker(240), c_md, c_md.lighter(170))
        return (QColor(c_hi.red(), c_hi.green(), c_hi.blue(), int(145*pulse)), c_hi.darker(240), QColor(c_hi.red(), c_hi.green(), c_hi.blue(), int(255*pulse)), c_hi.lighter(175))
    if use_sys: return (th["g_glow"], th["g_edge"], th["g_core"], th["g_hi"])
    return {"vol":(QColor(168,85,247,70),QColor("#3B0764"),QColor("#A855F7"),QColor(243,232,255,115)),"mic":(QColor(14,165,233,70),QColor("#0C4A6E"),QColor("#0EA5E9"),QColor(224,242,254,115)),"bri":(QColor(234,179,8,70),QColor("#713F12"),QColor("#EAB308"),QColor(254,249,195,115))}[kind]

def _orbit_theme(use_sys=False, custom_hex=""):
    c = _parse_hex_rgba(custom_hex)
    base = c if c else (_get_system_accent() if use_sys else QColor("#9333EA"))
    return {
        "ring_pen": QColor(base.red(), base.green(), base.blue(), 145),
        "bub_act": base, "bub_act_pen": base.lighter(155),
        "bub_pen": base.darker(130), "lbl": base.lighter(145), "lbl_act": base.lighter(175),
        "g_glow": QColor(base.red(), base.green(), base.blue(), 75),
        "g_edge": base.darker(220), "g_core": base.lighter(115), "g_hi": QColor(255, 255, 255, 115),
    }

class OrbitRingOverlay(QWidget):
    def __init__(self, slots, center_act="", app_icon=None, show_labels=True, show_osd=True, use_sys_color=False, custom_color=""):
        super().__init__()
        self.slots, self.hovered, self.center_act, self._c_held, self._dial_deg, self._dial_target = slots if slots else DEFAULT_SLOTS, -1, center_act, False, 0.0, 0.0
        self.app_icon = app_icon if app_icon else QIcon(); self.show_labels = show_labels; self.show_osd = show_osd; self.use_sys_color = use_sys_color; self.custom_color = custom_color
        def _tick_anim():
            sv = getattr(self, "_seek_spin_v", 0.0)
            if abs(sv) > 0.2:
                self._seek_spin_deg = (getattr(self, "_seek_spin_deg", 0.0) + sv) % 360.0
                self._seek_spin_v = sv * 0.86
                self.update()
            sd_o = getattr(self, "_skip_orb_deg", 0.0)
            if abs(sd_o) > 0.15:
                self._skip_orb_deg = sd_o * 0.80; self.update()
            elif sd_o != 0.0:
                self._skip_orb_deg = 0.0; self.update()
            elif getattr(self, "_gauge", None) and ((self._gauge[0] == "pwr" and self._gauge[1] >= 100) or (self._gauge[0] == "vol" and self._gauge[1] > 100)):
                self.update()
        _pt = QTimer(self); _pt.timeout.connect(_tick_anim); _pt.start(35)
        if self.center_act:
            litio_daemon.execute_action(self.center_act, 3, True); self._c_held = True
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.X11BypassWindowManagerHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground); self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating); self.setAttribute(Qt.WidgetAttribute.WA_X11DoNotAcceptFocus)
        self.setFixedSize(440, 440)
        pos = QCursor.pos(); scr = QApplication.primaryScreen().availableGeometry()
        self.move(max(scr.left() + 8, min(pos.x() - 220, scr.right() - 448)), max(scr.top() + 8, min(pos.y() - 220, scr.bottom() - 448)))
        self.setMouseTracking(True)
        outer = QRegion(8, 8, 424, 424, QRegion.RegionType.Ellipse)
        inner = QRegion(128, 128, 184, 184, QRegion.RegionType.Ellipse)
        self.setMask(outer.subtracted(inner))
        self._born = time.monotonic()
        def _on_ext_click(x, y, btn, pr):
            if getattr(self, "_pinned", False): return
            if self.isVisible() and pr and btn in (litio_daemon.mouse.Button.left, litio_daemon.mouse.Button.right, litio_daemon.mouse.Button.middle) and time.monotonic() - self._born > 0.25:
                dx_c, dy_c = x - (self.x() + 220), y - (self.y() + 220)
                if math.hypot(dx_c, dy_c) > 212:
                    QTimer.singleShot(0, getattr(self, "_on_hide", self.close))
        self._m_lst = litio_daemon.mouse.Listener(on_click=_on_ext_click)
        self._m_lst.daemon = True; self._m_lst.start()

    def _sync_ratchet(self, mode_req, sync_now=False):
        if isinstance(mode_req, bool): mode_req = "lock" if mode_req else "restore"
        if mode_req in ("native", False, None): mode_req = "restore"
        if getattr(self, "_ratchet_mode", "restore") == mode_req: return
        self._ratchet_mode = mode_req
        haptic_mx4.queue_smartshift_cmd(mode_req)

    def _release_center(self):
        if getattr(self, "center_act", ""):
            litio_daemon.execute_action(self.center_act, 3, False)
            if self.center_act == "Control_L":
                litio_daemon.subprocess.Popen(["xdotool", "keyup", "Control_L", "Control_R"])
        self._c_held = False
    def closeEvent(self, ev):
        try: self._m_lst.stop()
        except Exception: pass
        self._release_center(); self._sync_ratchet(False); super().closeEvent(ev)
    def _update_hover(self, gx, gy):
        dx, dy = (gx - self.x()) - 220, (gy - self.y()) - 220
        dist = math.hypot(dx, dy)
        step_d = 360.0 / max(1, len(self.slots))
        idx = int(((math.degrees(math.atan2(dy, dx)) + 90.0 - getattr(self, "_dial_deg", 0.0) + step_d * 0.5) % 360.0) // step_d) % len(self.slots) if 92 <= dist <= 212 else -1
        if idx != self.hovered:
            self.hovered = idx
            if self.center_act:
                if idx == -1 and not self._c_held: litio_daemon.execute_action(self.center_act, 3, True); self._c_held = True
                elif idx >= 0 and self._c_held: litio_daemon.execute_action(self.center_act, 3, False); self._c_held = False
            _, sp = get_bubble_wheel_class(next(itertools.islice(self.slots, idx, idx + 1), {}).get("action", "") if idx >= 0 else "")
            wm_req = "restore"
            if sp:
                it = self.slots[self.hovered]
                wm_req = it.get("wheel_mode") or ("lock" if sp.get("ratchet") else "freespin")
            self._sync_ratchet(wm_req)
            self._refresh_gauge()
            if idx >= 0: threading.Thread(target=lambda: haptic_mx4.play_haptic(0), daemon=True).start()
            self.update()

    def _write_vis_state(self):
        if getattr(self, "_pinned", False): return
        tag = getattr(self, "_vis_tag", "default")
        open(os.path.join(_RT, "litio_orbit.vis"), "w").write(f"{tag}@{self.x()},{self.y()}@{self.center_act}")
    def trigger_and_close(self):
        if self.hovered >= 0:
            act = self.slots[self.hovered].get("action", "")
            if act == "orbit_pin":
                self._pinned = not getattr(self, "_pinned", False)
                if callable(getattr(self, "_on_pin_toggle", None)):
                    self._on_pin_toggle(self, self._pinned)
                else:
                    self._write_vis_state()
                threading.Thread(target=lambda: haptic_mx4.play_haptic(1 if self._pinned else 0), daemon=True).start()
                self.update(); return
            if getattr(self, "_pinned", False):
                litio_daemon.execute_action(act, 3, True); self.update(); return
            self.hide(); QApplication.processEvents(); litio_daemon.execute_action(act, 3, True)
        self._sync_ratchet(False, sync_now=True); getattr(self, "_on_hide", self.hide)()

    def mouseMoveEvent(self, ev):
        gp = ev.globalPosition().toPoint()
        if getattr(self, "_pinned", False) and getattr(self, "_drag_off", None) is not None and (ev.buttons() & Qt.MouseButton.LeftButton):
            if getattr(self, "_dragging", False) or (gp - self._press_pos).manhattanLength() > 6:
                self._dragging = True
                scr = (QApplication.screenAt(gp) or QApplication.primaryScreen()).availableGeometry()
                nx = max(scr.left() - 120, min((gp - self._drag_off).x(), scr.right() - 320))
                ny = max(scr.top() - 120, min((gp - self._drag_off).y(), scr.bottom() - 320))
                self.move(nx, ny)
                self._write_vis_state()
                return
        self._update_hover(gp.x(), gp.y())
    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            if getattr(self, "_pinned", False):
                self._press_pos = ev.globalPosition().toPoint()
                self._drag_off = self._press_pos - self.pos()
                self._dragging = False
                return
            if self.hovered >= 0:
                self.trigger_and_close()
                if getattr(self, "_pinned", False): self._just_pinned = True
            else: self._sync_ratchet(False, sync_now=True); getattr(self, "_on_hide", self.hide)()
        elif not getattr(self, "_pinned", False):
            self._sync_ratchet(False, sync_now=True); getattr(self, "_on_hide", self.hide)()
    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton and getattr(self, "_pinned", False):
            if getattr(self, "_just_pinned", False):
                self._just_pinned = False; return
            was_drag = getattr(self, "_dragging", False)
            self._drag_off = None; self._dragging = False
            if not was_drag and self.hovered >= 0:
                self.trigger_and_close()
    def _refresh_gauge(self):
        if not (0 <= self.hovered < len(self.slots)): self._gauge = None; return
        act = self.slots[self.hovered].get("action", "")
        kind = "vol" if act in ("XF86AudioMute", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "fine_vol_up", "fine_vol_down", "sys_sound") else ("mic" if act in ("mic_mute", "mic_vol_up", "mic_vol_down") else ("bri" if act in ("XF86MonBrightnessUp", "XF86MonBrightnessDown", "sys_display", "sys_display") else ("pwr" if act in ("power_profile_cycle", "sys_power") else None)))
        if not kind: self._gauge = None; return
        def _poll(k=kind):
            try:
                if k in ("vol", "mic"):
                    trg = "@DEFAULT_SINK@" if k == "vol" else "@DEFAULT_SOURCE@"
                    cmd = "get-sink-volume" if k == "vol" else "get-source-volume"
                    import re
                    out = litio_daemon.subprocess.check_output(["pactl", cmd, trg], text=True, env={**os.environ, "LC_ALL": "C"})
                    m = re.search(r"(\d+)%", out); val = min(litio_daemon._get_max_vol(), int(m.group(1))) if m else 0
                elif k == "pwr":
                    import shutil
                    if shutil.which("powerprofilesctl"):
                        lst = litio_daemon.subprocess.check_output(["powerprofilesctl", "list"], text=True, stderr=litio_daemon.subprocess.DEVNULL)
                        avail = [x for x in ("power-saver", "balanced", "performance") if f"{x}:" in lst] or ["power-saver", "balanced"]
                        pm = litio_daemon.subprocess.check_output(["powerprofilesctl", "get"], text=True).strip()
                    elif shutil.which("system76-power"):
                        avail = ["battery", "balanced", "performance"]
                        out = litio_daemon.subprocess.check_output(["system76-power", "profile"], text=True).lower()
                        pm = next((x for x in avail if x in out), "balanced")
                    else: avail, pm = ["power-saver", "balanced"], "balanced"
                    val = int(round(((avail.index(pm) if pm in avail else 0) + 1) * 100 / len(avail)))
                    self._gauge = ("pwr", val, i18n.tr({"power-saver": "Energiesparen", "battery": "Energiesparen", "balanced": "Ausbalanciert", "performance": "Leistung"}.get(pm, pm)))
                    QTimer.singleShot(0, self.update); return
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
                self._gauge = (k, val)
                if k == "vol" and 0 <= self.hovered < len(self.slots):
                    cur_sl = self.slots[self.hovered]
                    if cur_sl.get("overdrive_ratchet", False) and cur_sl.get("overdrive_enabled", True):
                        QTimer.singleShot(0, lambda v=val, wm=(cur_sl.get("wheel_mode") or "freespin"): self._sync_ratchet("lock" if v >= 100 else wm))
                QTimer.singleShot(0, self.update)
            except Exception: pass
        threading.Thread(target=_poll, daemon=True).start()

    def wheelEvent(self, ev):
        dy = ev.angleDelta().y() or (ev.pixelDelta().y() * 8)
        if dy == 0: return
        acc = getattr(self, "_w_acc", 0)
        if (acc > 0 and dy < 0) or (acc < 0 and dy > 0): acc = 0
        acc += dy
        if abs(acc) < 45: self._w_acc = acc; return
        self._w_acc = max(-45, min(45, acc - (45 if acc > 0 else -45)))
        now_w = time.monotonic()
        if now_w - getattr(self, "_w_rate_t", 0.0) < 0.024: return
        self._w_rate_t = now_w
        up = dy > 0
        if 0 <= self.hovered < len(self.slots):
            cname, sp = get_bubble_wheel_class(self.slots[self.hovered].get("action", ""))
            if sp:
                db = sp.get("debounce", 0)
                if db:
                    now = time.monotonic()
                    if now - getattr(self, "_last_wheel_t", 0) < db: return
                    self._last_wheel_t = now
                if cname == "power_profile":
                    def _step_pwr(go_up=up, osd=self.show_osd):
                        import shutil
                        if shutil.which("powerprofilesctl"):
                            lst = litio_daemon.subprocess.check_output(["powerprofilesctl", "list"], text=True, stderr=litio_daemon.subprocess.DEVNULL)
                            avail = [x for x in ("power-saver", "balanced", "performance") if f"{x}:" in lst] or ["power-saver", "balanced"]
                            cur = litio_daemon.subprocess.check_output(["powerprofilesctl", "get"], text=True).strip()
                            idx = avail.index(cur) if cur in avail else 0
                            ni = min(len(avail) - 1, idx + 1) if go_up else max(0, idx - 1)
                            nxt = avail[ni]
                            self._gauge = ("pwr", (ni + 1) * 100.0 / len(avail), i18n.tr({"power-saver": "Energiesparen", "balanced": "Ausbalanciert", "performance": "Leistung"}.get(nxt, nxt)))
                            QTimer.singleShot(0, self.update)
                            if nxt != cur: litio_daemon.subprocess.run(["powerprofilesctl", "set", nxt], stderr=litio_daemon.subprocess.DEVNULL)
                            if osd: litio_daemon.subprocess.Popen(["notify-send", "-t", "1200", "-h", "string:x-canonical-private-synchronous:litio-pwr", "Power Profile", nxt])
                    threading.Thread(target=_step_pwr, daemon=True).start(); return
                act_w = sp["up"] if up else sp["down"]
                if cname == "track_skip":
                    self._skip_orb_deg = max(-58.0, min(58.0, getattr(self, "_skip_orb_deg", 0.0) * 0.35 + (44.0 if up else -44.0))); self.update()
                if act_w in ("media_seek_fwd", "media_seek_back"):
                    self._seek_spin_v = max(-42.0, min(42.0, getattr(self, "_seek_spin_v", 0.0) + (-24.0 if act_w == "media_seek_fwd" else 24.0)))
                    self.update()
                litio_daemon.execute_action(act_w, 3, True, show_osd=self.show_osd)
                if act_w in ("bri_up", "bri_down", "fine_vol_up", "fine_vol_down"):
                    is_b = act_w.startswith("bri_")
                    gk, gmax = ("bri", 100) if is_b else ("vol", litio_daemon._get_max_vol())
                    st_d = litio_daemon._BRI_STATE if is_b else litio_daemon._VOL_STATE
                    cur_g = self._gauge[1] if (getattr(self, "_gauge", None) and self._gauge[0] == gk) else (st_d.get("val") if st_d.get("val") is not None else 50)
                    nxt_g = max(0, min(gmax, int(cur_g) + (4 if act_w.endswith("_up") else -4)))
                    self._gauge = (gk, nxt_g)
                    if not is_b and 0 <= self.hovered < len(self.slots):
                        cur_sl = self.slots[self.hovered]
                        if cur_sl.get("overdrive_ratchet", False) and cur_sl.get("overdrive_enabled", True):
                            self._sync_ratchet("lock" if nxt_g >= 100 else (cur_sl.get("wheel_mode") or "freespin"))
                    self.update()
                else:
                    QTimer.singleShot(sp.get("delay", 80), self._refresh_gauge)
            return

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key.Key_Escape: QApplication.quit()

    def paintEvent(self, ev):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear); p.fillRect(self.rect(), Qt.GlobalColor.transparent); p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        th = _orbit_theme(self.use_sys_color, self.custom_color); asc = th["bub_act"].alpha() / 255.0
        ring = QPainterPath(); ring.addEllipse(QPointF(220, 220), 186, 186)
        hole = QPainterPath(); hole.addEllipse(QPointF(220, 220), 104, 104)
        p.setPen(QPen(th["ring_pen"], 2)); p.setBrush(QBrush(QColor(18, 15, 25, int(218 * max(0.35, asc)))))
        p.drawPath(ring.subtracted(hole))
        g = getattr(self, "_gauge", None)
        if g:
            kind, val, *rest = g; g_txt = next(iter(rest), f"{val}%")
            cur_it = self.slots[self.hovered] if 0 <= self.hovered < len(self.slots) else None
            glow, edge, core, hi = _gauge_colors_for(cur_it, kind, val, th, getattr(self, "use_sys_color", False))
            arc_r = QRectF(75, 75, 290, 290)
            st_deg = (90.0 - max(0, self.hovered) * (360.0 / max(1, len(self.slots))) - getattr(self, "_dial_deg", 0.0)) % 360.0
            base_val = min(100.0, float(val))
            span = -360 * 16 if (kind == "vol" and val >= 100) else -int(round(base_val * 3.3 * 16))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for col_i, w_i in ((glow, 42), (edge, 33), (core, 24), (hi, 6)):
                p.setPen(QPen(col_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawArc(arc_r, int(round(st_deg * 16)), span)
            cur_sl = self.slots[self.hovered] if 0 <= self.hovered < len(self.slots) else {}
            if kind == "vol" and val > 100 and cur_sl.get("overdrive_enabled", True):
                od_c = _parse_hex_rgba(cur_sl.get("overdrive_color", "")) or QColor("#FF1EAD")
                od_pct = min(50.0, float(val) - 100.0)
                od_span = -int(round(od_pct * 3.3 * 16))
                flick = (0.78 + 0.22 * math.sin(time.monotonic() * 34.0)) if cur_sl.get("overdrive_sparkle", True) else 1.0
                for col_i, w_i in ((QColor(od_c.red(), od_c.green(), od_c.blue(), int(145 * flick)), 44), (od_c.darker(230), 33), (od_c, 24), (od_c.lighter(175), 7)):
                    p.setPen(QPen(col_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    p.drawArc(arc_r, int(round(st_deg * 16)), od_span)
                if cur_sl.get("overdrive_sparkle", True):
                  t_now = time.monotonic()
                  tip_deg = st_deg - od_pct * 3.3
                for si in range(7):
                    ph = (t_now * 9.5 + si * 0.37) % 1.0
                    a_rad = math.radians(tip_deg + math.sin(t_now * 21.0 + si * 2.1) * 10.0)
                    r_sp = 145.0 + (ph - 0.5) * 34.0 + math.cos(si * 3.1 + t_now * 17.0) * 8.0
                    sx, sy = 220.0 + math.cos(a_rad) * r_sp, 220.0 - math.sin(a_rad) * r_sp
                    al = int(255 * (1.0 - ph))
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(253, 242, 248, al) if si % 2 == 0 else QColor(255, 45, 180, al))
                    sz = 3.6 * (1.0 - 0.55 * ph)
                    p.drawEllipse(QPointF(sx, sy), sz, sz)
                b_a1 = math.radians(tip_deg + 4.0)
                b_a2 = math.radians(tip_deg - 6.0)
                b_am = math.radians(tip_deg - 1.0 + math.sin(t_now * 47.0) * 4.5)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(255, 228, 246, int(240 * flick)), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawPolyline([QPointF(220 + math.cos(b_a1) * 134, 220 - math.sin(b_a1) * 134), QPointF(220 + math.cos(b_am) * 155, 220 - math.sin(b_am) * 155), QPointF(220 + math.cos(b_a2) * 136, 220 - math.sin(b_a2) * 136)])
        b_pos = []
        for i, item in enumerate(self.slots):
            rad = math.radians(i * (360.0 / len(self.slots)) - 90.0 + getattr(self, "_dial_deg", 0.0))
            bx, by = 220 + math.cos(rad) * 145, 220 + math.sin(rad) * 145; act = (i == self.hovered)
            rb = 50 if act else 45; b_pos.append((bx, by, rb, act, item))
            base_c = (_parse_hex_rgba(item.get("fill_color", "")) or QColor(th["bub_act"])) if act else QColor("#221C30")
            rg = QRadialGradient(QPointF(bx, by), rb)
            c_in, c_mid, c_out = QColor(base_c), QColor(base_c), QColor(base_c)
            has_fa = act and len(str(item.get("fill_color","")).strip().lstrip("#"))==8; a0 = base_c.alpha() if has_fa else int((244 if act else 226)*asc); c_in.setAlpha(a0); c_mid.setAlpha(int(a0*(0.844 if act else 0.805))); c_out.setAlpha(int(a0*(0.566 if act else 0.509)))
            rg.setColorAt(0.0, c_in); rg.setColorAt(0.65, c_mid); rg.setColorAt(1.0, c_out)
            is_pinned_b = (item.get("action", "") == "orbit_pin" and getattr(self, "_pinned", False))
            sp_glow = (_special_bubble_glow(item.get("action", ""), getattr(self, "_gauge", None), item.get("glow_color", "")) or QColor(th["bub_act_pen"])) if (act or is_pinned_b) else None
            if sp_glow:
                p.setBrush(Qt.BrushStyle.NoBrush)
                g_out, g_in = QColor(sp_glow), QColor(sp_glow)
                g_out.setAlpha(68); g_in.setAlpha(142)
                p.setPen(QPen(g_out, 10.5)); p.drawEllipse(QPointF(bx, by), rb, rb)
                p.setPen(QPen(g_in, 5.5)); p.drawEllipse(QPointF(bx, by), rb, rb)
                p.setPen(QPen(sp_glow, 2.8))
            else:
                p.setPen(QPen(th["bub_act_pen"] if act else th["bub_pen"], 2.8 if act else 1.8))
            p.setBrush(QBrush(rg))
            p.drawEllipse(QPointF(bx, by), rb, rb)
            if act and item.get("action", "") == "sys_track_skip":
                rc = _parse_hex_rgba(item.get("skip_ring_color", "")) or QColor("#06B6D4")
                dc = _parse_hex_rgba(item.get("skip_dot_color", "")) or QColor("#F43F5E")
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(rc.red(), rc.green(), rc.blue(), 95), 9.5)); p.drawEllipse(QPointF(bx, by), rb + 1.5, rb + 1.5)
                p.setPen(QPen(rc, 3.0)); p.drawEllipse(QPointF(bx, by), rb + 1.5, rb + 1.5)
                orb_rad = math.radians(-90.0 + getattr(self, "_skip_orb_deg", 0.0))
                ox, oy = bx + math.cos(orb_rad) * (rb + 1.5), by + math.sin(orb_rad) * (rb + 1.5)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(dc.red(), dc.green(), dc.blue(), 120)); p.drawEllipse(QPointF(ox, oy), 9.5, 9.5)
                p.setBrush(dc); p.drawEllipse(QPointF(ox, oy), 5.2, 5.2)
                p.setBrush(QColor(255, 255, 255, 230)); p.drawEllipse(QPointF(ox, oy), 2.1, 2.1)
            if act and item.get("action", "") == "sys_media":
                sc1 = _parse_hex_rgba(item.get("seek_color_1", "")) or QColor("#06B6D4")
                sc2 = _parse_hex_rgba(item.get("seek_color_2", "")) or QColor("#EC4899")
                sr = QRectF(bx - rb, by - rb, rb * 2, rb * 2); p.setBrush(Qt.BrushStyle.NoBrush)
                sd = getattr(self, "_seek_spin_deg", 0.0)
                for idx_s, sc_i in enumerate((sc1, sc2)):
                    st_a = int(round((sd + idx_s * 180.0) * 16))
                    p.setPen(QPen(QColor(sc_i.red(), sc_i.green(), sc_i.blue(), 115), 9.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawArc(sr, st_a, 132 * 16)
                    p.setPen(QPen(sc_i, 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawArc(sr, st_a, 132 * 16)
            if is_pinned_b:
                p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(sp_glow, 2.0)); p.drawEllipse(QPointF(bx, by), rb - 5, rb - 5)
            draw_orbit_icon(p, QRectF(bx - rb, by - rb, rb * 2, rb * 2), item.get("icon", "vec:star"), sp_glow if (is_pinned_b and not act) else (QColor("#FFFFFF") if act else th["lbl_act"]), 23 if act else 21)

        if not getattr(self, "show_labels", True): return
        lf = QFont("Sans", 9, QFont.Weight.Bold); lf.setItalic(True); p.setFont(lf)
        for bx, by, rb, act, item in b_pos:
            lbl = i18n.tr(item.get("label", "")); lr = QRectF(max(4.0, min(304.0, bx - 66)), by + rb - 15, 132, 30)
            p.setPen(QColor("#0B0812"))
            for dx_o, dy_o in ((-1,0),(1,0),(0,-1),(0,1)):
                p.drawText(lr.translated(dx_o, dy_o), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, lbl)
            p.setPen(th["lbl_act"] if act else th["lbl"])
            p.drawText(lr, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, lbl)

def _profs_for_dev(cfg, dev_hint=""):
    profs = cfg.get("profiles", {})
    dp = cfg.get("device_profiles", {})
    au = cfg.get("active_device_uid", "")
    if dev_hint:
        dl = dev_hint.lower()
        if au and au in dp and (au.split("|")[0].lower() in dl or dl in au.split("|")[0].lower()): return dp[au]
        for uid, dprofs in dp.items():
            mb = uid.split("|")[0].lower()
            if mb in dl or dl in mb: return dprofs
    return profs

def get_active_orbit_slots(cfg, slot=""):
    parts = slot.split("|")
    slot = parts[0] if len(parts) > 0 else ""
    dev_hint = parts[1] if len(parts) > 1 else ""
    prof_hint = parts[2] if len(parts) > 2 else ""
    profs = _profs_for_dev(cfg, dev_hint)
    wm = litio_daemon.active_wm_class()
    target_p = profs.get(prof_hint) if (prof_hint and prof_hint != "Global (Standard)" and prof_hint in profs) else None
    if target_p is None:
        for pname, pdata in profs.items():
            if pname == "Global (Standard)": continue
            wmcs = tuple(c.strip().lower() for c in pdata.get("wm_classes", ()) if c.strip()) or ((pdata.get("wm_class", "").strip().lower(),) if pdata.get("wm_class", "").strip() else (pname.lower(),))
            if any(c in wm for c in wmcs): target_p = pdata; break
    if target_p is not None:
        sl = (target_p.get("orbit_rings", {}).get(slot) if slot else None) or target_p.get("orbit_ring")
        ca = (target_p.get("orbit_centers", {}).get(slot) if slot else None) or target_p.get("orbit_center", "")
        if sl: return sl, ca, _resolve_icon(wm, False)
    gp = profs.get("Global (Standard)", {})
    g_sl = (gp.get("orbit_rings", {}).get(slot) if slot else None) or gp.get("orbit_ring") or (cfg.get("orbit_rings", {}).get(slot) if slot else None) or cfg.get("orbit_ring", DEFAULT_SLOTS)
    g_ca = (gp.get("orbit_centers", {}).get(slot) if slot else None) or gp.get("orbit_center") or (cfg.get("orbit_centers", {}).get(slot) if slot else None) or cfg.get("orbit_center", "")
    return g_sl, g_ca, _resolve_icon(wm, True)

ORBIT_TEMPLATES = {
    "Medien": [
        {
                "icon": "vec:brightness",
                "label": "Hellligkeit",
                "action": "XF86MonBrightnessUp"
        },
        {
                "icon": "vec:next",
                "label": "weiter",
                "action": "XF86AudioNext"
        },
        {
                "icon": "vec:mic",
                "label": "Mikrofon",
                "action": "mic_mute"
        },
        {
                "icon": "vec:lock",
                "label": "Sperren",
                "action": "system_lock"
        },
        {
                "icon": "vec:bolt",
                "label": "Energie",
                "action": "sys_power"
        },
        {
                "icon": "vec:bluetooth",
                "label": "Bluetooth",
                "action": "sys_bluetooth"
        },
        {
                "icon": "vec:volume",
                "label": "Audio",
                "action": "XF86AudioMute"
        },
        {
                "icon": "vec:prev",
                "label": "zurück",
                "action": "XF86AudioPrev"
        }
],
    "Standard (System & Medien)": DEFAULT_SLOTS,
    "Systemsteuerung": [
        {"icon": "vec:volume", "label": "Audio", "action": "sys_sound"},
        {"icon": "vec:updates", "label": "Updates", "action": "sys_updates"},
        {"icon": "vec:brightness", "label": "Helligkeit", "action": "XF86MonBrightnessUp"},
        {"icon": "vec:bluetooth", "label": "Bluetooth", "action": "sys_bluetooth"},
        {"icon": "vec:settings", "label": "System", "action": "sys_settings"},
        {"icon": "vec:network", "label": "Netzwerk", "action": "sys_network"},
        {"icon": "vec:mic", "label": "Mikrofon", "action": "mic_mute"},
        {"icon": "vec:bolt", "label": "Energie", "action": "sys_power"},
    ],
    "Inkscape-Werkzeuge": [
        {"icon": "↖️", "label": "Auswahl", "action": "s"},
        {"icon": "vec:cut", "label": "Bezier", "action": "b"},
        {"icon": "vec:bolt", "label": "Kalligrafie", "action": "c"},
        {"icon": "✏️", "label": "Freihand", "action": "p"},
        {"icon": "🎯", "label": "Knoten", "action": "n"},
        {"icon": "vec:folder", "label": "Text", "action": "t"},
        {"icon": "vec:updates", "label": "Pipette", "action": "d"},
        {"icon": "🖼️", "label": "Seite einpassen", "action": "5"},
    ],
    "Grafik & Brushes": [
        {"icon": "vec:bolt", "label": "Pinsel", "action": "p"},
        {"icon": "🧽", "label": "Radierer", "action": "e"},
        {"icon": "🪣", "label": "Füllen", "action": "g"},
        {"icon": "vec:updates", "label": "Pipette", "action": "o"},
        {"icon": "vec:undo", "label": "Rückgängig", "action": "Ctrl+z"},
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

def get_orbit_style(cfg, slot_name=""):
    parts = slot_name.split("|")
    slot_name = parts[0] if len(parts) > 0 else ""
    dev_hint = parts[1] if len(parts) > 1 else ""
    prof_hint = parts[2] if len(parts) > 2 else ""
    profs = _profs_for_dev(cfg, dev_hint)
    gp = profs.get("Global (Standard)", {})
    wm = litio_daemon.active_wm_class()
    pd = profs.get(prof_hint) if (prof_hint and prof_hint != "Global (Standard)" and prof_hint in profs) else next((v for k, v in profs.items() if k != "Global (Standard)" and wm and any(c in wm for c in ([x.lower() for x in v.get("wm_classes", []) if x] or [k.lower()]))), gp)
    has_app_slot = bool(slot_name and pd.get("orbit_rings", {}).get(slot_name))
    st = (pd.get("orbit_styles", {}).get(slot_name) if has_app_slot else None) or gp.get("orbit_styles", {}).get(slot_name) or cfg.get("orbit_styles", {}).get(slot_name) or {}
    return {
        "show_labels": st.get("show_labels", pd.get("orbit_show_labels", gp.get("orbit_show_labels", cfg.get("orbit_show_labels", True)))),
        "show_osd": st.get("show_osd", pd.get("orbit_show_osd", gp.get("orbit_show_osd", cfg.get("orbit_show_osd", True)))),
        "sys_color": st.get("sys_color", pd.get("orbit_sys_color", gp.get("orbit_sys_color", cfg.get("orbit_sys_color", False)))),
        "custom_color": st.get("custom_color", pd.get("orbit_custom_color", gp.get("orbit_custom_color", cfg.get("orbit_custom_color", "")))),
    }

if __name__ == "__main__":
    import fcntl
    _lk_fd = open(os.path.join(_RT, "litio_orbit.lock"), "w")
    try: fcntl.flock(_lk_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        slot_arg = next((a for a in sys.argv[1:] if a != "--daemon"), "")
        if slot_arg: open(os.path.join(_RT, "litio_orbit.cmd"), "w").write(slot_arg)
        sys.exit(0)
    open(PID_FILE, "w").write(str(os.getpid()))
    for fp in (os.path.join(_RT, "litio_orbit.vis"), os.path.join(_RT, "litio_orbit.cmd")):
        try: os.remove(fp)
        except Exception: pass
    app = QApplication(sys.argv); app.setQuitOnLastWindowClosed(False)
    CMD_F = os.path.join(_RT, "litio_orbit.cmd")
    cfg = json.load(open(PROFILES_FILE, encoding="utf-8")) if os.path.exists(PROFILES_FILE) else {}
    slot_arg = next((a for a in sys.argv[1:] if a != "--daemon"), "")
    sl, ca, ic = get_active_orbit_slots(cfg, slot_arg)
    pinned_orbits = []
    def _bind_overlay(ov):
        ov.close = ov.hide
        def _pin_cb(inst, is_p):
            if is_p:
                if inst not in pinned_orbits: pinned_orbits.append(inst)
                try: os.remove(os.path.join(_RT, "litio_orbit.vis"))
                except Exception: pass
                inst._release_center()
            else:
                global w
                if inst in pinned_orbits: pinned_orbits.remove(inst)
                if w is not inst and w.isVisible() and not getattr(w, "_pinned", False):
                    w.hide(); w._sync_ratchet(False); w._release_center()
                w = inst
                w._pinned = False; w._just_pinned = False; w._born = time.monotonic()
                if w.center_act and not w._c_held: litio_daemon.execute_action(w.center_act, 3, True); w._c_held = True
                w._write_vis_state(); w.update()
        ov._on_pin_toggle = _pin_cb
        return ov
    w = _bind_overlay(OrbitRingOverlay(sl, ca, ic, cfg.get("orbit_show_labels", True), cfg.get("orbit_show_osd", True), cfg.get("orbit_sys_color", False), cfg.get("orbit_custom_color", "")))
    def _open_for_slot(s_name):
        global w
        req_tag = s_name or "default"
        same_pinned = next((ov for ov in pinned_orbits if getattr(ov, "_vis_tag", "default") == req_tag), None)
        if same_pinned is not None:
            same_pinned._pinned = False
            _pin_cb_ref = getattr(same_pinned, "_on_pin_toggle", None)
            if callable(_pin_cb_ref): _pin_cb_ref(same_pinned, False)
            threading.Thread(target=lambda: haptic_mx4.play_haptic(0), daemon=True).start()
            return
        if getattr(w, "_pinned", False):
            w = _bind_overlay(OrbitRingOverlay(sl, ca, ic, cfg.get("orbit_show_labels", True), cfg.get("orbit_show_osd", True), cfg.get("orbit_sys_color", False), cfg.get("orbit_custom_color", "")))
            w._on_hide = _hide_orbit
        c2 = json.load(open(PROFILES_FILE, encoding="utf-8")) if os.path.exists(PROFILES_FILE) else {}
        s2, ca2, ic2 = get_active_orbit_slots(c2, s_name)
        w.slots, w.hovered, w.center_act, w._c_held = (s2 if s2 else DEFAULT_SLOTS), -1, ca2, False
        w.app_icon = ic2 if ic2 else QIcon()
        st2 = get_orbit_style(c2, s_name); w.show_labels, w.show_osd, w.use_sys_color, w.custom_color = st2["show_labels"], st2["show_osd"], st2["sys_color"], st2["custom_color"]
        w._gauge = None; w._born = time.monotonic(); w._ratchet_forced = False; w._ratchet_mode = "restore"; w._dial_deg = 0.0; w._dial_target = 0.0; w._pinned = False; w._vis_tag = s_name or "default"
        pos = QCursor.pos(); scr = QApplication.primaryScreen().availableGeometry()
        w.move(max(scr.left() + 8, min(pos.x() - 220, scr.right() - 448)), max(scr.top() + 8, min(pos.y() - 220, scr.bottom() - 448)))
        if w.center_act: litio_daemon.execute_action(w.center_act, 3, True); w._c_held = True
        w.update(); w.show(); w.raise_()
        w._write_vis_state()
    def _hide_orbit():
        if w.isVisible():
            w._pinned = False; w.hide(); w._sync_ratchet(False); w._release_center()
        try: os.remove(os.path.join(_RT, "litio_orbit.vis"))
        except Exception: pass
    def _poll_cmd():
        if os.path.exists(CMD_F):
            try:
                cmd = open(CMD_F, encoding="utf-8").read(128).strip(); os.remove(CMD_F)
                if not cmd or len(cmd) > 256 or ".." in cmd or "/" in cmd or "\\" in cmd or any(ord(c) < 32 for c in cmd): return
                if cmd == "__HIDE__": _hide_orbit()
                elif cmd == "__TRIGGER__": w.trigger_and_close(); _hide_orbit()
                elif cmd in ("__DIAL_NEXT__", "__DIAL_PREV__"):
                    st_a = 360.0 / max(1, len(w.slots))
                    w._dial_target += st_a if cmd == "__DIAL_NEXT__" else -st_a
                    threading.Thread(target=lambda: haptic_mx4.play_haptic(0), daemon=True).start()
                else: _open_for_slot(cmd)
            except Exception as ex: import traceback; traceback.print_exc(); sys.stderr.flush()
        if w.isVisible():
            diff_d = w._dial_target - w._dial_deg
            if abs(diff_d) > 0.15:
                w._dial_deg += diff_d * 0.42
                w.update()
            elif diff_d != 0.0:
                w._dial_deg = w._dial_target; w.update()
            w._update_hover(QCursor.pos().x(), QCursor.pos().y())
    w._on_hide = _hide_orbit
    signal.signal(signal.SIGTERM, lambda *_: QTimer.singleShot(0, QApplication.quit))
    t = QTimer(); t.timeout.connect(_poll_cmd); t.start(10)
    if "--daemon" not in sys.argv: _open_for_slot(slot_arg)
    try: sys.exit(app.exec())
    finally:
        for fp in (PID_FILE, os.path.join(_RT, "litio_orbit.vis")):
            try: os.remove(fp)
            except Exception: pass
