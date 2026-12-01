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
