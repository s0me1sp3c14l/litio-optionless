#!/usr/bin/env python3
import os, sys, json, subprocess, threading
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QCheckBox,
    QComboBox, QLineEdit, QSpinBox, QFrame, QWidget, QScrollArea, QApplication
)
from PyQt6.QtCore import Qt, QRectF, QSize, QTimer
from PyQt6.QtGui import QColor, QPixmap, QPainter, QIcon, QCursor
import i18n, bubble_plugins

from PyQt6.QtWidgets import QListWidget, QListWidgetItem
from PyQt6.QtCore import QPoint, QRect
def _close_all_cb_pops():
    app = QApplication.instance()
    if not app: return
    for p_old in list(getattr(app, "_litio_cb_pops", [])):
        try: p_old.hide()
        except Exception: pass

def _nongrab_cb_show(self):
    _close_all_cb_pops()
    old_p = getattr(self, "_custom_pop", None)
    if old_p is not None:
        try: old_p.hide(); old_p.deleteLater()
        except Exception: pass
    lw = QListWidget()
    lw.setWindowFlags(Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
    lw.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
    lw.setMouseTracking(True)
    lw.setIconSize(self.iconSize())
    lw.setStyleSheet(
        "QListWidget { background-color: #16131E; border: 1px solid #8B5CF6; border-radius: 8px; padding: 4px; outline: 0; } "
        "QListWidget::item { padding: 6px 10px; border-radius: 5px; color: #EDE8F5; } "
        "QListWidget::item:selected { background-color: #6B21A8; color: #FFFFFF; font-weight: 700; } "
        "QListWidget::item:hover { background-color: #9333EA; color: #FFFFFF; font-weight: 700; }"
    )
    for idx in range(self.count()):
        it = QListWidgetItem(self.itemIcon(idx), self.itemText(idx))
        it.setData(Qt.ItemDataRole.UserRole, idx)
        if not self.model().flags(self.model().index(idx, 0)) & Qt.ItemFlag.ItemIsEnabled:
            it.setFlags(Qt.ItemFlag.NoItemFlags)
            it.setForeground(QColor("#8E82A6"))
        lw.addItem(it)
    if 0 <= self.currentIndex() < lw.count():
        lw.setCurrentRow(self.currentIndex())
    pos = self.mapToGlobal(QPoint(0, self.height() + 2))
    w_pop = max(self.width(), 240)
    h_pop = min(380, max(44, lw.count() * 31 + 10))
    scr = (QApplication.screenAt(pos) or QApplication.primaryScreen()).availableGeometry()
    if pos.y() + h_pop > scr.bottom():
        pos.setY(max(scr.top() + 6, self.mapToGlobal(QPoint(0, 0)).y() - h_pop - 2))
    lw.setGeometry(min(pos.x(), scr.right() - w_pop - 6), pos.y(), w_pop, h_pop)
    def _pick(item):
        r = item.data(Qt.ItemDataRole.UserRole)
        if r is not None: self.setCurrentIndex(int(r))
        lw.hide()
    lw.itemClicked.connect(_pick)
    self._custom_pop = lw
    lw.show(); lw.raise_()
    app = QApplication.instance()
    if app:
        pops = getattr(app, "_litio_cb_pops", None)
        if pops is None:
            pops = []; app._litio_cb_pops = pops
        if lw not in pops: pops.append(lw)
        if not getattr(app, "_litio_cb_global_flt", None):
            class _GlobalCbFlt(QObject):
                def eventFilter(ef_s, obj, ev):
                    et = ev.type()
                    if et in (ev.Type.MouseButtonPress, ev.Type.NonClientAreaMouseButtonPress):
                        gp = ev.globalPosition().toPoint() if hasattr(ev, "globalPosition") else QCursor.pos()
                        for p_cur in list(getattr(app, "_litio_cb_pops", [])):
                            try:
                                if p_cur.isVisible() and not p_cur.geometry().contains(gp):
                                    p_cur.hide()
                            except RuntimeError:
                                pass
                    elif et == ev.Type.KeyPress and getattr(ev, "key", lambda: 0)() == Qt.Key.Key_Escape:
                        for p_cur in list(getattr(app, "_litio_cb_pops", [])):
                            try:
                                if p_cur.isVisible():
                                    p_cur.hide(); return True
                            except RuntimeError:
                                pass
                    return False
            app._litio_cb_global_flt = _GlobalCbFlt(app)
            app.installEventFilter(app._litio_cb_global_flt)
QComboBox.showPopup = _nongrab_cb_show

EDITOR_CSS = """
QToolTip { background-color: #1E182E; color: #F5F2FA; border: 1px solid #A855F7; border-radius: 6px; padding: 5px 8px; font-size: 11px; }
QDialog { background-color: #13101B; color: #EDE8F5; }
QLabel { color: #EDE8F5; font-size: 12px; background: transparent; }
QCheckBox { color: #EDE8F5; font-size: 12px; spacing: 8px; }
QComboBox, QLineEdit, QSpinBox { background-color: #1E192B; border: 1px solid #352D4A; border-radius: 7px; padding: 5px 9px; color: #F3F0F8; }
QComboBox:hover, QLineEdit:hover { border-color: #9333EA; }
QPushButton#AccentBtn { background-color: #9333EA; color: #FFFFFF; border: none; border-radius: 8px; padding: 8px 16px; font-weight: 700; }
QPushButton#SecondaryBtn { background-color: #221C30; color: #E8E3F2; border: 1px solid #352D4A; border-radius: 8px; padding: 6px 12px; font-weight: 600; }
"""

def _clear_lay(lay):
    while lay.count():
        it = lay.takeAt(0)
        if it.widget(): it.widget().deleteLater()
        elif it.layout(): _clear_lay(it.layout())

DATA_SOURCES = [
    {"value": "none", "label": "— Aus / Keine Darstellung —"},
    {"value": "audio_wave_smooth", "label": "🌊 Audio-Stream (geglättete Waveform)"},
    {"value": "audio_vol", "label": "🔊 System-Lautstärke (0–150 %)"},
    {"value": "media_pos", "label": "⏩ Media Track-Fortschritt & Spulen"},
    {"value": "audio_balance", "label": "⚖️ Audio-Balance (Links ↔ Rechts)"},
    {"value": "track_skip", "label": "⏮️⏭️ Track Vor / Zurück"},
    {"value": "timer_scale", "label": "⏱️ Timer / Stoppuhr-Skala"},
    {"value": "brightness", "label": "☀️ Bildschirm-Helligkeit"},
    {"value": "system_cpu", "label": "⚡ Systemlast / Akku (geglättet)"}
]

def composition_schema(slot_item):
    return [
        {"key": "comp_center", "type": "select", "label": "1️⃣ Bubble-Mitte Ausdruck", "options": [
            {"value": "icon", "label": "🖼️ Zustands-Icon"},
            {"value": "waveform", "label": "🌊 Audio-Waveform (mittig in Bubble)"},
            {"value": "both", "label": "✨ Zustands-Icon + Audio-Waveform"}
        ], "default": slot_item.get("center_display", "icon")},
        {"key": "comp_outline_scroll", "type": "select", "label": "2️⃣ Outline-Ring 1 (Scrollrad)", "options": DATA_SOURCES, "default": "audio_vol"},
        {"key": "comp_outline_thumb", "type": "select", "label": "3️⃣ Outline-Ring 2 (Daumenrad)", "options": DATA_SOURCES, "default": "none"},
        {"key": "comp_donut_gauge", "type": "select", "label": "4️⃣ Donut-Gauge / Skala (ab Bubble)", "options": DATA_SOURCES, "default": "audio_vol"},
        {"key": "comp_donut_hole", "type": "select", "label": "🕳️ Donut-Zentrum (Loch-Schutz!)", "options": [
            {"value": "hole_passthrough", "label": "🕳️ Echtes durchklickbares Loch (Standard)"},
            {"value": "hole_waveform", "label": "🌊 Audio-Waveform im Zentrum (Loch deaktiviert)"}
        ], "default": "hole_passthrough"},
    ]

def render_schema(parent_w, layout, schema, cfg, on_change=None):
    import orbit_ring
    tr = i18n.tr
    for fld in schema:
        fk, ft = fld.get("key"), fld.get("type", "bool")
        if not fk: continue
        flbl = tr(fld.get("label", fk)); cur = cfg.get(fk, fld.get("default"))
        if ft == "bool":
            cb = QCheckBox(flbl); cb.setChecked(bool(cur))
            cb.toggled.connect(lambda v, k=fk: (cfg.update({k: bool(v)}), on_change() if on_change else None)); layout.addWidget(cb)
        elif ft in ("int", "slider"):
            rw = QHBoxLayout(); rw.addWidget(QLabel(flbl))
            sp = QSpinBox(); sp.setRange(int(fld.get("min", 0)), int(fld.get("max", 999))); sp.setValue(int(cur or 0))
            sp.valueChanged.connect(lambda v, k=fk: (cfg.update({k: int(v)}), on_change() if on_change else None)); rw.addWidget(sp); layout.addLayout(rw)
        elif ft == "select":
            rw = QHBoxLayout(); rw.addWidget(QLabel(flbl)); cmb = QComboBox()
            for opt in fld.get("options", []):
                val = opt.get("value") if isinstance(opt, dict) else opt
                lbl = tr(opt.get("label", str(val))) if isinstance(opt, dict) else tr(str(opt))
                cmb.addItem(lbl, val)
            if cmb.findData(cur) >= 0: cmb.setCurrentIndex(cmb.findData(cur))
            cmb.currentIndexChanged.connect(lambda i, c=cmb, k=fk: (cfg.update({k: c.itemData(i)}), on_change() if on_change else None)); rw.addWidget(cmb, 1); layout.addLayout(rw)
        elif ft == "color":
            rw = QHBoxLayout(); rw.setSpacing(8)
            sw = QPushButton(); sw.setFixedSize(30, 26); sw.setCursor(Qt.CursorShape.PointingHandCursor)
            ed = QLineEdit(str(cur or "")); ed.setFixedWidth(96)
            def _upd_sw(hx, btn=sw):
                c = orbit_ring._parse_hex_rgba(hx) or orbit_ring._get_system_accent() or QColor("#A855F7")
                btn.setStyleSheet(f"background-color: {c.name()}; border: 1px solid #EDE8F5; border-radius: 6px;")
            _upd_sw(str(cur or ""))
            def _pick_c(*_args, k=fk, e=ed, b=sw):
                ic = orbit_ring._parse_hex_rgba(e.text()) or QColor("#A855F7"); box = []
                gc = f"import gi;gi.require_version('Gtk','3.0');from gi.repository import Gtk,Gdk;Gtk.init([]);cp=Gtk.CssProvider();cp.load_from_data(b'window,dialog{{background-color:#161221;color:#EDE8F5;}}button.suggested-action{{background:#9333EA;color:#FFFFFF;}}');Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),cp,800);dlg=Gtk.ColorChooserDialog(title='LiTiO Farbauswahl');dlg.set_use_alpha(True);dlg.set_keep_above(True);dlg.set_property('show-editor',True);c=Gdk.RGBA({ic.red()/255.0:.6f},{ic.green()/255.0:.6f},{ic.blue()/255.0:.6f},{ic.alpha()/255.0:.6f});dlg.set_rgba(c);dlg.show_all();res=dlg.run();rc=dlg.get_rgba();dlg.destroy();print(f'#{{int(round(rc.red*255)):02X}}{{int(round(rc.green*255)):02X}}{{int(round(rc.blue*255)):02X}}{{int(round(rc.alpha*255)):02X}}' if res==Gtk.ResponseType.OK else '')"
                def _wrk():
                    r = subprocess.run([sys.executable if __import__("importlib.util").util.find_spec("gi") else "/usr/bin/python3", "-c", gc], capture_output=True, text=True)
                    box.append(r.stdout.strip())
                t = threading.Thread(target=_wrk, daemon=True); t.start()
                def _poll():
                    if t.is_alive(): QTimer.singleShot(80, _poll); return
                    if box and box[0]:
                        hx = box[0]; e.setText(hx); cfg[k] = hx; _upd_sw(hx, b)
                        if on_change: on_change()
                QTimer.singleShot(80, _poll)
            sw.clicked.connect(_pick_c)
            ed.textChanged.connect(lambda v, k=fk, b=sw: (cfg.update({k: v.strip()}), _upd_sw(v.strip(), b), on_change() if on_change else None))
            rst_c = QPushButton("↺"); rst_c.setObjectName("SecondaryBtn"); rst_c.setFixedSize(26, 26); rst_c.setToolTip(tr("Systemfarbe übernehmen"))
            rst_c.clicked.connect(lambda _, k=fk, e=ed, b=sw: (e.setText(""), cfg.pop(k, None), _upd_sw("", b), on_change() if on_change else None))
            rw.addWidget(QLabel(flbl), 1); rw.addWidget(ed); rw.addWidget(sw); rw.addWidget(rst_c); layout.addLayout(rw)
        else:
            rw = QHBoxLayout(); rw.addWidget(QLabel(flbl)); ed = QLineEdit(str(cur or ""))
            ed.textChanged.connect(lambda v, k=fk: (cfg.update({k: v}), on_change() if on_change else None)); rw.addWidget(ed, 1); layout.addLayout(rw)

from PyQt6.QtWidgets import QPlainTextEdit

AI_PLUGIN_PROMPT = """You are the LiTiO-Optionless BubbleKit Idealizer. Your goal is to turn the user's idea for an interactive Orbit Bubble into a smooth, cleanly structured LiTiO Bubble Plugin.

INTERACTION PROTOCOL (Progressive Refinement):
- Phase 1 (Clarification): If the user's idea leaves interaction details open, ask 2–3 concise, high-impact questions (e.g., whether Scrollwheel vs. Thumbwheel should drive the Bubble Outline vs. the Orbit Donut Gauge, whether detents/ratchet or smooth freespin fits best, and what visual/haptic/chime feedback should happen at thresholds).
- Phase 2 (Final Output): Once confirmed (or if the user already gave full specs), output ONLY a single valid JSON object (no markdown fences or prose outside the JSON) matching this exact schema:
{
  "plugin_id": "unique_snake_case_id",
  "name": "Display Name",
  "category": "Produktivität & Zeit | Audio & Medien | System & Energie | Konnektivität | Display & Optik | Gaming | Workflow & Office | Graphic & Creative",
  "description": "Concise functional summary",
  "default_icon": "vec:play",
  "default_label": "Short Label",
  "primary_action": "sys_custom",
  "default_glow": "#A855F7",
  "context_menu": [{"id": "main_1", "label": "⚡ Direktaktion 1", "cmd": "..."}],
  "states": {
    "idle": {"label": "Ready", "icon": "vec:play", "color": "#A855F7", "badge": "RDY"},
    "active": {"label": "Active", "icon": "vec:bolt", "color": "#10B981", "badge": "RUN"}
  },
  "click_modes": [
    {"id": "toggle", "label": "⏯️ Start / Pause"}
  ],
  "config_schema": [
    {"key": "smoothness", "type": "int", "label": "Animation Smoothness (%)", "default": 85, "min": 10, "max": 100},
    {"key": "outline_scale_ticks", "type": "bool", "label": "Scale Ticks on Bubble Outline", "default": false},
    {"key": "show_scale_ticks", "type": "bool", "label": "Scale Ticks on Orbit Gauge", "default": false},
    {"key": "idle_color", "type": "color", "state": "idle", "label": "Ready Color", "default": "#A855F7"},
    {"key": "active_color", "type": "color", "state": "active", "label": "Active Color", "default": "#10B981"}
  ],
  "python_code": "from bubble_plugins import BubblePlugin, trigger_mx4_haptic, play_smooth_chime\nimport time\n\nclass Plugin(BubblePlugin):\n    wheel_spec = {\x27up\x27: \x27step_up\x27, \x27down\x27: \x27step_down\x27, \x27delay\x27: 50, \x27ratchet\x27: False}\n    has_thumbwheel = True\n    def get_bubble_value_text(self, slot_item):\n        return None  # Optional 2-digit primary value centered inside the bubble\n    def get_center_overlay(self, slot_item, hovered=False, active_scroll=False):\n        return None  # Text inside the donut center ONLY while hovered/active_scroll; return None otherwise so the real click-through desktop hole stays open!\n    def get_gauge_layers(self, slot_item, hovered=False):\n        return None  # List of layered sub-gauges starting at bubble origin: [{\x27value\x27: 0.5, \x27color\x27: \x27#A855F7\x27, \x27start_angle\x27: 90, \x27width\x27: 24, \x27blink_colors\x27: [\x27#EF4444\x27, \x27#FFFFFF\x27], \x27blink_smoothness\x27: 0.6}]\n    def on_menu_action(self, menu_id, slot_item, context=None):\n        return False\n"
}

LiTiO Visual & Hardware Design Principles:
1. Single Bubble-Wide Wheel Mode: The hardware scrollwheel mode (ratchet knob detents, smooth freespin, or threshold detent like >100% Overdrive with optional sparkle tip) is configured once for the entire bubble, while Scrollwheel and Thumbwheel can independently drive different visual entities (Bubble Outline ring/orb vs. Orbit Donut Gauge).
2. Clean State-Driven UI: Tag every state-specific color or setting with "state": "<state_id>" so it only appears below the preview frame when that state tab is active.
3. Explicit Smoothness: Use exponential smoothing or sine interpolation for all animations, gauges, and blink intervals.
4. Click-Through Donut Hole Preservation: get_center_overlay() MUST return None when not hovered or actively scrolled so the transparent desktop hole remains click-through.
5. Tactile & Audio Feedback: Use trigger_mx4_haptic("tick" | "detent" | "countdown_pulse" | "heartbeat" | "alarm_pulse") and play_smooth_chime("soft_bell" | "crystal" | "pulse" | "zen")."""

def open_new_bubble_studio(parent, base_plugin_id, draft_cfg, on_created):
    tr = i18n.tr
    sdlg = QDialog(parent)
    sdlg.setWindowTitle("✨ " + tr("Neue Bubble & KI-Plugin-Studio"))
    sdlg.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint)
    sdlg.resize(780, 620); sdlg.setMinimumSize(680, 520); sdlg.setSizeGripEnabled(True)
    sdlg.setStyleSheet(EDITOR_CSS)
    vl = QVBoxLayout(sdlg); vl.setContentsMargins(20, 16, 20, 16); vl.setSpacing(12)

    hdr = QLabel("✨ " + tr("Neue Bubble anlegen oder per KI-Codeblock integrieren"))
    hdr.setStyleSheet("font-size: 16px; font-weight: 700; color: #C084FC;"); vl.addWidget(hdr)

    # Bereich 1: Schnelles Kompositions-Profil
    box1 = QFrame(); box1.setStyleSheet("background-color: #181424; border: 1px solid #2E293D; border-radius: 10px;")
    b1l = QVBoxLayout(box1); b1l.setContentsMargins(14, 12, 14, 12); b1l.setSpacing(8)
    t1 = QLabel("1️⃣ " + tr("Variante A: Aktuelle Konfiguration als eigenes Bubble-Profil speichern"))
    t1.setStyleSheet("font-weight: 700; color: #EDE8F5;"); b1l.addWidget(t1)
    r1 = QHBoxLayout(); r1.setSpacing(8)
    nm_ed = QLineEdit(str(draft_cfg.get("label") or "Meine Spezial-Bubble"))
    nm_ed.setPlaceholderText(tr("Name des neuen Bubble-Profils..."))
    mk_prof_b = QPushButton("💾 " + tr("Als Bubble-Profil anlegen")); mk_prof_b.setObjectName("AccentBtn")
    def _create_preset():
        nm = nm_ed.text().strip() or "Meine Spezial-Bubble"
        pid = bubble_plugins.save_user_preset(nm, base_plugin_id or "media_seek", dict(draft_cfg))
        sdlg.accept()
        if callable(on_created): on_created(pid)
    mk_prof_b.clicked.connect(_create_preset)
    r1.addWidget(nm_ed, 1); r1.addWidget(mk_prof_b); b1l.addLayout(r1); vl.addWidget(box1)

    # Bereich 2: KI-Funktionsblock-Integration
    box2 = QFrame(); box2.setStyleSheet("background-color: #181424; border: 1px solid #2E293D; border-radius: 10px;")
    b2l = QVBoxLayout(box2); b2l.setContentsMargins(14, 12, 14, 12); b2l.setSpacing(8)
    bh2 = QHBoxLayout()
    t2 = QLabel("2️⃣ " + tr("Variante B: Neues Funktions-Plugin via KI-Codeblock integrieren"))
    t2.setStyleSheet("font-weight: 700; color: #EDE8F5;"); bh2.addWidget(t2, 1)
    cp_b = QPushButton("📋 " + tr("BubbleKit-Idealizer-Prompt kopieren")); cp_b.setObjectName("SecondaryBtn")
    cp_b.clicked.connect(lambda: (QApplication.clipboard().setText(AI_PLUGIN_PROMPT), cp_b.setText("✓ " + tr("Prompt in Zwischenablage!"))))
    bh2.addWidget(cp_b); b2l.addLayout(bh2)

    sub2 = QLabel(tr("Kopiere den Prompt in eine KI, beschreibe deine Wunsch-Bubble (z. B. Countdown-Timer, System-Monitor, Makro-Rad) und füge den generierten JSON-Block unten ein:"))
    sub2.setWordWrap(True); sub2.setStyleSheet("color: #A69EC0; font-size: 11px;"); b2l.addWidget(sub2)

    code_ed = QPlainTextEdit()
    code_ed.setPlaceholderText(tr("Generierten JSON-Funktionsblock (inkl. states, config_schema & python_code) hier einfügen..."))
    code_ed.setStyleSheet("background-color: #110E18; border: 1px solid #352D4A; border-radius: 8px; padding: 8px; color: #E2E8F0; font-family: monospace; font-size: 11px;")
    b2l.addWidget(code_ed, 1)

    err_lbl = QLabel(""); err_lbl.setWordWrap(True); err_lbl.setStyleSheet("color: #F87171; font-size: 11px;"); err_lbl.hide(); b2l.addWidget(err_lbl)

    br2 = QHBoxLayout(); br2.addStretch()
    cn_b = QPushButton(tr("Abbrechen")); cn_b.setObjectName("SecondaryBtn"); cn_b.clicked.connect(sdlg.reject); br2.addWidget(cn_b)
    inst_b = QPushButton("✨ " + tr("Codeblock prüfen, installieren & sofort laden")); inst_b.setObjectName("AccentBtn")
    def _install_block():
        raw = code_ed.toPlainText().strip()
        if not raw:
            err_lbl.setText(tr("Bitte zuerst einen JSON-Funktionsblock einfügen.")); err_lbl.show(); return
        if raw.startswith("```"):
            raw = "\n".join(ln for ln in raw.splitlines() if not ln.strip().startswith("```")).strip()
        try:
            obj = json.loads(raw)
            if not isinstance(obj, dict): raise ValueError("JSON-Wurzel muss ein Objekt {...} sein.")
            pid = str(obj.get("plugin_id") or f"custom_{int(__import__('time').time())}").strip()
            py_c = obj.pop("python_code", None)
            if py_c: compile(py_c, f"{pid}/plugin.py", "exec")
            pdir = os.path.join(bubble_plugins.USER_DIR, pid)
            os.makedirs(pdir, exist_ok=True)
            json.dump(obj, open(os.path.join(pdir, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            if py_c:
                open(os.path.join(pdir, "plugin.py"), "w", encoding="utf-8").write(py_c)
            bubble_plugins.reload_plugins()
            sdlg.accept()
            if callable(on_created): on_created(pid)
        except Exception as ex:
            err_lbl.setText(f"⚠️ {tr('Syntax- / Integrationsfehler')}: {ex}"); err_lbl.show()
    inst_b.clicked.connect(_install_block)
    br2.addWidget(inst_b); b2l.addLayout(br2); vl.addWidget(box2, 1)

    scr_g = (QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()).availableGeometry()
    sdlg.move(scr_g.center().x() - sdlg.width() // 2, scr_g.center().y() - sdlg.height() // 2)
    sdlg.show(); sdlg.raise_(); sdlg.activateWindow(); sdlg.exec()

_ACTIVE_EDITOR_DLG = None

def _notify_orbit_reload(slot_idx=None, slot_obj=None):
    try:
        rdir = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", f"litio-{os.getuid()}")
        os.makedirs(rdir, exist_ok=True)
        if slot_idx is not None and isinstance(slot_obj, dict):
            clean_o = {k: v for k, v in slot_obj.items() if not str(k).startswith("_")}
            open(os.path.join(rdir, "litio_orbit.cmd"), "w", encoding="utf-8").write(f"__SLOT__:{int(slot_idx)}:{json.dumps(clean_o, ensure_ascii=False)}")
        else:
            open(os.path.join(rdir, "litio_orbit.cmd"), "w").write("__RELOAD__")
    except Exception:
        pass

def _add_section_card(parent_vl, title_txt):
    tr = i18n.tr
    card = QFrame(); card.setStyleSheet("background-color: #171322; border: 1px solid #2B243B; border-radius: 10px;")
    cl = QVBoxLayout(card); cl.setContentsMargins(12, 10, 12, 10); cl.setSpacing(7)
    hdr = QLabel(tr(title_txt)); hdr.setStyleSheet("font-size: 12px; font-weight: 700; color: #C084FC; border: none;")
    cl.addWidget(hdr); parent_vl.addWidget(card)
    return cl

def _render_grouped_fields(dlg, cfg_vl, ico_row, pl_now, draft_cfg, on_change):
    c_vis = _add_section_card(cfg_vl, "🖼️ Darstellung & Ausdrucksebenen")
    c_vis.addLayout(ico_row)
    render_schema(dlg, c_vis, composition_schema(draft_cfg), draft_cfg, on_change)
    if pl_now:
        trig_all = pl_now.trigger_schema()
        trig_keys = {"trigger_left", "trigger_double", "trigger_middle", "trigger_thumbwheel", "trigger_right", "trigger_right_fn"}
        t_fields = [f for f in trig_all if f.get("key") in trig_keys]
        hw_fields = [f for f in trig_all if f.get("key") not in trig_keys]
        fn_fields = [f for f in pl_now.config_schema() if not f.get("state")]
        if t_fields:
            c_trg = _add_section_card(cfg_vl, "🖱️ Tasten- & Rad-Steuerung")
            render_schema(dlg, c_trg, t_fields, draft_cfg, on_change)
        if fn_fields or hw_fields:
            c_fn = _add_section_card(cfg_vl, "⚙️ Funktion, Rastung & Haptik")
            render_schema(dlg, c_fn, fn_fields + hw_fields, draft_cfg, on_change)


def open_bubble_dialog(parent, slot_item, on_save, slot_nr=None, all_slots=None):
    import socket, orbit_ring
    tr = i18n.tr
    bubble_plugins.reload_plugins()
    cur_p = [bubble_plugins.get_plugin(slot_item.get("plugin_id", "")) or bubble_plugins.get_plugin_for_action(slot_item.get("action", ""))]
    draft_cfg = dict(cur_p[0].default_config()) if cur_p[0] else {}
    draft_cfg.update(slot_item)
    p = cur_p[0]
    global _ACTIVE_EDITOR_DLG
    _clean_incoming = {k: v for k, v in (slot_item or {}).items() if not str(k).startswith("_")}
    _inc_idx = int(slot_item.get("_slot_idx", (slot_nr - 1) if slot_nr else 0))
    _inc_btn = str(slot_item.get("_btn_slot", "default") or "default")
    _switch_payload = {"cmd": "SWITCH", "slot_idx": _inc_idx, "btn_slot": _inc_btn, "slot_item": _clean_incoming}
    if _ACTIVE_EDITOR_DLG is not None:
        try:
            sw_fn = getattr(_ACTIVE_EDITOR_DLG, "_request_slot_switch", None)
            if callable(sw_fn):
                sw_fn(_switch_payload, on_save_override=on_save)
            else:
                _ACTIVE_EDITOR_DLG.show(); _ACTIVE_EDITOR_DLG.raise_(); _ACTIVE_EDITOR_DLG.activateWindow()
            return
        except Exception:
            _ACTIVE_EDITOR_DLG = None
    _proc_lock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    try:
        _proc_lock.bind("\0litio_bubble_ed_singleton")
    except OSError:
        try:
            _ping = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            _ping.sendto(json.dumps(_switch_payload, ensure_ascii=False).encode("utf-8"), "\0litio_bubble_ed_singleton")
            _ping.close()
        except Exception:
            pass
        return
    dlg = QDialog(None); _ACTIVE_EDITOR_DLG = dlg
    try:
        from PyQt6.QtCore import QSocketNotifier
        _sn = QSocketNotifier(int(_proc_lock.fileno()), QSocketNotifier.Type.Read, dlg)
        def _on_raise(_fd):
            raw_b = b""
            try: raw_b = _proc_lock.recv(65535)
            except Exception: pass
            sw_fn = getattr(dlg, "_request_slot_switch", None)
            if raw_b and callable(sw_fn):
                try:
                    msg = json.loads(raw_b.decode("utf-8"))
                    if isinstance(msg, dict) and msg.get("cmd") == "SWITCH":
                        sw_fn(msg); return
                except Exception:
                    pass
            dlg.show(); dlg.raise_(); dlg.activateWindow()
        _sn.activated.connect(_on_raise)
    except Exception:
        pass
    def _cleanup_dlg(_=None):
        globals().update({"_ACTIVE_EDITOR_DLG": None})
        try: _proc_lock.close()
        except Exception: pass
    dlg.finished.connect(_cleanup_dlg)
    dlg.setWindowTitle(f"⚙️ {tr(p.name if p else slot_item.get('label', 'Bubble'))} – {tr('Bubble-Konfiguration')}")
    dlg.setWindowFlags(Qt.WindowType.Window)
    dlg.resize(980, 790); dlg.setMinimumSize(880, 660); dlg.setSizeGripEnabled(True); dlg.setStyleSheet(EDITOR_CSS)
    vl = QVBoxLayout(dlg); vl.setContentsMargins(18, 14, 18, 14); vl.setSpacing(10)
    det = QFrame(); det.setStyleSheet("background-color: #120F1A; border: 1px solid #2E293D; border-radius: 12px;")
    dl = QVBoxLayout(det); dl.setContentsMargins(16, 14, 16, 14); dl.setSpacing(10)
    split = QHBoxLayout(); split.setSpacing(16); l_col = QVBoxLayout(); l_col.setSpacing(8)
    if slot_nr is None:
        slot_nr = int(sys.argv[sys.argv.index("--slot-idx") + 1]) + 1 if "--slot-idx" in sys.argv else 1
    draft_cfg["_slot_idx"] = slot_nr - 1
    if all_slots is not None:
        draft_cfg["_all_slots"] = all_slots
    fn_top = QHBoxLayout(); fn_top.setSpacing(8)
    d_title = QLabel(f"Slot #{slot_nr}"); d_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #C084FC;"); fn_top.addWidget(d_title)
    fn_cmb = QComboBox(); fn_cmb.setMinimumHeight(34); fn_cmb.setStyleSheet("font-size: 12px; font-weight: 700;")
    for pl_item in bubble_plugins.list_plugins():
        fn_cmb.addItem(f"🎯 {tr(pl_item.name)} ({tr(pl_item.category)})", pl_item.plugin_id)
    if p and fn_cmb.findData(p.plugin_id) >= 0: fn_cmb.setCurrentIndex(fn_cmb.findData(p.plugin_id))
    new_plg_b = QPushButton("➕ " + tr("Neu / KI…")); new_plg_b.setObjectName("SecondaryBtn")
    lbl_ed = QLineEdit(str(draft_cfg.get("label") or (p.default_label if p else ""))); lbl_ed.setPlaceholderText(tr("Bubble-Name...")); lbl_ed.setFixedWidth(160)
    fn_top.addWidget(fn_cmb, 1); fn_top.addWidget(new_plg_b); fn_top.addWidget(lbl_ed); l_col.addLayout(fn_top)
    d_meta = QLabel(f"ID: {p.plugin_id}  ·  v{p.version}  ·  {tr(p.category)}" if p else tr("Basis-Bubble")); d_meta.setStyleSheet("font-size: 11px; color: #9F93B8; font-weight: 600;"); l_col.addWidget(d_meta)
    cfg_scroll = QScrollArea(); cfg_scroll.setWidgetResizable(True); cfg_scroll.setFrameShape(QFrame.Shape.NoFrame); cfg_scroll.setStyleSheet("background: transparent;")
    cfg_host = QWidget(); cfg_vl = QVBoxLayout(cfg_host); cfg_vl.setContentsMargins(2, 2, 6, 2); cfg_vl.setSpacing(8)
    cfg_scroll.setWidget(cfg_host); l_col.addWidget(cfg_scroll, 3)
    code_box = QFrame(); code_box.setStyleSheet("background-color: #161221; border: 1px solid #2E293D; border-radius: 9px;")
    cbl = QVBoxLayout(code_box); cbl.setContentsMargins(10, 8, 10, 8); cbl.setSpacing(6)
    cbh = QHBoxLayout()
    cb_lbl = QLabel("📜 " + tr("Plugin-Code & Manifest (direkt bearbeitbar)")); cb_lbl.setStyleSheet("font-size: 11px; font-weight: 700; color: #C084FC;"); cbh.addWidget(cb_lbl, 1)
    ai_prm_b = QPushButton("🤖 " + tr("Idealizer-Prompt")); ai_prm_b.setObjectName("SecondaryBtn")
    ai_prm_b.clicked.connect(lambda: (QApplication.clipboard().setText(AI_PLUGIN_PROMPT + "\n\nCURRENT BUBBLE MANIFEST:\n" + code_ed.toPlainText().strip()), ai_prm_b.setText("✓ " + tr("Prompt kopiert!"))))
    cp_code_b = QPushButton("📋 " + tr("Code kopieren")); cp_code_b.setObjectName("SecondaryBtn")
    ap_code_b = QPushButton("💾 " + tr("Code übernehmen")); ap_code_b.setObjectName("SecondaryBtn")
    cbh.addWidget(ai_prm_b); cbh.addWidget(cp_code_b); cbh.addWidget(ap_code_b); cbl.addLayout(cbh)
    code_ed = QPlainTextEdit(); code_ed.setMinimumHeight(110)
    code_ed.setStyleSheet("background-color: #0F0C16; border: 1px solid #352D4A; border-radius: 6px; padding: 5px; color: #CBD5E1; font-family: monospace; font-size: 10px;")
    cbl.addWidget(code_ed); l_col.addWidget(code_box, 1); split.addLayout(l_col, 1)

    r_col_w = QWidget(); r_col_w.setFixedWidth(340); r_col = QVBoxLayout(r_col_w); r_col.setContentsMargins(0, 0, 0, 0); r_col.setSpacing(8); prev = orbit_ring.BubbleSandboxPreview(); r_col.addWidget(prev)
    from PyQt6.QtWidgets import QGridLayout
    st_bar = QGridLayout(); st_bar.setSpacing(5); r_col.addLayout(st_bar)
    sys_th_cb = QCheckBox(tr("🎨 Systemfarbschema / Linux-Theme nutzen"))
    sys_th_cb.setChecked(bool(draft_cfg.get("use_sys_color", False))); r_col.addWidget(sys_th_cb)
    st_cfg_w = QWidget(); st_cfg_w.setFixedWidth(340)
    st_cfg_vl = QVBoxLayout(st_cfg_w); st_cfg_vl.setContentsMargins(0, 2, 0, 0); st_cfg_vl.setSpacing(6); r_col.addWidget(st_cfg_w); r_col.addStretch()

    fb_box = QWidget(); fb_row = QHBoxLayout(fb_box); fb_row.setContentsMargins(0, 0, 0, 0); fb_row.setSpacing(6)
    snd_cmb = QComboBox(); [snd_cmb.addItem(l, v) for l, v in [("🔔 Soft Bell", "soft_bell"), ("💎 Crystal", "crystal"), ("⚡ Pulse", "pulse"), ("🧘 Zen", "zen")]]
    if snd_cmb.findData(draft_cfg.get("chime_preset", "soft_bell")) >= 0: snd_cmb.setCurrentIndex(snd_cmb.findData(draft_cfg.get("chime_preset", "soft_bell")))
    snd_cmb.currentIndexChanged.connect(lambda i: draft_cfg.update({"chime_preset": snd_cmb.itemData(i)}))
    tst_b = QPushButton("▶ " + tr("Test")); tst_b.setObjectName("SecondaryBtn"); tst_b.setToolTip(tr("Alarm-Klang & Haptik testen"))
    tst_b.clicked.connect(lambda: (bubble_plugins.trigger_mx4_haptic(draft_cfg.get("haptic_pattern", "tick")), bubble_plugins.play_smooth_chime(snd_cmb.currentData())))
    fb_row.addWidget(QLabel("🔊")); fb_row.addWidget(snd_cmb, 1); fb_row.addWidget(tst_b); r_col.addWidget(fb_box)
    live_cb = QCheckBox(tr("⚡ Echte Befehle live ausführen")); live_cb.toggled.connect(lambda v: setattr(prev, "live_exec", bool(v))); r_col.addWidget(live_cb)
    split.addWidget(r_col_w); dl.addLayout(split, 1); vl.addWidget(det, 1)

    reset_tmr = QTimer(dlg); reset_tmr.setSingleShot(True)
    def _sync_prev():
        pl_a = cur_p[0]
        sl = (bubble_plugins.to_orbit_slot(pl_a.plugin_id, draft_cfg) if pl_a else dict(draft_cfg)) or dict(draft_cfg)
        for k_p in ("_preview_state", "custom_icon", "_slot_idx", "_all_slots"):
            if k_p in draft_cfg: sl[k_p] = draft_cfg[k_p]
        if draft_cfg.get("use_sys_color"):
            sa = orbit_ring._get_system_accent()
            if sa: sl["glow_color"] = sa.name()
        prev.set_slot(sl)
    def _pulse_preview(temp_state=None):
        pl_a = cur_p[0]; ust = bubble_plugins.unified_states_for(pl_a); first_st = next(iter(ust), "normal")
        if temp_state and temp_state in ust: draft_cfg["_preview_state"] = temp_state
        elif "hover" in ust: draft_cfg["_preview_state"] = "hover"
        _sync_prev()
        def _back_norm():
            draft_cfg["_preview_state"] = first_st; _render_state_box(); _sync_prev()
        if reset_tmr.receivers(reset_tmr.timeout): reset_tmr.timeout.disconnect()
        reset_tmr.timeout.connect(_back_norm); reset_tmr.start(2200)

    sys_th_cb.toggled.connect(lambda v: (draft_cfg.update({"use_sys_color": bool(v)}), _sync_prev()))
    lbl_ed.textChanged.connect(lambda v: (draft_cfg.update({"label": v}), _pulse_preview()))
    ico_row = QHBoxLayout(); ico_row.setSpacing(8)
    ico_cmb = QComboBox(); ico_cmb.setIconSize(QSize(30, 30)); ico_cmb.setMinimumHeight(38)
    ico_cmb.addItem(tr("🚫 Kein Icon (nur Waveform / Ziffer)"), "none")
    for code, lbl in orbit_ring.list_all_icons():
        pm = QPixmap(30, 30); pm.fill(Qt.GlobalColor.transparent); qp = QPainter(pm); qp.setRenderHint(QPainter.RenderHint.Antialiasing)
        orbit_ring.draw_orbit_icon(qp, QRectF(0, 0, 30, 30), code, QColor("#E9D5FF"), 22); qp.end()
        ico_cmb.addItem(QIcon(pm), f"  {tr(lbl)}", code)
    cur_ico = draft_cfg.get("icon", p.default_icon if p else "vec:star")
    if ico_cmb.findData(cur_ico) >= 0: ico_cmb.setCurrentIndex(ico_cmb.findData(cur_ico))
    ico_cmb.currentIndexChanged.connect(lambda ix: (draft_cfg.update({"icon": ico_cmb.itemData(ix), "custom_icon": ico_cmb.itemData(ix)}), _pulse_preview()))
    ico_row.addWidget(QLabel(tr("🖼️ Icon:"))); ico_row.addWidget(ico_cmb, 1)

    st_btns_map = {}
    def _render_state_box():
        _clear_lay(st_cfg_vl); pl_a = cur_p[0]; ust = bubble_plugins.unified_states_for(pl_a)
        cur_s = draft_cfg.get("_preview_state") if draft_cfg.get("_preview_state") in ust else next(iter(ust), "normal")
        if "overdrive" in st_btns_map:
            od_on = bool(draft_cfg.get("allow_overdrive", True)); st_btns_map["overdrive"].setVisible(od_on)
            if not od_on and cur_s == "overdrive": cur_s = next(iter(ust), "normal"); draft_cfg["_preview_state"] = cur_s
        for k_b, btn_b in st_btns_map.items():
            btn_b.setStyleSheet("border: 1px solid #A855F7; background: #2A1F42; font-weight: 700;" if k_b == cur_s else "")
        if pl_a and pl_a.plugin_id == "power_profile":
            st_hdr = QLabel(tr("⚡ Alle 3 Energie-Stufen (Klick = Vorschau • Farben direkt anpassbar):"))
            st_hdr.setStyleSheet("font-size: 11px; font-weight: 700; color: #C084FC;")
            st_cfg_vl.addWidget(st_hdr)
            render_schema(dlg, st_cfg_vl, [
                {"key": "pwr_low_color", "type": "color", "label": "🟢 Energiesparen (120°)", "default": "#22C55E"},
                {"key": "pwr_mid_color", "type": "color", "label": "🟡 Ausgewogen (240°)", "default": "#EAB308"},
                {"key": "pwr_high_color", "type": "color", "label": "🔴 Leistung (360°)", "default": "#EF4444"},
            ], draft_cfg, lambda: _sync_prev())
            sub_f = [f for f in bubble_plugins.state_fields_for(pl_a, cur_s) if f.get("key") not in ("pwr_low_color", "pwr_mid_color", "pwr_high_color")]
            if sub_f:
                sub_l = QLabel(tr("🎨 Details für gewählte Stufe:"))
                sub_l.setStyleSheet("font-size: 11px; font-weight: 700; color: #9F93B8; margin-top: 4px;")
                st_cfg_vl.addWidget(sub_l)
                render_schema(dlg, st_cfg_vl, sub_f, draft_cfg, lambda: _sync_prev())
        else:
            st_fields = bubble_plugins.state_fields_for(pl_a, cur_s)
            extra_cols = []
            if cur_s == "hover":
                tw_m = draft_cfg.get("trigger_thumbwheel") if draft_cfg.get("trigger_thumbwheel") not in (None, "", "default", "none") else draft_cfg.get("thumbwheel_mode", "none")
                for f in (pl_a.config_schema() if pl_a else []):
                    if f.get("state") or f.get("type") != "color": continue
                    if f.get("key") == "balance_color" and tw_m not in ("balance", "balance_lr", "seek"): continue
                    extra_cols.append(f)
            seen_k = {f.get("key") for f in st_fields}
            merged_cols = st_fields + [f for f in extra_cols if f.get("key") not in seen_k]
            render_schema(dlg, st_cfg_vl, merged_cols, draft_cfg, lambda: (_render_state_box(), _sync_prev()))

    def _rebuild_all():
        pl_now = cur_p[0]; _clear_lay(cfg_vl); _clear_lay(st_bar); st_btns_map.clear()
        has_alarm_snd = bool(pl_now and (pl_now.plugin_id == "timer_alarm" or pl_now.manifest.get("supports_alarm_sound") or any(f.get("key") == "alarm_sound" for f in pl_now.config_schema())))
        fb_box.setVisible(has_alarm_snd)
        d_meta.setText(f"Slot #{slot_nr}  ·  ID: {pl_now.plugin_id}  ·  {tr(pl_now.category)}" if pl_now else f"Slot #{slot_nr}")
        code_ed.setPlainText(bubble_plugins.export_plugin_bundle(pl_now.plugin_id) if pl_now else "{}")
        ust = bubble_plugins.unified_states_for(pl_now)
        for sid, sdef in ust.items():
            b = QPushButton(tr(sdef.get("label", sid))); b.setObjectName("SecondaryBtn")
            b.clicked.connect(lambda _, s=sid: (reset_tmr.stop(), draft_cfg.update({"_preview_state": s}), _render_state_box(), _sync_prev()))
            idx_st = len(st_btns_map); st_bar.addWidget(b, idx_st // 3, idx_st % 3); st_btns_map[sid] = b
        
        c_base = _add_section_card(cfg_vl, "🎛️ Basis-Darstellung & Funktion"); c_base.addLayout(ico_row)
        base_sch = [
            {"key": "base_action", "type": "select", "label": "⚡ Basis-Funktion / Status-Icon", "options": bubble_plugins.BASE_ACTIONS, "default": draft_cfg.get("base_action", "default")},
            {"key": "center_display", "type": "select", "label": "🌊 Bubble-Fläche Visualisierung", "options": [{"value": "icon", "label": "Nur Icon / Ziffer"}, {"value": "waveform", "label": "Audio-Waveform (Live-Kanal)"}, {"value": "both", "label": "Icon + Audio-Waveform"}], "default": draft_cfg.get("center_display", "icon")},
            {"key": "comp_donut_hole", "type": "select", "label": "🕳️ Donut-Zentrum (Loch-Schutz)", "options": [{"value": "hole_passthrough", "label": "Echtes durchklickbares Loch (Standard)"}, {"value": "hole_waveform", "label": "Spezialebene: Audio-Waveform im Zentrum"}], "default": draft_cfg.get("comp_donut_hole", "hole_passthrough")},
        ]
        render_schema(dlg, c_base, base_sch, draft_cfg, lambda: _pulse_preview())
        if pl_now:
            fn_fields = [f for f in pl_now.config_schema() if not f.get("state") and f.get("type") != "color"]
            if fn_fields:
                c_fn = _add_section_card(cfg_vl, f"✨ {tr(pl_now.name)} – Spezialoptionen"); render_schema(dlg, c_fn, fn_fields, draft_cfg, lambda: _pulse_preview())
            c_trg = _add_section_card(cfg_vl, "🖱️ Tasten-, Rad- & Haptik-Steuerung"); render_schema(dlg, c_trg, pl_now.trigger_schema(), draft_cfg, lambda: _pulse_preview())
        cfg_vl.addStretch(); _render_state_box(); _sync_prev()

    def _on_fn_switch(ix):
        new_pl = bubble_plugins.get_plugin(fn_cmb.itemData(ix))
        if not new_pl: return
        cur_p[0] = new_pl; draft_cfg.clear(); draft_cfg.update(new_pl.default_config())
        draft_cfg["plugin_id"] = new_pl.plugin_id; draft_cfg["action"] = new_pl.primary_action; draft_cfg["icon"] = new_pl.default_icon; draft_cfg["label"] = new_pl.default_label
        lbl_ed.setText(new_pl.default_label)
        if ico_cmb.findData(new_pl.default_icon) >= 0: ico_cmb.setCurrentIndex(ico_cmb.findData(new_pl.default_icon))
        _rebuild_all()

    fn_cmb.currentIndexChanged.connect(_on_fn_switch)
    cp_code_b.clicked.connect(lambda: (QApplication.clipboard().setText(code_ed.toPlainText()), cp_code_b.setText("✓ " + tr("Kopiert!"))))
    def _apply_code_edit():
        try:
            pid_new = bubble_plugins.save_plugin_bundle(code_ed.toPlainText(), fallback_id=cur_p[0].plugin_id if cur_p[0] else None)
            fn_cmb.blockSignals(True); fn_cmb.clear()
            for pl_it in bubble_plugins.list_plugins(): fn_cmb.addItem(f"🎯 {tr(pl_it.name)} ({tr(pl_it.category)})", pl_it.plugin_id)
            ix_n = fn_cmb.findData(pid_new); fn_cmb.blockSignals(False)
            if ix_n >= 0: fn_cmb.setCurrentIndex(ix_n)
            ap_code_b.setText("✓ " + tr("Aktiv!"))
        except Exception as ex: ap_code_b.setText(f"⚠️ {ex}")
    ap_code_b.clicked.connect(_apply_code_edit)
    def _on_slot_new_plg():
        b_id = (cur_p[0].manifest.get("_base_plugin_id") or cur_p[0].plugin_id) if cur_p[0] else "media_seek"
        def _after_new(new_pid):
            fn_cmb.blockSignals(True); fn_cmb.clear()
            for pl_it in bubble_plugins.list_plugins(): fn_cmb.addItem(f"🎯 {tr(pl_it.name)} ({tr(pl_it.category)})", pl_it.plugin_id)
            ix_n = fn_cmb.findData(new_pid); fn_cmb.blockSignals(False)
            if ix_n >= 0: fn_cmb.setCurrentIndex(ix_n)
        open_new_bubble_studio(dlg, b_id, draft_cfg, _after_new)
    new_plg_b.clicked.connect(_on_slot_new_plg)
    _rebuild_all()
    br = QHBoxLayout(); br.addStretch()
    cn_b = QPushButton(tr("Abbrechen")); cn_b.setObjectName("SecondaryBtn"); cn_b.clicked.connect(dlg.reject); br.addWidget(cn_b)
    def _snap_cfg():
        return {k: copy.deepcopy(v) for k, v in draft_cfg.items() if not str(k).startswith("_")}
    _active_ctx = {"idx": int(slot_item.get("_slot_idx", slot_nr - 1)), "btn": str(slot_item.get("_btn_slot", "default") or "default"), "on_save": on_save}
    _saved_snap = [_snap_cfg()]

    def _commit_current(close_after=True):
        clean = {k: v for k, v in draft_cfg.items() if not str(k).startswith("_")}
        if clean.get("base_action") and clean["base_action"] != "default": clean["action"] = clean["base_action"]
        pl_a = cur_p[0]; new_sl = (bubble_plugins.to_orbit_slot(pl_a.plugin_id, clean) if pl_a else clean) or clean
        if clean.get("icon"):
            new_sl["icon"] = clean["icon"]; new_sl["custom_icon"] = clean["icon"]
        new_sl["_slot_idx"] = _active_ctx["idx"]
        new_sl["_btn_slot"] = _active_ctx["btn"]
        _active_ctx["on_save"](new_sl)
        _notify_orbit_reload(_active_ctx["idx"], new_sl)
        _saved_snap[0] = _snap_cfg()
        if close_after:
            dlg.accept()

    def _apply_switch(payload, on_save_override=None):
        new_it = dict(payload.get("slot_item") or {})
        new_idx = int(payload.get("slot_idx", 0))
        new_btn = str(payload.get("btn_slot", "default") or "default")
        if callable(on_save_override):
            _active_ctx["on_save"] = on_save_override
        _active_ctx["idx"] = new_idx
        _active_ctx["btn"] = new_btn
        bubble_plugins.reload_plugins()
        pl_n = bubble_plugins.get_plugin(new_it.get("plugin_id", "")) or bubble_plugins.get_plugin_for_action(new_it.get("action", ""))
        cur_p[0] = pl_n
        draft_cfg.clear()
        if pl_n: draft_cfg.update(pl_n.default_config())
        draft_cfg.update(new_it)
        draft_cfg["_slot_idx"] = new_idx
        draft_cfg["_btn_slot"] = new_btn
        d_title.setText(f"Slot #{new_idx + 1}")
        dlg.setWindowTitle(f"⚙️ {tr(pl_n.name if pl_n else new_it.get('label', 'Bubble'))} – {tr('Bubble-Konfiguration')}")
        fn_cmb.blockSignals(True)
        if pl_n and fn_cmb.findData(pl_n.plugin_id) >= 0:
            fn_cmb.setCurrentIndex(fn_cmb.findData(pl_n.plugin_id))
        fn_cmb.blockSignals(False)
        lbl_ed.blockSignals(True)
        lbl_ed.setText(str(draft_cfg.get("label") or (pl_n.default_label if pl_n else "")))
        lbl_ed.blockSignals(False)
        ico_v = draft_cfg.get("icon") or (pl_n.default_icon if pl_n else "")
        ico_cmb.blockSignals(True)
        if ico_v and ico_cmb.findData(ico_v) >= 0:
            ico_cmb.setCurrentIndex(ico_cmb.findData(ico_v))
        ico_cmb.blockSignals(False)
        _rebuild_all()
        _saved_snap[0] = _snap_cfg()
        dlg.show(); dlg.raise_(); dlg.activateWindow()

    def _request_slot_switch(payload, on_save_override=None):
        dlg.show(); dlg.raise_(); dlg.activateWindow()
        new_idx = int(payload.get("slot_idx", 0))
        new_btn = str(payload.get("btn_slot", "default") or "default")
        if new_idx == _active_ctx["idx"] and new_btn == _active_ctx["btn"] and _snap_cfg() == _saved_snap[0]:
            if callable(on_save_override): _active_ctx["on_save"] = on_save_override
            return
        if _snap_cfg() != _saved_snap[0]:
            mb = QMessageBox(dlg)
            mb.setWindowTitle(tr("Ungespeicherte Bubble-Änderungen"))
            mb.setText(tr("Du hast Änderungen an dieser Bubble vorgenommen.\nSollen diese übernommen oder verworfen werden, bevor zur nächsten Bubble gewechselt wird?"))
            mb.setIcon(QMessageBox.Icon.Question)
            b_save = mb.addButton("✓ " + tr("Übernehmen & Wechseln"), QMessageBox.ButtonRole.AcceptRole)
            b_disc = mb.addButton(tr("Verwerfen & Wechseln"), QMessageBox.ButtonRole.DestructiveRole)
            b_canc = mb.addButton(tr("Abbrechen"), QMessageBox.ButtonRole.RejectRole)
            mb.setStyleSheet(EDITOR_CSS)
            mb.exec()
            clicked = mb.clickedButton()
            if clicked == b_canc or clicked is None:
                return
            if clicked == b_save:
                _commit_current(close_after=False)
        _apply_switch(payload, on_save_override=on_save_override)

    dlg._request_slot_switch = _request_slot_switch

    def _save_it():
        _commit_current(close_after=True)
    ok_b = QPushButton(tr("✓ Einstellungen übernehmen")); ok_b.setObjectName("AccentBtn"); ok_b.clicked.connect(_save_it); br.addWidget(ok_b)
    vl.addLayout(br)
    scr_g = (QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()).availableGeometry()
    dlg.move(scr_g.center().x() - dlg.width() // 2, scr_g.center().y() - dlg.height() // 2)
    dlg.show(); dlg.raise_(); dlg.activateWindow(); dlg.exec()


if __name__ == "__main__":
    import socket

    app = QApplication(sys.argv); app.setApplicationName("LiTiO Bubble-Konfigurator")
    pf = os.path.expanduser("~/.config/litio-optionless/profiles.json")
    idx = int(sys.argv[sys.argv.index("--slot-idx") + 1]) if "--slot-idx" in sys.argv else 0
    bslot_cli = sys.argv[sys.argv.index("--btn") + 1] if "--btn" in sys.argv else "default"
    slot_data = json.loads(sys.argv[sys.argv.index("--slot-json") + 1]) if "--slot-json" in sys.argv else {}
    slot_data["_slot_idx"] = idx; slot_data["_btn_slot"] = bslot_cli
    def _save_slot(new_sl):
        if not os.path.exists(pf): return
        cfg = json.load(open(pf, encoding="utf-8"))
        cur_idx = int(new_sl.get("_slot_idx", idx))
        cur_btn = str(new_sl.get("_btn_slot") or bslot_cli or "default")
        clean_sl = {k: v for k, v in new_sl.items() if not str(k).startswith("_")}
        btn_k = cur_btn if cur_btn and cur_btn != "default" else ""
        def _patch_profs(pmap):
            for pdata in (pmap or {}).values():
                if not isinstance(pdata, dict): continue
                orings = pdata.get("orbit_rings")
                if isinstance(orings, dict):
                    if btn_k and isinstance(orings.get(btn_k), list) and cur_idx < len(orings[btn_k]):
                        orings[btn_k][cur_idx] = dict(clean_sl)
                    elif not btn_k:
                        for rlist in orings.values():
                            if isinstance(rlist, list) and cur_idx < len(rlist):
                                rlist[cur_idx] = dict(clean_sl)
                oring = pdata.get("orbit_ring")
                if isinstance(oring, list) and cur_idx < len(oring):
                    oring[cur_idx] = dict(clean_sl)
        _patch_profs(cfg.get("profiles"))
        for dprofs in (cfg.get("device_profiles") or {}).values():
            _patch_profs(dprofs)
        if isinstance(cfg.get("orbit_rings"), dict):
            if btn_k and isinstance(cfg["orbit_rings"].get(btn_k), list) and idx < len(cfg["orbit_rings"][btn_k]):
                cfg["orbit_rings"][btn_k][idx] = dict(clean_sl)
        if isinstance(cfg.get("orbit_ring"), list) and idx < len(cfg["orbit_ring"]):
            cfg["orbit_ring"][idx] = dict(clean_sl)
        json.dump(cfg, open(pf, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open_bubble_dialog(None, slot_data, _save_slot)
    sys.exit(0)
