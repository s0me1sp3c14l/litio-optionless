#!/usr/bin/env python3
import os, sys, json, math, signal, threading
from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.QtCore import Qt, QPointF, QRectF, QTimer
from PyQt6.QtGui import QPainter, QRegion, QIcon, QColor, QPen, QBrush, QFont, QCursor, QPainterPath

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
        {"icon": "vec:volume", "label": "Audio", "action": "XF86AudioMute"},
        {"icon": "vec:updates", "label": "Updates", "action": "sys_updates"},
        {"icon": "vec:brightness", "label": "Helligkeit", "action": "XF86MonBrightnessUp"},
        {"icon": "vec:bluetooth", "label": "Bluetooth", "action": "sys_bluetooth"},
        {"icon": "vec:settings", "label": "System", "action": "sys_settings"},
        {"icon": "vec:network", "label": "Netzwerk", "action": "sys_network"},
        {"icon": "vec:mic", "label": "Mikrofon", "action": "mic_mute"},
        {"icon": "vec:bolt", "label": "Energie", "action": "sys_power"},
    ]

ORBIT_TEMPLATES = {
    "Standard (System & Medien)": DEFAULT_SLOTS,
    "Systemsteuerung": [
        {"icon": "vec:volume", "label": "Audio", "action": "XF86AudioMute"},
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
    def __init__(self, slots, on_pick, show_labels=True, use_sys_color=False):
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
    w = OrbitRingOverlay(sl, ca, ic, cfg.get("orbit_show_labels", True), cfg.get("orbit_show_osd", True), cfg.get("orbit_sys_color", False))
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
        {"icon": "vec:volume", "label": "Audio", "action": "XF86AudioMute"},
        {"icon": "vec:mic", "label": "Mikrofon", "action": "mic_mute"},
        {"icon": "vec:display", "label": "Bildschirme", "action": "sys_display"},
        {"icon": "vec:network", "label": "Netzwerk", "action": "sys_network"},
        {"icon": "vec:power", "label": "Energie", "action": "sys_power"},
        {"icon": "vec:updates", "label": "Updates", "action": "sys_updates"},
        {"icon": "vec:bluetooth", "label": "Bluetooth", "action": "sys_bluetooth"},
        {"icon": "vec:settings", "label": "System", "action": "sys_settings"},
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
