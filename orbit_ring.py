import itertools
#!/usr/bin/env python3
import os, sys, json, math, signal, threading
from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.QtCore import Qt, QPointF, QRectF, QTimer
from PyQt6.QtGui import QPainter, QRegion, QIcon, QColor, QPen, QBrush, QFont, QCursor, QPainterPath, QRadialGradient

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import haptic_mx4, litio_daemon, i18n

PROFILES_FILE = os.path.expanduser("~/.config/litio-optionless/profiles.json")
PID_FILE = "/tmp/litio_orbit.pid"
import time
VEC_ICONS = [("vec:volume","Audio"),("vec:mic","Mikrofon"),("vec:mute","Stumm"),("vec:display","Bildschirm"),("vec:network","Netzwerk"),("vec:bluetooth","Bluetooth"),("vec:power","Energie"),("vec:updates","Updates"),("vec:settings","System / Zahnrad"),("vec:laptop","Laptop / System"),("vec:brightness","Helligkeit"),("vec:copy","Kopieren"),("vec:paste","Einfügen"),("vec:cut","Ausschneiden"),("vec:undo","Rückgängig"),("vec:play","Play/Pause"),("vec:next","Weiter"),("vec:prev","Zurück"),("vec:window","Fenster"),("vec:lock","Sperren"),("vec:search","Suche"),("vec:folder","Ordner"),("vec:bolt","Schnellaktion"),("vec:star","Favorit")]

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
    elif k == "window": p.drawRoundedRect(QRectF(cx-r*0.75,cy-r*0.62,r*1.5,r*1.24),3,3); p.drawLine(QPointF(cx-r*0.75,cy-r*0.25),QPointF(cx+r*0.75,cy-r*0.25))
    elif k == "lock": p.drawRoundedRect(QRectF(cx-r*0.55,cy-r*0.12,r*1.1,r*0.88),3,3); p.drawArc(QRectF(cx-r*0.34,cy-r*0.72,r*0.68,r*0.85),0*16,180*16)
    elif k == "search": p.drawEllipse(QPointF(cx-r*0.15,cy-r*0.15),r*0.48,r*0.48); p.drawLine(QPointF(cx+r*0.2,cy+r*0.2),QPointF(cx+r*0.72,cy+r*0.72))
    elif k == "folder": p.drawPolygon([QPointF(cx-r*0.75,cy-r*0.55),QPointF(cx-r*0.15,cy-r*0.55),QPointF(cx+r*0.05,cy-r*0.32),QPointF(cx+r*0.75,cy-r*0.32),QPointF(cx+r*0.75,cy+r*0.62),QPointF(cx-r*0.75,cy+r*0.62)])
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
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); th = _orbit_theme(getattr(self, "use_sys_color", False), getattr(self, "custom_color", ""))
        ring = QPainterPath(); ring.addEllipse(QPointF(175,175),148,148); hole = QPainterPath(); hole.addEllipse(QPointF(175,175),82,82)
        p.setPen(QPen(th["ring_pen"], 1.5)); p.setBrush(QBrush(QColor(18,15,25,int(218*max(0.35,asc))))); p.drawPath(ring.subtracted(hole))
        g = getattr(self, "_gauge", None)
        if g:
            kind, val, *rest = g; g_txt = next(iter(rest), f"{val}%")
            glow, edge, core, hi = ((QColor(34,197,94,85),QColor("#14532D"),QColor("#22C55E"),QColor(220,252,231,130)) if val<=40 else ((QColor(234,179,8,85),QColor("#713F12"),QColor("#EAB308"),QColor(254,249,195,130)) if val<90 else (QColor(239,68,68,125),QColor("#7F1D1D"),QColor("#EF4444"),QColor(254,202,202,165)))) if kind=="pwr" else ((th["g_glow"],th["g_edge"],th["g_core"],th["g_hi"]) if getattr(self,"use_sys_color",False) else {"vol":(QColor(168,85,247,70),QColor("#3B0764"),QColor("#A855F7"),QColor(243,232,255,115)),"mic":(QColor(14,165,233,70),QColor("#0C4A6E"),QColor("#0EA5E9"),QColor(224,242,254,115)),"bri":(QColor(234,179,8,70),QColor("#713F12"),QColor("#EAB308"),QColor(254,249,195,115))}[kind])
            p.setBrush(Qt.BrushStyle.NoBrush)
            for col_i, w_i in ((glow,28),(edge,21),(core,15),(hi,4)): p.setPen(QPen(col_i,w_i,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap)); p.drawArc(QRectF(60,60,230,230),int(((90-self.sel*45)%360)*16),-int(round(min(359.0, val*(3.58 if kind=="pwr" else 3.3))*16)))
        b_pos = []
        for i, item in enumerate(self.slots[:8]):
            rad = math.radians(i*45-90); bx, by = 175+math.cos(rad)*115, 175+math.sin(rad)*115; act = (i==self.sel); rb = 40 if act else 36; b_pos.append((bx,by,rb,act,item))
            bc = QColor(th["bub_act"] if act else QColor("#221C30")); rg = QRadialGradient(QPointF(bx,by),rb); c1,c2,c3 = QColor(bc),QColor(bc),QColor(bc); c1.setAlpha(int((244 if act else 226)*asc)); c2.setAlpha(int((206 if act else 182)*asc)); c3.setAlpha(int((138 if act else 115)*asc)); rg.setColorAt(0.0,c1); rg.setColorAt(0.65,c2); rg.setColorAt(1.0,c3); sp = _special_bubble_glow(item.get("action",""), g) if act else None; p.setBrush(Qt.BrushStyle.NoBrush); (p.setPen(QPen(QColor(sp.red(),sp.green(),sp.blue(),68),8.5)), p.drawEllipse(QPointF(bx,by),rb,rb), p.setPen(QPen(QColor(sp.red(),sp.green(),sp.blue(),142),4.5)), p.drawEllipse(QPointF(bx,by),rb,rb), p.setPen(QPen(sp,2.4))) if sp else p.setPen(QPen(th["bub_act_pen"] if act else th["bub_pen"],2.4 if act else 1.5)); p.setBrush(QBrush(rg)); p.drawEllipse(QPointF(bx,by),rb,rb)
            draw_orbit_icon(p, QRectF(bx-rb,by-rb,rb*2,rb*2), item.get("icon","•"), QColor("#FFFFFF") if act else th["lbl_act"], 17 if act else 15)
        if g:
            fnt = QFont("Sans",11 if len(g_txt)>5 else 20,QFont.Weight.Bold); fnt.setItalic(True); p.setFont(fnt); p.setPen(QColor("#0B0812"))
            for dx_o, dy_o in ((-1,0),(1,0),(0,-1),(0,1)): p.drawText(QRectF(115+dx_o,151+dy_o,120,48),Qt.AlignmentFlag.AlignCenter,g_txt)
            p.setPen(QColor("#FFFFFF")); p.drawText(QRectF(115,151,120,48),Qt.AlignmentFlag.AlignCenter,g_txt)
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
}

