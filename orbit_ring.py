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