def _special_bubble_glow(act_s, gauge_state=None):
    if act_s in ("XF86AudioMute", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "fine_vol_up", "fine_vol_down", "sys_sound"):
        if gauge_state and gauge_state[0] == "vol" and gauge_state[1] > 100:
            return QColor("#FF1EAD")
        return QColor("#A855F7")
    if act_s in ("mic_mute", "mic_vol_up", "mic_vol_down"):
        return QColor("#0EA5E9")
    if act_s in ("XF86MonBrightnessUp", "XF86MonBrightnessDown", "sys_display"):
        return QColor("#EAB308")
    if act_s in ("power_profile_cycle", "sys_power"):
        if gauge_state and gauge_state[0] == "pwr":
            v = gauge_state[1]
            return QColor("#22C55E") if v <= 40 else (QColor("#EAB308") if v < 90 else QColor("#EF4444"))
        return QColor("#22C55E")
    return None

def get_bubble_wheel_class(act):
    for cname, spec in WHEEL_BUBBLE_CLASSES.items():
        if act in spec["actions"]: return cname, spec
    return None, None

def _get_system_accent():
    try:
        out = litio_daemon.subprocess.check_output(["gsettings", "get", "org.cinnamon.desktop.interface", "gtk-theme"], text=True, stderr=litio_daemon.subprocess.DEVNULL).strip().strip("'\"").lower()
        cmap = {"aqua": "#1F9EDE", "blue": "#3584E4", "teal": "#009688", "green": "#2EB398", "sand": "#C5A059", "orange": "#E95420", "red": "#E01B24", "pink": "#E66199", "purple": "#9141AC", "grey": "#77767B", "yaru": "#E95420"}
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
    def __init__(self, slots, center_act="", app_icon=None, show_labels=True, show_osd=True, use_sys_color=False):
        super().__init__()
        self.slots, self.hovered, self.center_act, self._c_held = slots if slots else DEFAULT_SLOTS, -1, center_act, False
        self.app_icon = app_icon if app_icon else QIcon(); self.show_labels = show_labels; self.show_osd = show_osd; self.use_sys_color = use_sys_color; self.custom_color = custom_color; _pt = QTimer(self); _pt.timeout.connect(lambda: self.update() if getattr(self, "_gauge", None) and ((self._gauge[0] == "pwr" and self._gauge[1] >= 100) or (self._gauge[0] == "vol" and self._gauge[1] > 100)) else None); _pt.start(45)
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
        self._born = time.monotonic()
        def _on_ext_click(x, y, btn, pr):
            if pr and time.monotonic() - self._born > 0.25:
                dx_c, dy_c = x - (self.x() + 220), y - (self.y() + 220)
                if not (92 <= math.hypot(dx_c, dy_c) <= 212):
                    QTimer.singleShot(0, self.close)
        self._m_lst = litio_daemon.mouse.Listener(on_click=_on_ext_click)
        self._m_lst.daemon = True; self._m_lst.start()

    def _sync_ratchet(self, mode_req, sync_now=False):
        if isinstance(mode_req, bool): mode_req = "lock" if mode_req else "restore"
        if mode_req in ("native", False, None): mode_req = "restore"
        if getattr(self, "_ratchet_mode", "restore") == mode_req: return
        self._ratchet_mode = mode_req
        haptic_mx4.queue_smartshift_cmd(mode_req)

    def closeEvent(self, ev):
        try: self._m_lst.stop()
        except Exception: pass
        self._sync_ratchet(False); super().closeEvent(ev)
    def _update_hover(self, gx, gy):
        dx, dy = (gx - self.x()) - 220, (gy - self.y()) - 220
        dist = math.hypot(dx, dy)
        idx = int(((math.degrees(math.atan2(dy, dx)) + 90 + 22.5) % 360) // 45) % len(self.slots) if 92 <= dist <= 212 else -1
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

    def trigger_and_close(self):
        if self.hovered >= 0:
            act = self.slots[self.hovered].get("action", "")
            self.hide(); QApplication.processEvents(); litio_daemon.execute_action(act, 3, True)
        self._sync_ratchet(False, sync_now=True); QApplication.quit()

    def mouseMoveEvent(self, ev): self._update_hover(int(ev.globalPosition().x()), int(ev.globalPosition().y()))
    def mousePressEvent(self, ev): self.trigger_and_close() if (ev.button() == Qt.MouseButton.LeftButton and self.hovered >= 0) else (self._sync_ratchet(False, sync_now=True), QApplication.quit())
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
                self._gauge = (k, val); QTimer.singleShot(0, self.update)
            except Exception: pass
        threading.Thread(target=_poll, daemon=True).start()

    def wheelEvent(self, ev):
        dy = ev.angleDelta().y()
        if dy == 0: return
        acc = getattr(self, "_w_acc", 0)
        if (acc > 0 and dy < 0) or (acc < 0 and dy > 0): acc = 0
        acc += dy
        if abs(acc) < 90: self._w_acc = acc; return
        self._w_acc = max(-90, min(90, acc - (90 if acc > 0 else -90)))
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
                litio_daemon.execute_action(act_w, 3, True, show_osd=self.show_osd)
                if act_w in ("bri_up", "bri_down", "fine_vol_up", "fine_vol_down"):
                    is_b = act_w.startswith("bri_")
                    gk, gmax = ("bri", 100) if is_b else ("vol", litio_daemon._get_max_vol())
                    st_d = litio_daemon._BRI_STATE if is_b else litio_daemon._VOL_STATE
                    cur_g = self._gauge[1] if (getattr(self, "_gauge", None) and self._gauge[0] == gk) else (st_d.get("val") if st_d.get("val") is not None else 50)
                    nxt_g = max(0, min(gmax, int(cur_g) + (4 if act_w.endswith("_up") else -4)))
                    self._gauge = (gk, nxt_g)
                    self.update()
                else:
                    QTimer.singleShot(sp.get("delay", 80), self._refresh_gauge)
            return
        if getattr(self, "_c_held", False) and self.center_act:
            if self.center_act == "Control_L":
                litio_daemon.subprocess.Popen(["xdotool", "key", "--clearmodifiers", "ctrl+plus" if up else "ctrl+minus"])
            else:
                litio_daemon.subprocess.Popen(["xdotool", "click", "4" if up else "5"])
    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key.Key_Escape: QApplication.quit()

    def paintEvent(self, ev):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear); p.fillRect(self.rect(), Qt.GlobalColor.transparent); p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        th = _orbit_theme(self.use_sys_color, self.custom_color); asc = th["base"].alpha() / 255.0
        ring = QPainterPath(); ring.addEllipse(QPointF(220, 220), 186, 186)
        hole = QPainterPath(); hole.addEllipse(QPointF(220, 220), 104, 104)
        p.setPen(QPen(th["ring_pen"], 2)); p.setBrush(QBrush(QColor(18, 15, 25, 218)))
        p.drawPath(ring.subtracted(hole))
        g = getattr(self, "_gauge", None)
        if g:
            kind, val, *rest = g; g_txt = next(iter(rest), f"{val}%")
            if kind == "pwr":
                pulse = 0.72 + 0.28 * math.sin(time.monotonic() * 7.5) if val >= 100 else 1.0
                if val <= 40: glow, edge, core, hi = QColor(34,197,94,85), QColor("#14532D"), QColor("#22C55E"), QColor(220,252,231,130)
                elif val < 90: glow, edge, core, hi = QColor(234,179,8,85), QColor("#713F12"), QColor("#EAB308"), QColor(254,249,195,130)
                else: glow, edge, core, hi = QColor(239,68,68,int(145*pulse)), QColor("#7F1D1D"), QColor(239,68,68,int(255*pulse)), QColor(254,202,202,int(190*pulse))
            elif getattr(self, "use_sys_color", False): glow, edge, core, hi = th["g_glow"], th["g_edge"], th["g_core"], th["g_hi"]
            else: glow, edge, core, hi = {"vol": (QColor(168,85,247,70), QColor("#3B0764"), QColor("#A855F7"), QColor(243,232,255,115)), "mic": (QColor(14,165,233,70), QColor("#0C4A6E"), QColor("#0EA5E9"), QColor(224,242,254,115)), "bri": (QColor(234,179,8,70), QColor("#713F12"), QColor("#EAB308"), QColor(254,249,195,115))}[kind]
            arc_r = QRectF(75, 75, 290, 290)
            st_deg = (90 - max(0, self.hovered) * (360 / max(1, len(self.slots)))) % 360
            base_val = min(100.0, float(val))
            span = -360 * 16 if (kind == "vol" and val >= 100) else -int(round(base_val * 3.3 * 16))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for col_i, w_i in ((glow, 42), (edge, 33), (core, 24), (hi, 6)):
                p.setPen(QPen(col_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawArc(arc_r, int(round(st_deg * 16)), span)
            if kind == "vol" and val > 100:
                od_pct = min(50.0, float(val) - 100.0)
                od_span = -int(round(od_pct * 3.3 * 16))
                flick = 0.78 + 0.22 * math.sin(time.monotonic() * 34.0)
                for col_i, w_i in ((QColor(255, 30, 173, int(145 * flick)), 44), (QColor("#831843"), 33), (QColor("#FF1EAD"), 24), (QColor(253, 242, 248, int(240 * flick)), 7)):
                    p.setPen(QPen(col_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    p.drawArc(arc_r, int(round(st_deg * 16)), od_span)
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
            fnt = QFont("Sans", 15 if len(g_txt) > 5 else 30, QFont.Weight.Bold); fnt.setItalic(True); p.setFont(fnt)
            p.setPen(QColor("#0B0812"))
            for dx_o, dy_o in ((-2,0),(2,0),(0,-2),(0,2),(-1,-1),(1,1),(-1,1),(1,-1)):
                p.drawText(QRectF(152 + dx_o, 188 + dy_o, 136, 64), Qt.AlignmentFlag.AlignCenter, g_txt)
            p.setPen(QColor("#FFFFFF")); p.drawText(QRectF(152, 188, 136, 64), Qt.AlignmentFlag.AlignCenter, g_txt)
        b_pos = []
        for i, item in enumerate(self.slots):
            rad = math.radians(i * (360 / len(self.slots)) - 90)
            bx, by = 220 + math.cos(rad) * 145, 220 + math.sin(rad) * 145; act = (i == self.hovered)
            rb = 50 if act else 45; b_pos.append((bx, by, rb, act, item))
            base_c = QColor(th["bub_act"] if act else QColor("#221C30"))
            rg = QRadialGradient(QPointF(bx, by), rb)
            c_in, c_mid, c_out = QColor(base_c), QColor(base_c), QColor(base_c)
            c_in.setAlpha(244 if act else 226); c_mid.setAlpha(206 if act else 182); c_out.setAlpha(138 if act else 115)
            rg.setColorAt(0.0, c_in); rg.setColorAt(0.65, c_mid); rg.setColorAt(1.0, c_out)
            sp_glow = _special_bubble_glow(item.get("action", ""), getattr(self, "_gauge", None)) if act else None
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
            draw_orbit_icon(p, QRectF(bx - rb, by - rb, rb * 2, rb * 2), item.get("icon", "vec:star"), QColor("#FFFFFF") if act else th["lbl_act"], 23 if act else 21)

        if not getattr(self, "show_labels", True): return
        lf = QFont("Sans", 9, QFont.Weight.Bold); lf.setItalic(True); p.setFont(lf)
        for bx, by, rb, act, item in b_pos:
            lbl = i18n.tr(item.get("label", "")); lr = QRectF(max(4.0, min(304.0, bx - 66)), by + rb - 15, 132, 30)
            p.setPen(QColor("#0B0812"))
            for dx_o, dy_o in ((-1,0),(1,0),(0,-1),(0,1)):
                p.drawText(lr.translated(dx_o, dy_o), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, lbl)
            p.setPen(th["lbl_act"] if act else th["lbl"])
            p.drawText(lr, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, lbl)

def get_active_orbit_slots(cfg, slot=""):
    wm = litio_daemon.active_wm_class()
    for pname, pdata in cfg.get("profiles", {}).items():
        if pname == "Global (Standard)": continue
        wmcs = tuple(c.strip().lower() for c in pdata.get("wm_classes", ()) if c.strip()) or ((pdata.get("wm_class", "").strip().lower(),) if pdata.get("wm_class", "").strip() else ())
        if any(c in wm for c in wmcs):
            sl = (pdata.get("orbit_rings", {}).get(slot) if slot else None) or pdata.get("orbit_ring")
            ca = (pdata.get("orbit_centers", {}).get(slot) if slot else None) or pdata.get("orbit_center", "")
            if sl: return sl, ca, _resolve_icon(wm, False)
    g_sl = (cfg.get("orbit_rings", {}).get(slot) if slot else None) or cfg.get("orbit_ring", DEFAULT_SLOTS)
    g_ca = (cfg.get("orbit_centers", {}).get(slot) if slot else None) or cfg.get("orbit_center", "")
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


class OrbitVisualPad(QWidget):
    def __init__(self, slots, on_pick, show_labels=True, use_sys_color=False, custom_color=""):
        super().__init__(); self.slots, self.on_pick, self.sel, self.show_labels, self.use_sys_color, self._gauge = slots, on_pick, 0, show_labels, use_sys_color, None
        self.setFixedSize(310, 310); self.setCursor(Qt.CursorShape.PointingHandCursor); self.refresh_gauge()
    def refresh_gauge(self):
        act = self.slots[self.sel].get("action", "") if 0 <= self.sel < len(self.slots) else ""
        kind = "vol" if act in ("XF86AudioMute","XF86AudioRaiseVolume","XF86AudioLowerVolume","fine_vol_up","fine_vol_down","sys_sound") else ("mic" if act in ("mic_mute","mic_vol_up","mic_vol_down") else ("bri" if act in ("XF86MonBrightnessUp","XF86MonBrightnessDown","sys_display") else ("pwr" if act in ("power_profile_cycle","sys_power") else None)))
        if not kind: self._gauge = None; self.update(); return
        def _poll(k=kind):
            try:
                import re, glob, shutil
                if k in ("vol", "mic"):
                    out = litio_daemon.subprocess.check_output(["pactl", "get-sink-volume" if k=="vol" else "get-source-volume", "@DEFAULT_SINK@" if k=="vol" else "@DEFAULT_SOURCE@"], text=True, env={**os.environ, "LC_ALL": "C"})
                    m = re.search(r"(\d+)%", out); self._gauge = (k, min(100, int(m.group(1))) if m else 0)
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
            if math.hypot(ev.position().x()-(155+math.cos(rad)*102), ev.position().y()-(155+math.sin(rad)*102)) <= 38: self.sel = i; self.refresh_gauge(); self.on_pick(i); self.update(); break
    def paintEvent(self, ev):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); th = _orbit_theme(getattr(self, "use_sys_color", False))
        ring = QPainterPath(); ring.addEllipse(QPointF(155,155),132,132); hole = QPainterPath(); hole.addEllipse(QPointF(155,155),72,72)
        p.setPen(QPen(th["ring_pen"], 1.5)); p.setBrush(QBrush(QColor(22,18,30,210))); p.drawPath(ring.subtracted(hole))
        g = getattr(self, "_gauge", None)
        if g:
            kind, val, *rest = g; g_txt = next(iter(rest), f"{val}%")
            glow, edge, core, hi = ((QColor(34,197,94,85),QColor("#14532D"),QColor("#22C55E"),QColor(220,252,231,130)) if val<=40 else ((QColor(234,179,8,85),QColor("#713F12"),QColor("#EAB308"),QColor(254,249,195,130)) if val<90 else (QColor(239,68,68,125),QColor("#7F1D1D"),QColor("#EF4444"),QColor(254,202,202,165)))) if kind=="pwr" else ((th["g_glow"],th["g_edge"],th["g_core"],th["g_hi"]) if getattr(self,"use_sys_color",False) else {"vol":(QColor(168,85,247,70),QColor("#3B0764"),QColor("#A855F7"),QColor(243,232,255,115)),"mic":(QColor(14,165,233,70),QColor("#0C4A6E"),QColor("#0EA5E9"),QColor(224,242,254,115)),"bri":(QColor(234,179,8,70),QColor("#713F12"),QColor("#EAB308"),QColor(254,249,195,115))}[kind])
            p.setBrush(Qt.BrushStyle.NoBrush)
            for col_i, w_i in ((glow,28),(edge,21),(core,15),(hi,4)): p.setPen(QPen(col_i,w_i,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap)); p.drawArc(QRectF(53,53,204,204),int(((90-self.sel*45)%360)*16),-int(round(min(359.0, val*(3.58 if kind=="pwr" else 3.3))*16)))
        b_pos = []
        for i, item in enumerate(self.slots[:8]):
            rad = math.radians(i*45-90); bx, by = 155+math.cos(rad)*102, 155+math.sin(rad)*102; act = (i==self.sel); rb = 36 if act else 33; b_pos.append((bx,by,rb,act,item))
            p.setPen(QPen(th["bub_act_pen"] if act else th["bub_pen"],2.2 if act else 1.4)); p.setBrush(QBrush(th["bub_act"] if act else QColor("#231E30"))); p.drawEllipse(QPointF(bx,by),rb,rb)
            draw_orbit_icon(p, QRectF(bx-rb,by-rb,rb*2,rb*2), item.get("icon","•"), QColor("#FFFFFF") if act else th["lbl_act"], 17 if act else 15)
        if g:
            fnt = QFont("Sans",11 if len(g_txt)>5 else 20,QFont.Weight.Bold); fnt.setItalic(True); p.setFont(fnt); p.setPen(QColor("#0B0812"))
            for dx_o, dy_o in ((-1,0),(1,0),(0,-1),(0,1)): p.drawText(QRectF(95+dx_o,133+dy_o,120,44),Qt.AlignmentFlag.AlignCenter,g_txt)
            p.setPen(QColor("#FFFFFF")); p.drawText(QRectF(95,133,120,44),Qt.AlignmentFlag.AlignCenter,g_txt)
        if not getattr(self, "show_labels", True): return
        lf = QFont("Sans",7,QFont.Weight.Bold); lf.setItalic(True); p.setFont(lf)
        for bx, by, rb, act, item in b_pos:
            lbl = i18n.tr(item.get("label","")); lr = QRectF(max(2.0,min(224.0,bx-42)),by+rb-11,84,24); p.setPen(QColor("#0B0812"))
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
}

def _special_bubble_glow(act_s, gauge_state=None):
    if act_s in ("XF86AudioMute", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "fine_vol_up", "fine_vol_down", "sys_sound"):
        if gauge_state and gauge_state[0] == "vol" and gauge_state[1] > 100:
            return QColor("#FF1EAD")
        return QColor("#A855F7")
    if act_s in ("mic_mute", "mic_vol_up", "mic_vol_down"):
        return QColor("#0EA5E9")
    if act_s in ("XF86MonBrightnessUp", "XF86MonBrightnessDown", "sys_display"):
        return QColor("#EAB308")
    if act_s in ("power_profile_cycle", "sys_power"):
        if gauge_state and gauge_state[0] == "pwr":
            v = gauge_state[1]
            return QColor("#22C55E") if v <= 40 else (QColor("#EAB308") if v < 90 else QColor("#EF4444"))
        return QColor("#22C55E")
    return None

def get_bubble_wheel_class(act):
    for cname, spec in WHEEL_BUBBLE_CLASSES.items():
        if act in spec["actions"]: return cname, spec
    return None, None

def _get_system_accent():
    try:
        out = litio_daemon.subprocess.check_output(["gsettings", "get", "org.cinnamon.desktop.interface", "gtk-theme"], text=True, stderr=litio_daemon.subprocess.DEVNULL).strip().strip("'\"").lower()
        cmap = {"aqua": "#1F9EDE", "blue": "#3584E4", "teal": "#009688", "green": "#2EB398", "sand": "#C5A059", "orange": "#E95420", "red": "#E01B24", "pink": "#E66199", "purple": "#9141AC", "grey": "#77767B", "yaru": "#E95420"}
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

def _orbit_theme(use_sys=False):
    base = _get_system_accent() if use_sys else QColor("#9333EA")
    return {
        "ring_pen": QColor(base.red(), base.green(), base.blue(), 145),
        "bub_act": base, "bub_act_pen": base.lighter(155),
        "bub_pen": base.darker(130), "lbl": base.lighter(145), "lbl_act": base.lighter(175),
        "g_glow": QColor(base.red(), base.green(), base.blue(), 75),
        "g_edge": base.darker(220), "g_core": base.lighter(115), "g_hi": QColor(255, 255, 255, 115),
    }

class OrbitRingOverlay(QWidget):
    def __init__(self, slots, center_act="", app_icon=None, show_labels=True, show_osd=True, use_sys_color=False):
        super().__init__()
        self.slots, self.hovered, self.center_act, self._c_held = slots if slots else DEFAULT_SLOTS, -1, center_act, False
        self.app_icon = app_icon if app_icon else QIcon(); self.show_labels = show_labels; self.show_osd = show_osd; self.use_sys_color = use_sys_color; _pt = QTimer(self); _pt.timeout.connect(lambda: self.update() if getattr(self, "_gauge", None) and ((self._gauge[0] == "pwr" and self._gauge[1] >= 100) or (self._gauge[0] == "vol" and self._gauge[1] > 100)) else None); _pt.start(45)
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
        self._born = time.monotonic()
        def _on_ext_click(x, y, btn, pr):
            if pr and time.monotonic() - self._born > 0.25:
                dx_c, dy_c = x - (self.x() + 220), y - (self.y() + 220)
                if not (92 <= math.hypot(dx_c, dy_c) <= 212):
                    QTimer.singleShot(0, self.close)
        self._m_lst = litio_daemon.mouse.Listener(on_click=_on_ext_click)
        self._m_lst.daemon = True; self._m_lst.start()

    def _sync_ratchet(self, mode_req, sync_now=False):
        if isinstance(mode_req, bool): mode_req = "lock" if mode_req else "restore"
        if mode_req in ("native", False, None): mode_req = "restore"
        if getattr(self, "_ratchet_mode", "restore") == mode_req: return
        self._ratchet_mode = mode_req
        haptic_mx4.queue_smartshift_cmd(mode_req)

    def closeEvent(self, ev):
        try: self._m_lst.stop()
        except Exception: pass
        self._sync_ratchet(False); super().closeEvent(ev)
    def _update_hover(self, gx, gy):
        dx, dy = (gx - self.x()) - 220, (gy - self.y()) - 220
        dist = math.hypot(dx, dy)
        idx = int(((math.degrees(math.atan2(dy, dx)) + 90 + 22.5) % 360) // 45) % len(self.slots) if 92 <= dist <= 212 else -1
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

    def trigger_and_close(self):
        if self.hovered >= 0:
            act = self.slots[self.hovered].get("action", "")
            self.hide(); QApplication.processEvents(); litio_daemon.execute_action(act, 3, True)
        self._sync_ratchet(False, sync_now=True); QApplication.quit()

    def mouseMoveEvent(self, ev): self._update_hover(int(ev.globalPosition().x()), int(ev.globalPosition().y()))
    def mousePressEvent(self, ev): self.trigger_and_close() if (ev.button() == Qt.MouseButton.LeftButton and self.hovered >= 0) else (self._sync_ratchet(False, sync_now=True), QApplication.quit())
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
                self._gauge = (k, val); QTimer.singleShot(0, self.update)
            except Exception: pass
        threading.Thread(target=_poll, daemon=True).start()

    def wheelEvent(self, ev):
        dy = ev.angleDelta().y()
        if dy == 0: return
        acc = getattr(self, "_w_acc", 0)
        if (acc > 0 and dy < 0) or (acc < 0 and dy > 0): acc = 0
        acc += dy
        if abs(acc) < 90: self._w_acc = acc; return
        self._w_acc = max(-90, min(90, acc - (90 if acc > 0 else -90)))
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
                litio_daemon.execute_action(act_w, 3, True, show_osd=self.show_osd)
                if act_w in ("bri_up", "bri_down", "fine_vol_up", "fine_vol_down"):
                    is_b = act_w.startswith("bri_")
                    gk, gmax = ("bri", 100) if is_b else ("vol", litio_daemon._get_max_vol())
                    st_d = litio_daemon._BRI_STATE if is_b else litio_daemon._VOL_STATE
                    cur_g = self._gauge[1] if (getattr(self, "_gauge", None) and self._gauge[0] == gk) else (st_d.get("val") if st_d.get("val") is not None else 50)
                    nxt_g = max(0, min(gmax, int(cur_g) + (4 if act_w.endswith("_up") else -4)))
                    self._gauge = (gk, nxt_g)
                    self.update()
                else:
                    QTimer.singleShot(sp.get("delay", 80), self._refresh_gauge)
            return
        if getattr(self, "_c_held", False) and self.center_act:
            if self.center_act == "Control_L":
                litio_daemon.subprocess.Popen(["xdotool", "key", "--clearmodifiers", "ctrl+plus" if up else "ctrl+minus"])
            else:
                litio_daemon.subprocess.Popen(["xdotool", "click", "4" if up else "5"])
    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key.Key_Escape: QApplication.quit()

    def paintEvent(self, ev):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear); p.fillRect(self.rect(), Qt.GlobalColor.transparent); p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        th = _orbit_theme(getattr(self, "use_sys_color", False))
        ring = QPainterPath(); ring.addEllipse(QPointF(220, 220), 186, 186)
        hole = QPainterPath(); hole.addEllipse(QPointF(220, 220), 104, 104)
        p.setPen(QPen(th["ring_pen"], 2)); p.setBrush(QBrush(QColor(18, 15, 25, 218)))
        p.drawPath(ring.subtracted(hole))
        g = getattr(self, "_gauge", None)
        if g:
            kind, val, *rest = g; g_txt = next(iter(rest), f"{val}%")
            if kind == "pwr":
                pulse = 0.72 + 0.28 * math.sin(time.monotonic() * 7.5) if val >= 100 else 1.0
                if val <= 40: glow, edge, core, hi = QColor(34,197,94,85), QColor("#14532D"), QColor("#22C55E"), QColor(220,252,231,130)
                elif val < 90: glow, edge, core, hi = QColor(234,179,8,85), QColor("#713F12"), QColor("#EAB308"), QColor(254,249,195,130)
                else: glow, edge, core, hi = QColor(239,68,68,int(145*pulse)), QColor("#7F1D1D"), QColor(239,68,68,int(255*pulse)), QColor(254,202,202,int(190*pulse))
            elif getattr(self, "use_sys_color", False): glow, edge, core, hi = th["g_glow"], th["g_edge"], th["g_core"], th["g_hi"]
            else: glow, edge, core, hi = {"vol": (QColor(168,85,247,70), QColor("#3B0764"), QColor("#A855F7"), QColor(243,232,255,115)), "mic": (QColor(14,165,233,70), QColor("#0C4A6E"), QColor("#0EA5E9"), QColor(224,242,254,115)), "bri": (QColor(234,179,8,70), QColor("#713F12"), QColor("#EAB308"), QColor(254,249,195,115))}[kind]
            arc_r = QRectF(75, 75, 290, 290)
            st_deg = (90 - max(0, self.hovered) * (360 / max(1, len(self.slots)))) % 360
            base_val = min(100.0, float(val))
            span = -360 * 16 if (kind == "vol" and val >= 100) else -int(round(base_val * 3.3 * 16))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for col_i, w_i in ((glow, 42), (edge, 33), (core, 24), (hi, 6)):
                p.setPen(QPen(col_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawArc(arc_r, int(round(st_deg * 16)), span)
            if kind == "vol" and val > 100:
                od_pct = min(50.0, float(val) - 100.0)
                od_span = -int(round(od_pct * 3.3 * 16))
                flick = 0.78 + 0.22 * math.sin(time.monotonic() * 34.0)
                for col_i, w_i in ((QColor(255, 30, 173, int(145 * flick)), 44), (QColor("#831843"), 33), (QColor("#FF1EAD"), 24), (QColor(253, 242, 248, int(240 * flick)), 7)):
                    p.setPen(QPen(col_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    p.drawArc(arc_r, int(round(st_deg * 16)), od_span)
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
            fnt = QFont("Sans", 15 if len(g_txt) > 5 else 30, QFont.Weight.Bold); fnt.setItalic(True); p.setFont(fnt)
            p.setPen(QColor("#0B0812"))
            for dx_o, dy_o in ((-2,0),(2,0),(0,-2),(0,2),(-1,-1),(1,1),(-1,1),(1,-1)):
                p.drawText(QRectF(152 + dx_o, 188 + dy_o, 136, 64), Qt.AlignmentFlag.AlignCenter, g_txt)
            p.setPen(QColor("#FFFFFF")); p.drawText(QRectF(152, 188, 136, 64), Qt.AlignmentFlag.AlignCenter, g_txt)
        b_pos = []
        for i, item in enumerate(self.slots):
            rad = math.radians(i * (360 / len(self.slots)) - 90)
            bx, by = 220 + math.cos(rad) * 145, 220 + math.sin(rad) * 145; act = (i == self.hovered)
            rb = 50 if act else 45; b_pos.append((bx, by, rb, act, item))
            base_c = QColor(th["bub_act"] if act else QColor("#221C30"))
            rg = QRadialGradient(QPointF(bx, by), rb)
            c_in, c_mid, c_out = QColor(base_c), QColor(base_c), QColor(base_c)
            c_in.setAlpha(244 if act else 226); c_mid.setAlpha(206 if act else 182); c_out.setAlpha(138 if act else 115)
            rg.setColorAt(0.0, c_in); rg.setColorAt(0.65, c_mid); rg.setColorAt(1.0, c_out)
            sp_glow = _special_bubble_glow(item.get("action", ""), getattr(self, "_gauge", None)) if act else None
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
            draw_orbit_icon(p, QRectF(bx - rb, by - rb, rb * 2, rb * 2), item.get("icon", "vec:star"), QColor("#FFFFFF") if act else th["lbl_act"], 23 if act else 21)

        if not getattr(self, "show_labels", True): return
        lf = QFont("Sans", 9, QFont.Weight.Bold); lf.setItalic(True); p.setFont(lf)
        for bx, by, rb, act, item in b_pos:
            lbl = i18n.tr(item.get("label", "")); lr = QRectF(max(4.0, min(304.0, bx - 66)), by + rb - 15, 132, 30)
            p.setPen(QColor("#0B0812"))
            for dx_o, dy_o in ((-1,0),(1,0),(0,-1),(0,1)):
                p.drawText(lr.translated(dx_o, dy_o), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, lbl)
            p.setPen(th["lbl_act"] if act else th["lbl"])
            p.drawText(lr, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, lbl)

def get_active_orbit_slots(cfg, slot=""):
    wm = litio_daemon.active_wm_class()
    for pname, pdata in cfg.get("profiles", {}).items():
        if pname == "Global (Standard)": continue
        wmcs = tuple(c.strip().lower() for c in pdata.get("wm_classes", ()) if c.strip()) or ((pdata.get("wm_class", "").strip().lower(),) if pdata.get("wm_class", "").strip() else ())
        if any(c in wm for c in wmcs):
            sl = (pdata.get("orbit_rings", {}).get(slot) if slot else None) or pdata.get("orbit_ring")
            ca = (pdata.get("orbit_centers", {}).get(slot) if slot else None) or pdata.get("orbit_center", "")
            if sl: return sl, ca, _resolve_icon(wm, False)
    g_sl = (cfg.get("orbit_rings", {}).get(slot) if slot else None) or cfg.get("orbit_ring", DEFAULT_SLOTS)
    g_ca = (cfg.get("orbit_centers", {}).get(slot) if slot else None) or cfg.get("orbit_center", "")
    return g_sl, g_ca, _resolve_icon(wm, True)

if __name__ == "__main__":
    import fcntl
    _lk_fd = open("/tmp/litio_orbit.lock", "w")
    try: fcntl.flock(_lk_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        slot_arg = next((a for a in sys.argv[1:] if a != "--daemon"), "")
        if slot_arg: open("/tmp/litio_orbit.cmd", "w").write(slot_arg)
        sys.exit(0)
    open(PID_FILE, "w").write(str(os.getpid()))
    app = QApplication(sys.argv); app.setQuitOnLastWindowClosed(False)
    CMD_F = "/tmp/litio_orbit.cmd"
    cfg = json.load(open(PROFILES_FILE, encoding="utf-8")) if os.path.exists(PROFILES_FILE) else {}
    slot_arg = next((a for a in sys.argv[1:] if a != "--daemon"), "")
    sl, ca, ic = get_active_orbit_slots(cfg, slot_arg)
    w = OrbitRingOverlay(sl, ca, ic, cfg.get("orbit_show_labels", True), cfg.get("orbit_show_osd", True), cfg.get("orbit_sys_color", False), cfg.get("orbit_custom_color", ""))
    w.close = w.hide
    def _open_for_slot(s_name):
        c2 = json.load(open(PROFILES_FILE, encoding="utf-8")) if os.path.exists(PROFILES_FILE) else {}
        s2, ca2, ic2 = get_active_orbit_slots(c2, s_name)
        w.slots, w.hovered, w.center_act, w._c_held = (s2 if s2 else DEFAULT_SLOTS), -1, ca2, False
        w.app_icon = ic2 if ic2 else QIcon()
        w.show_labels, w.show_osd, w.use_sys_color, w.custom_color = c2.get("orbit_show_labels", True), c2.get("orbit_show_osd", True), c2.get("orbit_sys_color", False), c2.get("orbit_custom_color", "")
        w._gauge = None; w._born = time.monotonic(); w._ratchet_forced = False; w._ratchet_mode = "restore"
        pos = QCursor.pos(); scr = QApplication.primaryScreen().availableGeometry()
        w.move(max(scr.left() + 8, min(pos.x() - 220, scr.right() - 448)), max(scr.top() + 8, min(pos.y() - 220, scr.bottom() - 448)))
        if w.center_act: litio_daemon.execute_action(w.center_act, 3, True); w._c_held = True
        w.update(); w.show(); w.raise_(); w.activateWindow()
        open("/tmp/litio_orbit.vis", "w").write(s_name or "default")
    def _hide_orbit():
        if w.isVisible():
            w.hide(); w._sync_ratchet(False)
            if getattr(w, "_c_held", False) and w.center_act: litio_daemon.execute_action(w.center_act, 3, False); w._c_held = False
        try: os.remove("/tmp/litio_orbit.vis")
        except Exception: pass
    def _poll_cmd():
        if os.path.exists(CMD_F):
            try:
                cmd = open(CMD_F).read().strip(); os.remove(CMD_F)
                if cmd == "__HIDE__": _hide_orbit()
                elif cmd == "__TRIGGER__": w.trigger_and_close(); _hide_orbit()
                else: _open_for_slot(cmd)
            except Exception: pass
        if w.isVisible(): w._update_hover(QCursor.pos().x(), QCursor.pos().y())
    signal.signal(signal.SIGTERM, lambda *_: QTimer.singleShot(0, QApplication.quit))
    t = QTimer(); t.timeout.connect(_poll_cmd); t.start(10)
    if "--daemon" not in sys.argv: _open_for_slot(slot_arg)
    try: sys.exit(app.exec())
    finally:
        for fp in (PID_FILE, "/tmp/litio_orbit.vis"):
            try: os.remove(fp)
            except Exception: pass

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

