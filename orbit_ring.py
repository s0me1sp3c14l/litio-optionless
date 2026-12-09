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
from PyQt6.QtWidgets import QApplication, QWidget, QLabel, QMenu
from PyQt6.QtCore import Qt, QPointF, QRectF, QTimer
from PyQt6.QtGui import QPixmap, QPainter, QRegion, QIcon, QColor, QPen, QBrush, QFont, QCursor, QPainterPath, QRadialGradient

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import haptic_mx4, litio_daemon, i18n, bubble_plugins

PROFILES_FILE = os.path.expanduser("~/.config/litio-optionless/profiles.json")
PID_FILE = os.path.join(_RT, "litio_orbit.pid")
import time
VEC_ICONS = [
    ("vec:volume","Audio / Lautstärke"),("vec:mute","Stumm / Mute"),("vec:mic","Mikrofon"),("vec:headphones","Kopfhörer"),
    ("vec:play","Play"),("vec:pause","Pause"),("vec:play_pause","Play / Pause"),("vec:next","Weiter"),("vec:prev","Zurück"),("vec:track_skip","Track Vor/Zurück"),("vec:waveform","Audio-Waveform"),("vec:equalizer","Equalizer"),
    ("vec:display","Bildschirm"),("vec:brightness","Helligkeit"),("vec:sun","Tag / Hell"),("vec:moon","Nacht / Dunkel"),
    ("vec:network","Netzwerk"),("vec:wifi","WLAN"),("vec:bluetooth","Bluetooth"),("vec:power","Energie"),("vec:battery","Akku"),("vec:cpu","CPU / Leistung"),
    ("vec:updates","Updates"),("vec:refresh","Neu laden"),("vec:settings","System / Zahnrad"),("vec:sliders","Regler / Optionen"),("vec:laptop","Laptop / System"),
    ("vec:copy","Kopieren"),("vec:paste","Einfügen"),("vec:cut","Ausschneiden"),("vec:undo","Rückgängig"),("vec:save","Speichern"),("vec:trash","Löschen"),
    ("vec:terminal","Terminal"),("vec:code","Code / Editor"),("vec:globe","Browser / Web"),("vec:folder","Ordner"),("vec:file","Datei"),("vec:camera","Screenshot / Kamera"),
    ("vec:window","Fenster"),("vec:layers","Ebenen / Workspaces"),("vec:grid","Übersicht / Grid"),("vec:lock","Sperren"),("vec:eye","Anzeigen / Fokus"),("vec:bell","Mitteilungen"),
    ("vec:search","Suche"),("vec:bolt","Schnellaktion"),("vec:rocket","Start / Boost"),("vec:star","Favorit"),("vec:pin","Anheften / Pin")
]

_LIVE_PLAY_CACHE = [False, 0.0]
def _is_media_playing_live():
    now_t = time.monotonic()
    if now_t - _LIVE_PLAY_CACHE[1] > 0.65:
        _LIVE_PLAY_CACHE[1] = now_t
        def _poll_play():
            try:
                env = _audio_env()
                pref = ""
                try: pref = str(json.load(open(PROFILES_FILE, encoding="utf-8")).get("media_player", "")).strip()
                except Exception: pass
                cmd = ["playerctl", "-p", pref, "status"] if pref else ["playerctl", "status"]
                st = litio_daemon.subprocess.check_output(cmd, env=env, stderr=litio_daemon.subprocess.DEVNULL, text=True).strip()
                _LIVE_PLAY_CACHE[0] = (st == "Playing")
            except Exception:
                _LIVE_PLAY_CACHE[0] = False
        threading.Thread(target=_poll_play, daemon=True).start()
    return _LIVE_PLAY_CACHE[0]

_LIVE_STREAM_CACHE = [0.0, "", False]
def _get_target_player():
    try:
        cfg = litio_daemon.load_cfg()
        return (cfg.get("media_target_player") or "").strip()
    except Exception:
        return ""

def _is_live_stream(player=None):
    target = (player or _get_target_player() or "").strip()
    now = time.monotonic()
    if now - _LIVE_STREAM_CACHE[0] < 1.5 and _LIVE_STREAM_CACHE[1] == target:
        return _LIVE_STREAM_CACHE[2]
    is_live = False
    try:
        env = _audio_env() if "_audio_env" in globals() else os.environ.copy()
        cmd = ["playerctl"] + (["-p", target] if target else ["-a"]) + ["metadata", "--format", "{{status}}|{{mpris:length}}|{{xesam:url}}"]
        lines = litio_daemon.subprocess.check_output(cmd, env=env, stderr=litio_daemon.subprocess.DEVNULL, text=True, timeout=0.25).splitlines()
        cand = next((ln for ln in lines if ln.lower().startswith("playing|")), lines[0] if lines else "")
        parts = cand.split("|", 2)
        raw_len = parts[1].strip() if len(parts) > 1 else ""
        url = (parts[2].strip().lower() if len(parts) > 2 else "")
        if not raw_len:
            is_live = True
        else:
            val_len = int(float(raw_len))
            if val_len <= 0 or val_len >= 8000000000000000:
                is_live = True
        if any(k in url for k in ("twitch.tv/", "/live", ".m3u8", "https://youtube.com", "https://kick.com")):
            is_live = True
    except Exception:
        pass
        parts = out.split("|", 1)
        raw_len = parts[0].strip() if parts else ""
        url = (parts[1].strip().lower() if len(parts) > 1 else "")
        if not raw_len:
            is_live = True
        else:
            val_len = int(float(raw_len))
            if val_len <= 0 or val_len >= 8000000000000000:
                is_live = True
        if any(k in url for k in ("twitch.tv/", "/live", ".m3u8", "https://youtube.com", "https://kick.com")):
            is_live = True
    except Exception:
        pass
    _LIVE_STREAM_CACHE[:] = [now, target, is_live]
    return is_live

_MT_PLAYERS_CACHE = [0.0, []]
_APP_BRAND_COLORS = {"": "#06B6D4", "spotify": "#1DB954", "firefox": "#FF7139", "chromium": "#4285F4", "chrome": "#4285F4", "brave": "#FB542B", "vivaldi": "#EF3939", "opera": "#FF1B2D", "edge": "#0078D7", "rhythmbox": "#3584E4", "vlc": "#FF8800", "mpv": "#8B5CF6", "strawberry": "#EC4899", "clementine": "#F97316", "audacious": "#38BDF8", "elisa": "#14B8A6", "amberol": "#22C55E"}

def _player_brand_info(inst):
    low = (inst or "").lower().split(".")[0]
    if not low: return ("Auto", "audio-speakers-symbolic", QColor("#06B6D4"))
    col_hex = next((v for k, v in _APP_BRAND_COLORS.items() if k and k in low), "#A855F7")
    return (low.capitalize(), low, QColor(col_hex))

def _get_media_target_choices():
    now = time.monotonic()
    if now - _MT_PLAYERS_CACHE[0] > 1.2:
        insts = []
        try:
            env = _audio_env() if "_audio_env" in globals() else os.environ.copy()
            raw = litio_daemon.subprocess.check_output(["playerctl", "-l"], env=env, stderr=litio_daemon.subprocess.DEVNULL, text=True, timeout=0.25).splitlines()
            insts = [x.strip() for x in raw if x.strip()]
        except Exception: pass
        _MT_PLAYERS_CACHE[:] = [now, [""] + insts]
    return _MT_PLAYERS_CACHE[1] or [""]

def _step_media_target(step=1):
    choices = _get_media_target_choices()
    cur = _get_target_player()
    cur_i = next((i for i, c in enumerate(choices) if c == cur or (cur and c and cur.lower() in c.lower())), 0)
    nxt = choices[(cur_i + step) % len(choices)]
    try:
        cfg = {}
        try: cfg = json.load(open(PROFILES_FILE, encoding="utf-8"))
        except Exception: pass
        cfg["media_target_player"] = nxt
        tmp_f = PROFILES_FILE + ".tmp"
        with open(tmp_f, "w", encoding="utf-8") as f: json.dump(cfg, f, indent=2, ensure_ascii=False)
        os.replace(tmp_f, PROFILES_FILE)
        _LIVE_STREAM_CACHE[0] = 0.0
    except Exception: pass
    return nxt

def _draw_media_target_ring(p, bx, by, rb, item):
    choices = _get_media_target_choices()
    cur = _get_target_player()
    cur_i = next((i for i, c in enumerate(choices) if c == cur or (cur and c and cur.lower() in c.lower())), 0)
    n = max(1, len(choices))
    p.save()
    r_seg = rb + 5.5
    rect = QRectF(bx - r_seg, by - r_seg, r_seg * 2.0, r_seg * 2.0)
    step_deg = 360.0 / n
    gap_deg = min(14.0, step_deg * 0.22) if n > 1 else 0.0
    span_each = max(8.0, step_deg - gap_deg)
    for idx, ch in enumerate(choices):
        _, _, col = _player_brand_info(ch)
        is_sel = (idx == cur_i)
        start_deg = 90.0 - (idx * step_deg) - (gap_deg * 0.5)
        p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 250 if is_sel else 95), 5.0 if is_sel else 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(rect, int(start_deg * 16), -int(span_each * 16))
        if n > 1:
            notch_rad = math.radians(idx * step_deg - 90.0)
            p.setPen(QPen(QColor(255, 255, 255, 130), 1.4))
            p.drawLine(QPointF(bx + math.cos(notch_rad) * (rb + 1.5), by + math.sin(notch_rad) * (rb + 1.5)),
                       QPointF(bx + math.cos(notch_rad) * (rb + 9.0), by + math.sin(notch_rad) * (rb + 9.0)))
    # Drehbarer 3D-Knob auf der Bubble, der exakt auf das gewählte Ziel-Segment zeigt
    ptr_rad = math.radians((cur_i + 0.5) * step_deg - 90.0)
    nice, icon_name, active_col = _player_brand_info(choices[cur_i])
    r_knob = rb * 0.64
    kg = QRadialGradient(bx - r_knob * 0.25, by - r_knob * 0.25, r_knob * 1.4)
    kg.setColorAt(0.0, QColor(58, 64, 82, 245))
    kg.setColorAt(1.0, QColor(18, 21, 30, 250))
    p.setPen(QPen(QColor(active_col.red(), active_col.green(), active_col.blue(), 220), 2.0))
    p.setBrush(kg)
    p.drawEllipse(QPointF(bx, by), r_knob, r_knob)
    # Knob-Zeigerlinie + Leuchtpunkt zum aktiven Segment
    p.setPen(QPen(QColor(255, 255, 255, 245), 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(bx + math.cos(ptr_rad) * (r_knob * 0.28), by + math.sin(ptr_rad) * (r_knob * 0.28)),
               QPointF(bx + math.cos(ptr_rad) * (r_knob * 0.92), by + math.sin(ptr_rad) * (r_knob * 0.92)))
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(active_col)
    p.drawEllipse(QPointF(bx + math.cos(ptr_rad) * r_seg, by + math.sin(ptr_rad) * r_seg), 3.6, 3.6)
    ico = _find_icon_file([icon_name, f"{icon_name}-browser", f"org.mozilla.{icon_name}"]) if "_find_icon_file" in globals() else QIcon.fromTheme(icon_name)
    if not ico.isNull() and choices[cur_i]:
        sz = int(r_knob * 0.72)
        p.drawPixmap(int(bx - sz * 0.5), int(by - sz * 0.5), ico.pixmap(sz, sz))
    p.setFont(QFont("Sans Serif", 7, QFont.Weight.Bold)); p.setPen(QColor(255, 255, 255, 235))
    p.drawText(QRectF(bx - rb, by + r_knob + 2.0, rb * 2.0, 15), Qt.AlignmentFlag.AlignCenter, f"{nice.upper()[:8]} ({cur_i+1}/{n})")
    p.restore()

def _resolve_bubble_state(item):
    if not isinstance(item, dict): return ("", None, "")
    if item.get("base_action") == "status_play":
        p_st = item.get("_preview_state", "")
        is_pl = (p_st == "playing") if p_st in ("playing", "paused", "stopped") else _is_media_playing_live()
        ico_p = "vec:pause" if is_pl else "vec:play"
        scol = _parse_hex_rgba(item.get("icon_color", "")) or QColor("#06B6D4" if is_pl else "#A855F7")
        return (ico_p, scol, "PLAY" if is_pl else "PAUSE")
    plg = bubble_plugins.get_plugin(item.get("plugin_id", "")) or bubble_plugins.get_plugin_for_action(item.get("action", ""))
    if not plg:
        ico0 = item.get("custom_icon") if item.get("custom_icon") not in (None, "", "none") else item.get("icon", "vec:star")
        return (ico0, _parse_hex_rgba(item.get("icon_color", "")), "")
    st = plg.get_state(item) or {}
    c_ico = item.get("custom_icon")
    ico = c_ico if c_ico not in (None, "", "none") else (st.get("icon") or item.get("icon") or plg.default_icon or "vec:star")
    scol = _parse_hex_rgba(item.get("icon_color", "")) or (_parse_hex_rgba(st.get("color", "")) if st.get("color") else None)
    return (ico, scol, str(st.get("badge", "") or ""))

def _draw_bubble_badge(p, bx, by, rb, badge):
    if not badge: return
    p.save(); p.setFont(QFont("Sans", 7, QFont.Weight.Bold))
    bw = max(22.0, len(badge) * 5.8 + 8.0); bh = 14.0
    rx, ry = bx + rb * 0.35 - bw * 0.5, by - rb * 0.82
    p.setPen(QPen(QColor("#A855F7"), 1.1)); p.setBrush(QColor(18, 13, 28, 235))
    p.drawRoundedRect(QRectF(rx, ry, bw, bh), 6.0, 6.0)
    p.setPen(QColor("#F3E8FF")); p.drawText(QRectF(rx, ry, bw, bh), Qt.AlignmentFlag.AlignCenter, badge)
    p.restore()

def _draw_outline_wheel_rings(p, bx, by, rb, item):
    p.save(); p.setBrush(Qt.BrushStyle.NoBrush)
    if item.get("outline_scale_ticks"):
        tc = _parse_hex_rgba(item.get("glow_color", "")) or QColor("#E9D5FF")
        for deg in range(-135, 136, 15):
            ar = math.radians(deg - 90.0)
            r1, r2 = rb + 2.0, rb + (7.5 if deg % 45 == 0 else 4.5)
            p.setPen(QPen(QColor(tc.red(), tc.green(), tc.blue(), 175 if deg % 45 == 0 else 95), 1.6 if deg % 45 == 0 else 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(bx + math.cos(ar) * r1, by + math.sin(ar) * r1), QPointF(bx + math.cos(ar) * r2, by + math.sin(ar) * r2))
    has_w1 = item.get("comp_outline_scroll") not in (None, "", "none") or item.get("visual_style") == "balance" or item.get("outer_ring_wheel") in ("balance", "track_skip")
    has_w2 = bool(item.get("outer_ring_thumbwheel")) or item.get("comp_outline_thumb") not in (None, "", "none")
    w_val = max(-1.0, min(1.0, float(item.get("_wheel_orb_val", item.get("_balance_val", 0.0)))))
    tw_val = max(-1.0, min(1.0, float(item.get("_thumb_orb_val", 0.0))))
    sys_acc = _get_system_accent() or QColor("#A855F7")
    rings = []
    if has_w1: rings.append((rb + 3.5, w_val, _parse_hex_rgba(item.get("seek_color_1", "")) or sys_acc))
    if has_w2: rings.append((rb + 9.0, tw_val, _parse_hex_rgba(item.get("seek_color_2", "")) or sys_acc.lighter(135)))
    for r_ring, pos_v, rc in rings:
        p.setPen(QPen(QColor(rc.red(), rc.green(), rc.blue(), 70), 2.2))
        p.drawEllipse(QPointF(bx, by), r_ring, r_ring)
        ang = math.radians(-90.0 + pos_v * 125.0)
        ox, oy = bx + math.cos(ang) * r_ring, by + math.sin(ang) * r_ring
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(rc.red(), rc.green(), rc.blue(), 115)); p.drawEllipse(QPointF(ox, oy), 8.5, 8.5)
        p.setBrush(rc); p.drawEllipse(QPointF(ox, oy), 4.5, 4.5)
        p.setBrush(QColor(255, 255, 255, 235)); p.drawEllipse(QPointF(ox, oy), 1.9, 1.9)
    p.restore()

def _draw_balance_ring(p, bx, by, rb, item):
    bc = _parse_hex_rgba(item.get("balance_color", "")) or _parse_hex_rgba(item.get("glow_color", "")) or QColor("#38BDF8")
    bal = max(-1.0, min(1.0, float(item.get("_balance_val", 0.0))))
    r_arc = rb + 3.5; rect = QRectF(bx - r_arc, by - r_arc, r_arc * 2.0, r_arc * 2.0)
    p.save(); p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(bc.red(), bc.green(), bc.blue(), 60), 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawArc(rect, 205 * 16, 130 * 16)
    p.setPen(QPen(QColor(255, 255, 255, 190), 2.0)); p.drawLine(QPointF(bx, by + r_arc - 3.5), QPointF(bx, by + r_arc + 3.5))
    if abs(bal) > 0.02:
        p.setPen(QPen(bc, 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawArc(rect, 270 * 16, int(round(bal * 65.0 * 16)))
    drad = math.radians(-(270.0 + bal * 65.0)); dx, dy = bx + math.cos(drad) * r_arc, by + math.sin(drad) * r_arc
    p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(bc.red(), bc.green(), bc.blue(), 130)); p.drawEllipse(QPointF(dx, dy), 7.5, 7.5)
    p.setBrush(QColor("#FFFFFF")); p.drawEllipse(QPointF(dx, dy), 3.6, 3.6); p.restore()

def _audio_env():
    env = dict(os.environ)
    uid = 1000
    try: uid = os.stat(PROFILES_FILE).st_uid
    except Exception: pass
    env["XDG_RUNTIME_DIR"] = f"/run/user/{uid}"
    return env

_AUDIO_BANDS = [0.06] * 7
_AUDIO_THREAD_STARTED = False

def _ensure_audio_monitor():
    global _AUDIO_THREAD_STARTED
    if _AUDIO_THREAD_STARTED: return
    _AUDIO_THREAD_STARTED = True
    def _reader():
        import struct, shutil
        while True:
            try:
                if shutil.which("pw-cat"):
                    cmd = (["stdbuf", "-o0"] if shutil.which("stdbuf") else []) + ["pw-cat", "--record", "-P", "{ stream.capture.sink=true node.latency=128/8000 }", "--rate", "8000", "--channels", "1", "--format", "s16", "-"]
                else:
                    cmd = ["parec", "--format=s16le", "--channels=1", "--rate=8000", "--latency-msec=40", "-d", "@DEFAULT_SINK@.monitor"]
                proc = litio_daemon.subprocess.Popen(cmd, stdout=litio_daemon.subprocess.PIPE, stderr=litio_daemon.subprocess.DEVNULL, env=_audio_env())
                chunk_bytes = 256
                while True:
                    raw = proc.stdout.read(chunk_bytes)
                    if not raw or len(raw) < chunk_bytes: break
                    samples = struct.unpack("<128h", raw)
                    step = 128 // 7
                    for bi in range(7):
                        seg = samples[bi * step:(bi + 1) * step]
                        rms = (sum(x * x for x in seg) / max(1, len(seg))) ** 0.5
                        norm = min(1.0, rms / 4200.0)
                        _AUDIO_BANDS[bi] = _AUDIO_BANDS[bi] * 0.48 + norm * 0.52
            except Exception:
                time.sleep(1.5)
    threading.Thread(target=_reader, daemon=True).start()

def _draw_audio_waveform(p, bx, by, rb, item):
    _ensure_audio_monitor()
    p.save()
    c1 = _parse_hex_rgba(item.get("seek_color_1", "")) or _parse_hex_rgba(item.get("glow_color", "")) or QColor("#06B6D4")
    c2 = _parse_hex_rgba(item.get("seek_color_2", "")) or QColor("#EC4899")
    bw = 3.2; gap = 5.4; start_x = bx - 3.0 * gap
    peak = max(_AUDIO_BANDS)
    t = time.monotonic() * 3.0
    for idx_b in range(7):
        lvl = _AUDIO_BANDS[idx_b] if peak > 0.03 else (0.12 + 0.06 * math.sin(t + idx_b * 0.9))
        h = max(5.0, (rb * 0.92) * min(1.0, lvl * 1.25))
        p.setPen(QPen(c1 if idx_b % 2 == 0 else c2, bw, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        xp = start_x + idx_b * gap
        p.drawLine(QPointF(xp, by - h * 0.5), QPointF(xp, by + h * 0.5))
    p.restore()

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
    elif k == "play": p.drawPolygon([QPointF(cx-r*0.42,cy-r*0.62),QPointF(cx+r*0.65,cy),QPointF(cx-r*0.42,cy+r*0.62)])
    elif k == "pause": p.drawLine(QPointF(cx-r*0.32,cy-r*0.58),QPointF(cx-r*0.32,cy+r*0.58)); p.drawLine(QPointF(cx+r*0.32,cy-r*0.58),QPointF(cx+r*0.32,cy+r*0.58))
    elif k == "play_pause": p.drawPolygon([QPointF(cx-r*0.65,cy-r*0.55),QPointF(cx-r*0.05,cy),QPointF(cx-r*0.65,cy+r*0.55)]); p.drawLine(QPointF(cx+r*0.25,cy-r*0.52),QPointF(cx+r*0.25,cy+r*0.52)); p.drawLine(QPointF(cx+r*0.62,cy-r*0.52),QPointF(cx+r*0.62,cy+r*0.52))
    elif k in ("waveform", "equalizer"):
        hs = [0.35, 0.85, 0.55, 1.0, 0.45] if k == "waveform" else [0.85, 0.45, 0.95, 0.6, 0.8]
        for idx_w, hw in enumerate(hs): xx = cx - r*0.64 + idx_w * r*0.32; p.drawLine(QPointF(xx, cy - r*0.65*hw), QPointF(xx, cy + r*0.65*hw))
    elif k == "headphones": p.drawArc(QRectF(cx-r*0.72,cy-r*0.68,r*1.44,r*1.36),0*16,180*16); p.drawRoundedRect(QRectF(cx-r*0.78,cy-r*0.05,r*0.34,r*0.65),3,3); p.drawRoundedRect(QRectF(cx+r*0.44,cy-r*0.05,r*0.34,r*0.65),3,3)
    elif k == "terminal": p.drawRoundedRect(QRectF(cx-r*0.78,cy-r*0.62,r*1.56,r*1.24),3,3); p.drawLine(QPointF(cx-r*0.45,cy-r*0.22),QPointF(cx-r*0.12,cy+r*0.05)); p.drawLine(QPointF(cx-r*0.12,cy+r*0.05),QPointF(cx-r*0.45,cy+r*0.32)); p.drawLine(QPointF(cx+r*0.05,cy+r*0.32),QPointF(cx+r*0.45,cy+r*0.32))
    elif k == "code": p.drawLine(QPointF(cx-r*0.32,cy-r*0.45),QPointF(cx-r*0.75,cy)); p.drawLine(QPointF(cx-r*0.75,cy),QPointF(cx-r*0.32,cy+r*0.45)); p.drawLine(QPointF(cx+r*0.32,cy-r*0.45),QPointF(cx+r*0.75,cy)); p.drawLine(QPointF(cx+r*0.75,cy),QPointF(cx+r*0.32,cy+r*0.45)); p.drawLine(QPointF(cx+r*0.12,cy-r*0.58),QPointF(cx-r*0.12,cy+r*0.58))
    elif k == "globe": p.drawEllipse(QPointF(cx,cy),r*0.72,r*0.72); p.drawEllipse(QPointF(cx,cy),r*0.34,r*0.72); p.drawLine(QPointF(cx-r*0.72,cy),QPointF(cx+r*0.72,cy))
    elif k == "camera": p.drawRoundedRect(QRectF(cx-r*0.78,cy-r*0.48,r*1.56,r*1.06),3,3); p.drawEllipse(QPointF(cx,cy+r*0.05),r*0.32,r*0.32); p.drawLine(QPointF(cx-r*0.32,cy-r*0.48),QPointF(cx-r*0.18,cy-r*0.7)); p.drawLine(QPointF(cx-r*0.18,cy-r*0.7),QPointF(cx+r*0.18,cy-r*0.7)); p.drawLine(QPointF(cx+r*0.18,cy-r*0.7),QPointF(cx+r*0.32,cy-r*0.48))
    elif k == "sliders":
        for yy, xx in ((-0.45, -0.25), (0.0, 0.3), (0.45, -0.1)): p.drawLine(QPointF(cx-r*0.72,cy+r*yy),QPointF(cx+r*0.72,cy+r*yy)); p.drawEllipse(QPointF(cx+r*xx,cy+r*yy),r*0.18,r*0.18)
    elif k in ("layers", "grid"):
        if k == "grid":
            for gx in (-0.58, 0.12):
                for gy in (-0.58, 0.12): p.drawRoundedRect(QRectF(cx+r*gx,cy+r*gy,r*0.46,r*0.46),2,2)
        else: p.drawPolygon([QPointF(cx,cy-r*0.7),QPointF(cx+r*0.75,cy-r*0.25),QPointF(cx,cy+r*0.2),QPointF(cx-r*0.75,cy-r*0.25)]); p.drawLine(QPointF(cx-r*0.75,cy+r*0.22),QPointF(cx,cy+r*0.67)); p.drawLine(QPointF(cx,cy+r*0.67),QPointF(cx+r*0.75,cy+r*0.22))
    elif k in ("moon", "sun"):
        p.drawEllipse(QPointF(cx,cy),r*0.48 if k=="moon" else r*0.34,r*0.48 if k=="moon" else r*0.34)
        if k == "sun":
            for a in range(0,360,45): rd=math.radians(a); p.drawLine(QPointF(cx+math.cos(rd)*r*0.54,cy+math.sin(rd)*r*0.54),QPointF(cx+math.cos(rd)*r*0.8,cy+math.sin(rd)*r*0.8))
    elif k in ("battery", "cpu", "wifi", "bell", "eye", "save", "trash", "file", "refresh", "rocket"):
        p.drawRoundedRect(QRectF(cx-r*0.65,cy-r*0.55,r*1.3,r*1.1),3,3); p.drawEllipse(QPointF(cx,cy),r*0.24,r*0.24)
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


class BubbleSandboxPreview(QWidget):
    def __init__(self, slot_item=None, base_hex=""):
        super().__init__()
        self.item = slot_item or {}; self.base_hex = base_hex
        self.live_exec = False; self._pill_txt = ""; self._pill_t = 0.0; self._gauge_val = 64
        self.setFixedSize(290, 268); self.setMouseTracking(True)
        self._wf_tmr = QTimer(self); self._wf_tmr.timeout.connect(self.update); self._wf_tmr.start(35)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        def _sb_tick():
            if not self.isVisible(): return
            sd_o = getattr(self, "_skip_orb_deg", 0.0)
            if abs(sd_o) > 0.15:
                self._skip_orb_deg = sd_o * 0.80
            elif sd_o != 0.0:
                self._skip_orb_deg = 0.0
            self.update()
        self._tmr = QTimer(self); self._tmr.timeout.connect(_sb_tick); self._tmr.start(35)

    def set_slot(self, item):
        self.item = item if isinstance(item, dict) else {}
        self.update()

    def _emit_cmd(self, trig, fn_id, real_fn=None):
        self._pill_txt = f"{trig} → {fn_id}"; self._pill_t = time.monotonic(); self.update()
        if self.live_exec and callable(real_fn):
            real_fn()

    def wheelEvent(self, ev):
        up = ev.angleDelta().y() > 0
        oring = self.item.get("outer_ring_wheel", "")
        if self.item.get("visual_style") == "balance" or oring in ("balance", "track_skip"):
            nb = max(-1.0, min(1.0, round(float(self.item.get("_balance_val", 0.0)) + (0.18 if up else -0.18), 2)))
            self.item["_balance_val"] = nb
            if oring == "track_skip":
                self._emit_cmd("⏮️⏭️ Track-Skip", "Nächster Titel" if up else "Vorheriger Titel"); return
            side = "Mitte" if abs(nb) < 0.05 else (f"Links {int(abs(nb)*100)}%" if nb < 0 else f"Rechts {int(nb*100)}%")
            self._emit_cmd("⚖️ Balance L/R", side); return
        if self.item.get("action") == "sys_track_skip" or self.item.get("plugin_id") == "track_skip":
            self._skip_orb_deg = max(-58.0, min(58.0, getattr(self, "_skip_orb_deg", 0.0) * 0.35 + (44.0 if up else -44.0)))
            self._emit_cmd("⏭️ Nächster Titel" if up else "⏮️ Vorheriger Titel", "playerctl next" if up else "playerctl previous"); return
        if self.item.get("plugin_id") == "media_seek" or self.item.get("action") in ("sys_media", "media_seek_fwd", "media_seek_back") or oring == "seek":
            if _is_live_stream():
                self._emit_cmd("🚫 Livestream", "Spulen blockiert"); return
            self._seek_spin_v = max(-26.0, min(26.0, getattr(self, "_seek_spin_v", 0.0) * 0.72 + (-11.0 if up else 11.0)))
            step_s = int(self.item.get("seek_step", 5) or 5)
            if _is_live_stream(): self._emit_cmd("🚫 Livestream", "Spulen blockiert"); return
            self._emit_cmd("⏩ Spulen +" + str(step_s) + "s" if up else "⏪ Spulen -" + str(step_s) + "s", f"position {step_s}+" if up else f"position {step_s}-"); return
        if self.item.get("plugin_id") == "media_target" or self.item.get("action") in ("media_target_cycle", "media_target_next", "media_target_prev"):
            nxt = _step_media_target(1 if up else -1)
            nice, _, _ = _player_brand_info(nxt)
            self._emit_cmd("🎯 Medienziel", nice); return
        if self.item.get("action") in ("power_profile_cycle", "sys_power") or self.item.get("plugin_id") == "power_profile":
            steps = (33, 67, 100); names = ["🟢 Energiesparen (120°)", "🟡 Ausgewogen (240°)", "🔴 Leistung (360°)"]
            cur_i = 0 if self._gauge_val <= 40 else (1 if self._gauge_val < 90 else 2)
            nxt_i = min(2, cur_i + 1) if up else max(0, cur_i - 1)
            self._gauge_val = steps[nxt_i]; self.item["_preview_state"] = ("power-saver", "balanced", "performance")[nxt_i]
            self._emit_cmd("⚡ Energieprofil (Raststufe)", names[nxt_i]); return
        plg_chk = bubble_plugins.get_plugin(self.item.get("plugin_id", "")) or bubble_plugins.get_plugin_for_action(self.item.get("action", ""))
        if not (plg_chk and getattr(plg_chk, "gauge_kind", "")):
            act_w = (plg_chk.wheel_spec["up"] if up else plg_chk.wheel_spec["down"]) if (plg_chk and plg_chk.wheel_spec) else ("Scroll ↑" if up else "Scroll ↓")
            self._emit_cmd("🎡 Scroll ↑" if up else "🎡 Scroll ↓", act_w); return
        mx = 150 if self.item.get("allow_overdrive", True) else 100
        prev_v = self._gauge_val
        self._gauge_val = max(0, min(mx, self._gauge_val + (5 if up else -5)))
        if self.item.get("overdrive_ratchet", True) and ((prev_v < 100 <= self._gauge_val) or (prev_v > 100 >= self._gauge_val)):
            self._gauge_val = 100
            self._emit_cmd("🧲 Mausrad-Rastpunkt", "100 % (Overdrive-Schwelle)"); return
        plg = bubble_plugins.get_plugin(self.item.get("plugin_id", "")) or bubble_plugins.get_plugin_for_action(self.item.get("action", ""))
        sp = plg.wheel_spec if plg else get_bubble_wheel_class(self.item.get("action", ""))[1]
        act_w = (sp["up"] if up else sp["down"]) if sp else "Scroll"
        self._emit_cmd("🎡 Scroll ↑" if up else "🎡 Scroll ↓", act_w, (lambda: litio_daemon.trigger_action(act_w)) if sp else None)

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            fn = self.item.get("trigger_double", "none")
            self._emit_cmd("🖱️ Doppelklick", fn)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.MiddleButton:
            pmodes = ["playback", "volume", "source"]
            cur_pm = self.item.get("active_primary_mode", "playback")
            nxt_pm = pmodes[(pmodes.index(cur_pm) + 1) % len(pmodes)] if cur_pm in pmodes else "volume"
            self.item["active_primary_mode"] = nxt_pm; self.item.pop("_preview_state", None)
            self._emit_cmd("🖱️ Mittelklick → Modus", {"playback": "Playback", "volume": "Lautstärke & Mute", "source": "Medienquelle"}[nxt_pm]); return
        if ev.button() == Qt.MouseButton.RightButton:
            self._emit_cmd("🖱️ Rechtsklick", self.item.get("trigger_right", "menu")); return
        if ev.button() == Qt.MouseButton.LeftButton:
            fn = self.item.get("trigger_left", "default")
            if self.item.get("base_action") == "status_play" or self.item.get("plugin_id") == "media_seek":
                nxt_st = "paused" if self.item.get("_preview_state", "playing") == "playing" else "playing"
                self.item["_preview_state"] = nxt_st
                self._emit_cmd("⏯️ Status-Wechsel", "Pause (⏸️)" if nxt_st == "playing" else "Play (▶️)", lambda: litio_daemon.trigger_action("XF86AudioPlay")); return
            plg = bubble_plugins.get_plugin(self.item.get("plugin_id", "")) or bubble_plugins.get_plugin_for_action(self.item.get("action", ""))
            self._emit_cmd("🖱️ Linksklick", fn, (lambda: plg.on_menu_action(fn, self.item, {})) if (plg and fn != "default") else None)

    def paintEvent(self, ev):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        th = _orbit_theme(bool(self.item.get("use_sys_color", False)), self.base_hex); act = self.item.get("action", "")
        p.setPen(QPen(QColor("#2E293D"), 1.5)); p.setBrush(QColor("#14111D")); p.drawRoundedRect(2, 2, 286, 264, 16, 16)
        p.setClipRect(4, 4, 282, 260)
        s_idx = int(self.item.get("_slot_idx", 1)) % 8
        rad_b = math.radians(-90.0 + s_idx * 45.0)
        dcx = 145.0 - math.cos(rad_b) * 182.0
        dcy = 136.0 - math.sin(rad_b) * 182.0
        ring = QPainterPath(); ring.addEllipse(QPointF(dcx, dcy), 232, 232); hole = QPainterPath(); hole.addEllipse(QPointF(dcx, dcy), 132, 132)
        p.setPen(QPen(th["ring_pen"], 1.8)); p.setBrush(QColor(22, 18, 32, 230)); p.drawPath(ring.subtracted(hole))
        pstate = self.item.get("_preview_state", "")
        is_muted = (pstate == "muted")
        is_hover = (pstate == "hover")
        is_od = (not is_muted) and ((pstate == "overdrive") or (self._gauge_val > 100))
        val_eff = 124 if (is_od and self._gauge_val <= 100) else self._gauge_val
        bx, by, rb = dcx + math.cos(rad_b) * 182.0, dcy + math.sin(rad_b) * 182.0, (56.0 if is_od else 52.0)
        plg = bubble_plugins.get_plugin(self.item.get("plugin_id", "")) or bubble_plugins.get_plugin_for_action(act)
        st_deg_ccw = (90.0 - s_idx * 45.0) % 360.0
        if self.item.get("plugin_id") == "media_target" or act in ("media_target_cycle", "media_target_next", "media_target_prev"):
            _draw_media_target_ring(p, bx, by, rb, self.item)
        if bool(plg and getattr(plg, "gauge_kind", "")):
            arc_r = QRectF(dcx - 182, dcy - 182, 364, 364); p.setBrush(Qt.BrushStyle.NoBrush)
            if (plg and plg.gauge_kind == "pwr") or act in ("power_profile_cycle", "sys_power"):
                pwr_step = 1 if pstate == "power-saver" else (2 if pstate == "balanced" else (3 if pstate == "performance" else (1 if val_eff <= 40 else (2 if val_eff < 90 else 3))))
                base_c = (_parse_hex_rgba(self.item.get("pwr_low_color", "")) or QColor("#22C55E")) if pwr_step == 1 else ((_parse_hex_rgba(self.item.get("pwr_mid_color", "")) or QColor("#EAB308")) if pwr_step == 2 else (_parse_hex_rgba(self.item.get("pwr_high_color", "")) or QColor("#EF4444")))
                span_base = -int(pwr_step * 120 * 16)
            else:
                if is_muted and self.item.get("mute_dim_gauge", True):
                    base_c = _parse_hex_rgba(self.item.get("mute_gauge_color", "")) or QColor("#64748B")
                elif is_hover:
                    base_c = _parse_hex_rgba(self.item.get("hover_glow_color", "")) or _parse_hex_rgba(self.item.get("glow_color", "")) or QColor("#C084FC")
                else:
                    base_c = _parse_hex_rgba(self.item.get(f"state_{pstate}_color", "")) or _parse_hex_rgba(self.item.get("glow_color", "")) or (_get_system_accent() if self.item.get("use_sys_color") else None) or QColor("#A855F7")
                span_base = -int(min(100, val_eff) * 3.3 * 16)
            for c_i, w_i in ((QColor(base_c.red(), base_c.green(), base_c.blue(), 75), 44), (QColor(base_c.red()//2, base_c.green()//2, base_c.blue()//2, 235), 34), (base_c, 24), (QColor(255, 255, 255, 135), 5)):
                p.setPen(QPen(c_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawArc(arc_r, int(st_deg_ccw * 16), span_base)
            if is_od and self.item.get("allow_overdrive", True):
                od_c = _parse_hex_rgba(self.item.get("overdrive_color", "")) or QColor("#FF1EAD")
                od_span = min(140.0, max(36.0, (val_eff - 100) * 2.4))
                for c_i, w_i in ((QColor(od_c.red(), od_c.green(), od_c.blue(), 95), 50), (od_c, 26), (QColor(255, 245, 220, 185), 6)):
                    p.setPen(QPen(c_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawArc(arc_r, int(st_deg_ccw * 16), -int(od_span * 16))
                if self.item.get("overdrive_sparkle", True):
                    sp_c = _parse_hex_rgba(self.item.get("overdrive_sparkle_color", "")) or QColor("#FFFFFF")
                    tip_rad = math.radians(-(st_deg_ccw - od_span))
                    tx, ty = dcx + math.cos(tip_rad) * 182.0, dcy + math.sin(tip_rad) * 182.0
                    p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(sp_c.red(), sp_c.green(), sp_c.blue(), 145)); p.drawEllipse(QPointF(tx, ty), 13.0, 13.0)
                    p.setBrush(sp_c); p.drawEllipse(QPointF(tx, ty), 5.0, 5.0)
        all_sl = self.item.get("_all_slots") or []
        for off_n in (-1, 1):
            n_idx = (s_idx + off_n) % 8
            nr = math.radians(-90.0 + n_idx * 45.0)
            nx, ny = dcx + math.cos(nr) * 182.0, dcy + math.sin(nr) * 182.0
            p.setPen(QPen(QColor(110, 95, 145, 120), 1.6)); p.setBrush(QColor(26, 21, 38, 200)); p.drawEllipse(QPointF(nx, ny), 48.0, 48.0)
            if 0 <= n_idx < len(all_sl):
                draw_orbit_icon(p, QRectF(nx - 48, ny - 48, 96, 96), all_sl[n_idx].get("custom_icon") or all_sl[n_idx].get("icon", "vec:star"), QColor("#B4A8C8"), 19)
        st_ico, st_col, st_bdg = _resolve_bubble_state(self.item)
        if is_od:
            b_ring = _parse_hex_rgba(self.item.get("overdrive_ring_color", "")) or _parse_hex_rgba(self.item.get("overdrive_color", "")) or QColor("#FF8800")
            bc = _parse_hex_rgba(self.item.get("overdrive_fill_color", "")) or _parse_hex_rgba(self.item.get("fill_color", "")) or QColor("#241D35")
        elif is_hover:
            b_ring = _parse_hex_rgba(self.item.get("hover_glow_color", "")) or QColor("#C084FC")
            bc = _parse_hex_rgba(self.item.get("hover_fill_color", "")) or _parse_hex_rgba(self.item.get("fill_color", "")) or QColor("#2E2244")
        else:
            b_ring = _parse_hex_rgba(self.item.get(f"state_{pstate}_color", "")) or _parse_hex_rgba(self.item.get("glow_color", "")) or (_get_system_accent() if self.item.get("use_sys_color") else None) or QColor("#A855F7")
            bc = _parse_hex_rgba(self.item.get(f"state_{pstate}_fill", "")) or _parse_hex_rgba(self.item.get("fill_color", "")) or QColor("#241D35")
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(b_ring.red(), b_ring.green(), b_ring.blue(), 95), 11.0)); p.drawEllipse(QPointF(bx, by), rb, rb)
        b_out = _parse_hex_rgba(self.item.get(f"state_{pstate}_outline_color", "")) or _parse_hex_rgba(self.item.get("outline_color", "")) or b_ring
        rg_sb = QRadialGradient(QPointF(bx, by), rb)
        c_in, c_mid, c_out = QColor(bc), QColor(bc), QColor(bc)
        a_sb = bc.alpha() if bc.alpha() < 255 else 240
        c_in.setAlpha(a_sb); c_mid.setAlpha(int(a_sb * 0.84)); c_out.setAlpha(int(a_sb * 0.56))
        rg_sb.setColorAt(0.0, c_in); rg_sb.setColorAt(0.65, c_mid); rg_sb.setColorAt(1.0, c_out)
        p.setPen(QPen(b_out, 2.8)); p.setBrush(QBrush(rg_sb)); p.drawEllipse(QPointF(bx, by), rb, rb)
        if is_hover and (act == "sys_track_skip" or (plg and plg.plugin_id == "track_skip")):
            rc = _parse_hex_rgba(self.item.get("skip_ring_color", "")) or QColor("#06B6D4")
            dc = _parse_hex_rgba(self.item.get("skip_dot_color", "")) or QColor("#F43F5E")
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(rc.red(), rc.green(), rc.blue(), 95), 9.0)); p.drawEllipse(QPointF(bx, by), rb + 1.5, rb + 1.5)
            p.setPen(QPen(rc, 3.0)); p.drawEllipse(QPointF(bx, by), rb + 1.5, rb + 1.5)
            orb_deg = getattr(self, "_skip_orb_deg", 0.0)
            orb_rad = math.radians(-90.0 + orb_deg)
            ox, oy = bx + math.cos(orb_rad) * (rb + 1.5), by + math.sin(orb_rad) * (rb + 1.5)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(dc.red(), dc.green(), dc.blue(), 120)); p.drawEllipse(QPointF(ox, oy), 9.0, 9.0)
            p.setBrush(dc); p.drawEllipse(QPointF(ox, oy), 5.0, 5.0)
            p.setBrush(QColor(255, 255, 255, 230)); p.drawEllipse(QPointF(ox, oy), 2.0, 2.0)
        cdisp = self.item.get("comp_center") or self.item.get("center_display", "")
        if cdisp in ("waveform", "both") or self.item.get("visual_style") == "waveform": _draw_audio_waveform(p, bx, by, rb, self.item)
        tw_sb = self.item.get("trigger_thumbwheel") if self.item.get("trigger_thumbwheel") not in (None, "", "default", "none") else self.item.get("thumbwheel_mode", "none")
        if is_hover and tw_sb in ("balance", "balance_lr"): _draw_balance_ring(p, bx, by, rb, self.item)
        elif is_hover and tw_sb == "seek":
            sc1 = _parse_hex_rgba(self.item.get("balance_color", "")) or QColor("#38BDF8")
            sr = QRectF(bx - rb - 3, by - rb - 3, (rb + 3) * 2, (rb + 3) * 2); p.save(); p.setBrush(Qt.BrushStyle.NoBrush)
            for idx_s in range(2):
                st_a = int(round(((time.monotonic() * 80.0) + idx_s * 180.0) * 16))
                p.setPen(QPen(sc1, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)); p.drawArc(sr, st_a, 115 * 16)
            p.restore()
        if self.item.get("outline_scale_ticks") or self.item.get("comp_outline_scroll") not in (None, "", "none") or self.item.get("comp_outline_thumb") not in (None, "", "none"): _draw_outline_wheel_rings(p, bx, by, rb, self.item)
        if self.item.get("show_scale_ticks"):
            for tk in range(0, 360, 15):
                tr_a = math.radians(tk - 90.0)
                r_in, r_out = (156.0 if tk % 45 == 0 else 162.0), 192.0
                p.setPen(QPen(QColor(255, 255, 255, 180 if tk % 45 == 0 else 105), 2.0 if tk % 45 == 0 else 1.1))
                p.drawLine(QPointF(dcx + math.cos(tr_a) * r_in, dcy + math.sin(tr_a) * r_in), QPointF(dcx + math.cos(tr_a) * r_out, dcy + math.sin(tr_a) * r_out))
        ic_col = _parse_hex_rgba(self.item.get(f"state_{pstate}_icon_color", "")) or _parse_hex_rgba(self.item.get("icon_color", "")) or st_col or QColor("#FFFFFF")
        if cdisp != "waveform":
            draw_orbit_icon(p, QRectF(bx - rb, by - rb, rb * 2, rb * 2), st_ico or self.item.get("icon", "vec:star"), ic_col, 22)
        _draw_bubble_badge(p, bx, by, rb, st_bdg)
        lf = QFont("Sans", 9, QFont.Weight.Bold); lf.setItalic(True); p.setFont(lf); p.setPen(QColor("#F3E8FF"))
        p.drawText(QRectF(bx - 64, by + rb + 4, 128, 22), Qt.AlignmentFlag.AlignCenter, i18n.tr(self.item.get("label", "")))
        if self._pill_txt:
            p.setPen(QPen(QColor("#A855F7"), 1.2)); p.setBrush(QColor(22, 18, 34, 235)); p.drawRoundedRect(10, 10, 270, 26, 9, 9)
            p.setFont(QFont("Sans", 8, QFont.Weight.Bold)); p.setPen(QColor("#F3E8FF")); p.drawText(QRectF(14, 10, 262, 26), Qt.AlignmentFlag.AlignCenter, self._pill_txt)
        p.end()

class OrbitVisualPad(QWidget):
    def __init__(self, slots, on_pick, show_labels=True, use_sys_color=False, custom_color="", on_context_menu=None, on_double_click=None):
        super().__init__(); self.slots, self.on_pick, self.on_context_menu, self.on_double_click, self.sel, self.show_labels, self.use_sys_color, self.custom_color, self._gauge = slots, on_pick, on_context_menu, on_double_click, 0, show_labels, use_sys_color, custom_color, None
        self.setFixedSize(440, 440); self.setCursor(Qt.CursorShape.PointingHandCursor); self.refresh_gauge()
        self._pulse_tmr = QTimer(self); self._pulse_tmr.timeout.connect(lambda: self.update() if self.isVisible() else None); self._pulse_tmr.start(45)
    def mouseDoubleClickEvent(self, ev):
        if ev.button() != Qt.MouseButton.LeftButton: return
        self.mousePressEvent(ev)
        if callable(self.on_double_click): self.on_double_click(self.sel)
    def refresh_gauge(self):
        act = self.slots[self.sel].get("action", "") if 0 <= self.sel < len(self.slots) else ""
        kind = "vol" if act in ("XF86AudioMute","XF86AudioRaiseVolume","XF86AudioLowerVolume","fine_vol_up","fine_vol_down","sys_sound") else ("mic" if act in ("mic_mute","mic_vol_up","mic_vol_down") else ("bri" if act in ("XF86MonBrightnessUp","XF86MonBrightnessDown","sys_display") else ("pwr" if act in ("power_profile_cycle","sys_power") else None)))
        if not kind: self._gauge = None; self.update(); return
        def _poll(k=kind):
            try:
                import re, glob, shutil
                if k in ("vol", "mic"):
                    if shutil.which("wpctl"):
                        out = litio_daemon.subprocess.check_output(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@" if k=="vol" else "@DEFAULT_AUDIO_SOURCE@"], text=True, env=_audio_env())
                        m = re.search(r"([0-9.]+)", out); self._gauge = (k, min(150 if k=="vol" else 100, int(round(float(m.group(1)) * 100))) if m else 0)
                    else:
                        out = litio_daemon.subprocess.check_output(["pactl", "get-sink-volume" if k=="vol" else "get-source-volume", "@DEFAULT_SINK@" if k=="vol" else "@DEFAULT_SOURCE@"], text=True, env=_audio_env())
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
            if math.hypot(ev.position().x()-(220+math.cos(rad)*148), ev.position().y()-(220+math.sin(rad)*148)) <= 48:
                self.sel = i; self.refresh_gauge(); self.on_pick(i); self.update()
                if ev.button() == Qt.MouseButton.RightButton and callable(self.on_context_menu):
                    self.on_context_menu(i, ev.globalPosition().toPoint())
                break
    def paintEvent(self, ev):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); th = _orbit_theme(getattr(self, "use_sys_color", False), getattr(self, "custom_color", "")); asc = th["bub_act"].alpha() / 255.0
        ring = QPainterPath(); ring.addEllipse(QPointF(220,220),192,192); hole = QPainterPath(); hole.addEllipse(QPointF(220,220),104,104)
        p.setPen(QPen(th["ring_pen"], 1.5)); p.setBrush(QBrush(QColor(18,15,25,int(218*max(0.35,asc))))); p.drawPath(ring.subtracted(hole))
        g = getattr(self, "_gauge", None)
        if g:
            kind, val, *rest = g
            glow, edge, core, hi = _gauge_colors_for(self.slots[self.sel] if 0 <= self.sel < len(self.slots) else None, kind, val, th, getattr(self, "use_sys_color", False))
            p.setBrush(Qt.BrushStyle.NoBrush)
            for col_i, w_i in ((glow,34),(edge,25),(core,18),(hi,5)): p.setPen(QPen(col_i,w_i,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap)); p.drawArc(QRectF(72,72,296,296),int(((90-self.sel*45)%360)*16),-int(round(min(359.0, val*(3.58 if kind=="pwr" else 3.3))*16)))
        b_pos = []
        for i, item in enumerate(self.slots[:8]):
            rad = math.radians(i*45-90); bx, by = 220+math.cos(rad)*148, 220+math.sin(rad)*148; act = (i==self.sel); rb = 48 if act else 44; b_pos.append((bx,by,rb,act,item))
            bc = (_parse_hex_rgba(item.get("fill_color", "")) or QColor(th["bub_act"])) if act else QColor("#221C30"); rg = QRadialGradient(QPointF(bx,by),rb); c1,c2,c3 = QColor(bc),QColor(bc),QColor(bc); has_fa = act and len(str(item.get("fill_color","")).strip().lstrip("#"))==8; a0 = bc.alpha() if has_fa else int((244 if act else 226)*asc); c1.setAlpha(a0); c2.setAlpha(int(a0*(0.844 if act else 0.805))); c3.setAlpha(int(a0*(0.566 if act else 0.509))); rg.setColorAt(0.0,c1); rg.setColorAt(0.65,c2); rg.setColorAt(1.0,c3); sp = (_special_bubble_glow(item.get("action",""), g, item.get("glow_color","")) or QColor(th["bub_act_pen"])) if act else None; p.setBrush(Qt.BrushStyle.NoBrush); (p.setPen(QPen(QColor(sp.red(),sp.green(),sp.blue(),68),10.0)), p.drawEllipse(QPointF(bx,by),rb,rb), p.setPen(QPen(QColor(sp.red(),sp.green(),sp.blue(),142),5.0)), p.drawEllipse(QPointF(bx,by),rb,rb), p.setPen(QPen(sp,2.6))) if sp else p.setPen(QPen(th["bub_act_pen"] if act else th["bub_pen"],2.6 if act else 1.5)); p.setBrush(QBrush(rg)); p.drawEllipse(QPointF(bx,by),rb,rb)
            st_ico, st_col, st_bdg = _resolve_bubble_state(item)
            draw_orbit_icon(p, QRectF(bx-rb,by-rb,rb*2,rb*2), st_ico or item.get("icon","•"), st_col or (QColor("#FFFFFF") if act else th["lbl_act"]), 21 if act else 18)
            _draw_bubble_badge(p, bx, by, rb, st_bdg)
        if not getattr(self, "show_labels", True): return
        lf = QFont("Sans",8,QFont.Weight.Bold); lf.setItalic(True); p.setFont(lf)
        for bx, by, rb, act, item in b_pos:
            lbl = i18n.tr(item.get("label","")); lr = QRectF(max(4.0,min(324.0,bx-56)),by+rb-12,112,28); p.setPen(QColor("#0B0812"))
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

def list_all_icons():
    out = list(VEC_ICONS)
    for d in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons"), os.path.expanduser("~/.config/litio-optionless/icons")):
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                if fn.lower().endswith(".svg"):
                    out.append((f"svg:{fn}", fn[:-4].replace("_", " ").title()))
    return out

def draw_orbit_icon(p, rect, icon_str, col, px=22):
    s_ico = str(icon_str or "vec:star")
    if s_ico == "none": return
    if s_ico.startswith("svg:"):
        fn = s_ico.split(":", 1)[1]
        for d in (os.path.expanduser("~/.config/litio-optionless/icons"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")):
            fp = os.path.join(d, fn)
            if os.path.isfile(fp):
                try:
                    from PyQt6.QtSvg import QSvgRenderer
                    pm = QPixmap(int(px*1.5), int(px*1.5)); pm.fill(Qt.GlobalColor.transparent)
                    qp = QPainter(pm); QSvgRenderer(fp).render(qp)
                    qp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn); qp.fillRect(pm.rect(), col); qp.end()
                    p.drawPixmap(int(rect.center().x()-pm.width()/2), int(rect.center().y()-pm.height()/2), pm); return
                except Exception: break
    if not s_ico.startswith("vec:"):
        p.setPen(col); p.setFont(QFont("Sans", px)); p.drawText(rect, Qt.AlignmentFlag.AlignCenter, s_ico); return
    k = s_ico.split(":", 1)[1]; cx, cy, r = rect.center().x(), rect.center().y(), px * 0.56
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
    "media_target":  {"actions": ("media_target_cycle", "media_target_next", "media_target_prev"), "up": "media_target_next", "down": "media_target_prev", "delay": 140, "ratchet": True, "debounce": 0.14},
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
    if act_s in ("media_target_cycle", "media_target_next", "media_target_prev"):
        _, _, mc = _player_brand_info(_get_target_player())
        return c or mc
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
def get_bubble_wheel_class(act, pid=""):
    plg = (bubble_plugins.get_plugin(pid) if pid else None) or bubble_plugins.get_plugin_for_action(act)
    if plg and plg.wheel_spec:
        spec = dict(plg.wheel_spec)
        spec["actions"] = tuple(plg.actions)
        return plg.plugin_id, spec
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
                self._seek_spin_v = sv * 0.94
                self.update()
            sd_o = getattr(self, "_skip_orb_deg", 0.0)
            if abs(sd_o) > 0.15:
                self._skip_orb_deg = sd_o * 0.80; self.update()
            elif sd_o != 0.0:
                self._skip_orb_deg = 0.0; self.update()
            elif getattr(self, "_gauge", None) and ((self._gauge[0] == "pwr" and self._gauge[1] >= 100) or (self._gauge[0] == "vol" and self._gauge[1] > 100)):
                self.update()
        _pt = QTimer(self); _pt.timeout.connect(lambda: _tick_anim() if self.isVisible() else None); _pt.start(25)
        try:
            from PyQt6.QtCore import QFileSystemWatcher
            self._live_w = QFileSystemWatcher([PROFILES_FILE], self)
            def _reload_overlay_from_disk():
                if os.path.exists(PROFILES_FILE) and PROFILES_FILE not in self._live_w.files():
                    self._live_w.addPath(PROFILES_FILE)
                try:
                    cfg_n = json.load(open(PROFILES_FILE, encoding="utf-8"))
                    sl_key = getattr(self, "_last_slot_arg", "") or getattr(self, "_vis_tag", "") or ""
                    if sl_key == "default": sl_key = ""
                    s2, ca2, ic2 = get_active_orbit_slots(cfg_n, sl_key)
                    if s2:
                        self.slots = list(s2)
                        self.center_act = ca2
                        if ic2: self.app_icon = ic2
                        st2 = get_orbit_style(cfg_n, sl_key)
                        self.show_labels, self.show_osd = st2["show_labels"], st2["show_osd"]
                        self.use_sys_color, self.custom_color = st2["sys_color"], st2["custom_color"]
                        self.update()
                except Exception:
                    pass
            self._live_w.fileChanged.connect(lambda _p: QTimer.singleShot(60, _reload_overlay_from_disk))
        except Exception:
            pass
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
        tag = "pinned" if getattr(self, "_pinned", False) else getattr(self, "_vis_tag", "default")
        open(os.path.join(_RT, "litio_orbit.vis"), "w").write(f"{tag}@{self.x()},{self.y()}@{self.center_act}")
    def trigger_and_close(self):
        if self.hovered >= 0:
            if self.slots[self.hovered].get("base_action") == "status_play":
                _LIVE_PLAY_CACHE[0] = not _LIVE_PLAY_CACHE[0]
                _LIVE_PLAY_CACHE[1] = time.monotonic() + 0.8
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
        if getattr(self, "_pinned", False) and self.isVisible():
            try:
                rdir = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", f"litio-{os.getuid()}")
                self._write_vis_state()
            except Exception: pass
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
            if 0 <= self.hovered < len(self.slots) and self.slots[self.hovered].get("trigger_left", "default") not in ("", "default", "none"):
                self._run_bubble_trigger(self.hovered, "trigger_left")
                if not getattr(self, "_pinned", False): self._sync_ratchet(False, sync_now=True); getattr(self, "_on_hide", self.hide)()
            elif self.hovered >= 0:
                self.trigger_and_close()
                if getattr(self, "_pinned", False): self._just_pinned = True
            else: self._sync_ratchet(False, sync_now=True); getattr(self, "_on_hide", self.hide)()
        elif ev.button() == Qt.MouseButton.MiddleButton and 0 <= self.hovered < len(self.slots):
            it = self.slots[self.hovered]
            if it.get("middle_cycle_modes"):
                self._cycle_bubble_mode(self.hovered)
            else:
                self._run_bubble_trigger(self.hovered, "trigger_middle")
        elif ev.button() == Qt.MouseButton.RightButton and 0 <= self.hovered < len(self.slots):
            it = self.slots[self.hovered]
            if it.get("trigger_right", "menu") == "action":
                self._run_bubble_trigger(self.hovered, "trigger_right_fn")
            else:
                self._open_bubble_context_menu(self.hovered, ev.globalPosition().toPoint())
        elif not getattr(self, "_pinned", False):
            self._sync_ratchet(False, sync_now=True); getattr(self, "_on_hide", self.hide)()

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton and 0 <= self.hovered < len(self.slots):
            self._run_bubble_trigger(self.hovered, "trigger_double")

    def _run_bubble_trigger(self, idx, key):
        it = self.slots[idx]; fn_id = it.get(key, "none")
        if not fn_id or fn_id == "none": return
        if it.get("base_action") == "status_play" or fn_id == "play_pause":
            _LIVE_PLAY_CACHE[0] = not _LIVE_PLAY_CACHE[0]
            _LIVE_PLAY_CACHE[1] = time.monotonic() + 0.8
        plg = bubble_plugins.get_plugin(it.get("plugin_id", "")) or bubble_plugins.get_plugin_for_action(it.get("action", ""))
        if plg and fn_id != "default" and plg.on_menu_action(fn_id, it, {"overlay": self, "slot_idx": idx}):
            self._refresh_gauge(); self.update(); return
        self.trigger_and_close()

    def _cycle_bubble_mode(self, idx):
        it = self.slots[idx]
        plg = bubble_plugins.get_plugin(it.get("plugin_id", "")) or bubble_plugins.get_plugin_for_action(it.get("action", ""))
        if not plg: return
        opts = [o["value"] for o in plg.trigger_options() if o["value"] != "none"]
        if len(opts) < 2: return
        cur = it.get("trigger_left", opts[0])
        nxt = opts[(opts.index(cur) + 1) % len(opts)] if cur in opts else opts[0]
        it["trigger_left"] = nxt; it["_preview_state"] = nxt
        self._refresh_gauge(); self.update()

    def _save_slot_to_disk(self, idx):
        if not os.path.exists(PROFILES_FILE) or not (0 <= idx < len(self.slots)): return
        try:
            cfg = json.load(open(PROFILES_FILE, encoding="utf-8"))
            clean = {k: v for k, v in self.slots[idx].items() if not str(k).startswith("_")}
            def _patch_profs(pmap):
                for pdata in (pmap or {}).values():
                    if not isinstance(pdata, dict): continue
                    orb = pdata.get("orbit", {}).get("slots")
                    if isinstance(orb, list) and idx < len(orb): orb[idx] = dict(clean)
                    for bval in pdata.get("buttons", {}).values():
                        if isinstance(bval, dict) and isinstance(bval.get("orbit_slots"), list) and idx < len(bval["orbit_slots"]):
                            bval["orbit_slots"][idx] = dict(clean)
            _patch_profs(cfg.get("profiles"))
            for dprofs in (cfg.get("device_profiles") or {}).values(): _patch_profs(dprofs)
            json.dump(cfg, open(PROFILES_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _open_standalone_bubble_cfg(self, idx):
        if not (0 <= idx < len(self.slots)): return
        self._save_slot_to_disk(idx)
        clean = {k: v for k, v in self.slots[idx].items() if not str(k).startswith("_")}
        if not getattr(self, "_pinned", False):
            self._sync_ratchet(False, sync_now=True); getattr(self, "_on_hide", self.hide)()
        rdir = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", f"litio-{os.getuid()}")
        os.makedirs(rdir, exist_ok=True)
        log_f = open(os.path.join(rdir, "bubble_editor.log"), "w", encoding="utf-8")
        litio_daemon.subprocess.Popen(
            [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bubble_editor.py"), "--slot-idx", str(idx), "--btn", str(getattr(self, "_vis_tag", "default")).split("|")[0], "--slot-json", json.dumps(clean, ensure_ascii=False)],
            start_new_session=True, stdout=log_f, stderr=log_f, env=dict(os.environ)
        )

    def _open_bubble_context_menu(self, idx, gpos):
        prev_m = getattr(self, "_active_ctx_menu", None)
        if prev_m is not None:
            try: prev_m.close(); prev_m.deleteLater()
            except Exception: pass
            self._active_ctx_menu = None
        item = self.slots[idx]
        act_s = item.get("action", "")
        plg = bubble_plugins.get_plugin(item.get("plugin_id", "")) or bubble_plugins.get_plugin_for_action(act_s)
        menu = QMenu(None)
        self._active_ctx_menu = menu
        menu.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        menu.setStyleSheet(
            "QMenu { background-color: #16131E; border: 1px solid #6D28D9; border-radius: 8px; padding: 5px; color: #EDE8F5; font-size: 12px; } "
            "QMenu::item { padding: 7px 14px; border-radius: 5px; color: #EDE8F5; } "
            "QMenu::item:selected, QMenu::item:hover { background-color: #9333EA; color: #FFFFFF; font-weight: 700; } "
            "QMenu::separator { height: 1px; background: #2E293D; margin: 4px 8px; }"
        )
        title_act = menu.addAction(f"✦ {i18n.tr(plg.name if plg else (item.get('label') or act_s or 'Bubble'))}")
        title_act.setEnabled(False)
        menu.addSeparator()
        act_map = {}
        if plg:
            for entry in plg.context_menu(item):
                a = menu.addAction(i18n.tr(entry.get("label", entry.get("id", ""))))
                act_map[a] = ("plugin", entry.get("id"))
            if act_map:
                menu.addSeparator()
        dir_act = menu.addAction(i18n.tr("⚙️ Bubble direkt konfigurieren…"))
        act_map[dir_act] = ("direct_cfg", None)
        cfg_act = menu.addAction(i18n.tr("🖥️ Haupt-Konfigurator öffnen…"))
        act_map[cfg_act] = ("open_gui", None)
        if plg:
            menu.addSeparator()
            dis_act = menu.addAction(i18n.tr("🚫 Plugin deaktivieren"))
            act_map[dis_act] = ("disable_plg", None)
            if plg.manifest.get("_source") == "user":
                uni_act = menu.addAction(i18n.tr("🗑️ Plugin deinstallieren"))
                act_map[uni_act] = ("uninstall_plg", None)
        chosen = menu.exec(gpos)
        self._active_ctx_menu = None
        if chosen in act_map:
            kind, mid = act_map[chosen]
            if kind == "plugin" and plg:
                res = plg.on_menu_action(mid, item, {"overlay": self, "slot_idx": idx})
                if res == "save" and os.path.exists(PROFILES_FILE):
                    try:
                        cfg = json.load(open(PROFILES_FILE, encoding="utf-8"))
                        json.dump(cfg, open(PROFILES_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                    except Exception:
                        pass
                self._refresh_gauge(); self.update()
            elif kind == "open_gui":
                if not getattr(self, "_pinned", False):
                    self._sync_ratchet(False, sync_now=True); getattr(self, "_on_hide", self.hide)()
                litio_daemon.subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "gui.py")])
            elif kind == "direct_cfg":
                self._open_standalone_bubble_cfg(idx)
            elif kind == "disable_plg" and plg:
                bubble_plugins.set_disabled(plg.plugin_id, True)
                self.update()
            elif kind == "uninstall_plg" and plg:
                bubble_plugins.uninstall_plugin(plg.plugin_id)
                self.update()
    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton and getattr(self, "_pinned", False):
            if getattr(self, "_just_pinned", False):
                self._just_pinned = False; return
            was_drag = getattr(self, "_dragging", False)
            self._drag_off = None; self._dragging = False
            if not was_drag and self.hovered >= 0:
                self.trigger_and_close()
    def _sync_live_balance(self):
        try:
            import shutil, re
            if shutil.which("pactl"):
                out = litio_daemon.subprocess.check_output(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], text=True, env=_audio_env(), stderr=litio_daemon.subprocess.DEVNULL)
                pcts = [int(x) for x in re.findall(r"(\d+)%", out)]
                if len(pcts) >= 2 and max(pcts[:2]) > 0:
                    lv, rv = pcts[0], pcts[1]
                    b_cur = round((rv - lv) / float(max(lv, rv)), 2)
                    for it in self.slots:
                        if it.get("trigger_thumbwheel") in ("balance", "balance_lr") or it.get("visual_style") == "balance":
                            it["_balance_val"] = b_cur
        except Exception:
            pass

    def _refresh_gauge(self):
        self._sync_live_balance()
        if not (0 <= self.hovered < len(self.slots)): self._gauge = None; return
        act = self.slots[self.hovered].get("action", "")
        kind = "vol" if act in ("XF86AudioMute", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "fine_vol_up", "fine_vol_down", "sys_sound") else ("mic" if act in ("mic_mute", "mic_vol_up", "mic_vol_down") else ("bri" if act in ("XF86MonBrightnessUp", "XF86MonBrightnessDown", "sys_display", "sys_display") else ("pwr" if act in ("power_profile_cycle", "sys_power") else None)))
        if not kind: self._gauge = None; return
        def _poll(k=kind):
            try:
                if k in ("vol", "mic"):
                    import re, shutil
                    if shutil.which("wpctl"):
                        wtrg = "@DEFAULT_AUDIO_SINK@" if k == "vol" else "@DEFAULT_AUDIO_SOURCE@"
                        out = litio_daemon.subprocess.check_output(["wpctl", "get-volume", wtrg], text=True, env=_audio_env())
                        m = re.search(r"([0-9.]+)", out); val = min(litio_daemon._get_max_vol(), int(round(float(m.group(1)) * 100))) if m else 0
                        if 0 <= self.hovered < len(self.slots): self.slots[self.hovered]["_muted"] = ("[MUTED]" in out)
                    else:
                        trg = "@DEFAULT_SINK@" if k == "vol" else "@DEFAULT_SOURCE@"
                        cmd = "get-sink-volume" if k == "vol" else "get-source-volume"
                        out = litio_daemon.subprocess.check_output(["pactl", cmd, trg], text=True, env=_audio_env())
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
        if abs(acc) < 95: self._w_acc = acc; return
        self._w_acc = 0
        now_w = time.monotonic()
        if now_w - getattr(self, "_w_rate_t", 0.0) < 0.055: return
        self._w_rate_t = now_w
        up = dy > 0
        if 0 <= self.hovered < len(self.slots):
            cname, sp = get_bubble_wheel_class(self.slots[self.hovered].get("action", ""), self.slots[self.hovered].get("plugin_id", ""))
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
                if cname == "media_target":
                    nxt = _step_media_target(1 if up else -1)
                    nice, _, _ = _player_brand_info(nxt)
                    self._gauge = None
                    threading.Thread(target=lambda: haptic_mx4.play_haptic(0), daemon=True).start()
                    self.update(); return
                if cname == "track_skip":
                    self._skip_orb_deg = max(-58.0, min(58.0, getattr(self, "_skip_orb_deg", 0.0) * 0.35 + (44.0 if up else -44.0))); self.update()
                if act_w in ("media_seek_fwd", "media_seek_back"):
                    cur_sl_w = self.slots[self.hovered]
                    tgt_slot = str(cur_sl_w.get("target_player", "") or "").strip()
                    if _is_live_stream(tgt_slot):
                        self._seek_spin_v = 0.0; self.update(); return
                    fwd = (act_w == "media_seek_fwd")
                    self._seek_spin_v = max(-26.0, min(26.0, getattr(self, "_seek_spin_v", 0.0) * 0.72 + (-11.0 if fwd else 11.0)))
                    self.update()
                    step_s = int(cur_sl_w.get("seek_step", 5) or 5)
                    arg_p = f"{step_s}+" if fwd else f"{step_s}-"
                    usec = (step_s * 1000000) if fwd else -(step_s * 1000000)
                    def _do_seek(ap=arg_p, us=usec, tp=tgt_slot):
                        try:
                            env = _audio_env()
                            pref = tp
                            if not pref:
                                try:
                                    _cfg_m = json.load(open(PROFILES_FILE, encoding="utf-8"))
                                    pref = str(_cfg_m.get("media_target_player") or _cfg_m.get("media_player") or "").strip()
                                except Exception: pass
                            insts = []
                            try:
                                insts = [x.strip() for x in litio_daemon.subprocess.check_output(["playerctl", "-l"], env=env, stderr=litio_daemon.subprocess.DEVNULL, text=True).splitlines() if x.strip()]
                            except Exception: pass
                            pl = next((x for x in insts if pref and pref.lower() in x.lower()), "")
                            if not pl:
                                for x in insts:
                                    try:
                                        st = litio_daemon.subprocess.check_output(["playerctl", "-p", x, "status"], env=env, stderr=litio_daemon.subprocess.DEVNULL, text=True).strip()
                                        if st == "Playing": pl = x; break
                                    except Exception: pass
                            if not pl and insts: pl = insts[0]
                            if pl:
                                if _is_live_stream(pl): return
                                delta = float(step_s if fwd else -step_s)
                                cur_p = litio_daemon.subprocess.check_output(["playerctl", "-p", pl, "position"], env=env, stderr=litio_daemon.subprocess.DEVNULL, text=True).strip()
                                tgt_pos = f"{max(0.0, float(cur_p) + delta):.2f}"
                                litio_daemon.subprocess.Popen(["playerctl", "-p", pl, "position", tgt_pos], env=env, stdout=litio_daemon.subprocess.DEVNULL, stderr=litio_daemon.subprocess.DEVNULL)
                            else:
                                litio_daemon.subprocess.Popen(["playerctl", "position", ap], env=env, stdout=litio_daemon.subprocess.DEVNULL, stderr=litio_daemon.subprocess.DEVNULL)
                        except Exception: pass
                    threading.Thread(target=_do_seek, daemon=True).start(); return
                if act_w in ("fine_vol_up", "fine_vol_down", "XF86AudioRaiseVolume", "XF86AudioLowerVolume"):
                    import shutil
                    up_v = act_w in ("fine_vol_up", "XF86AudioRaiseVolume")
                    if shutil.which("wpctl"):
                        litio_daemon.subprocess.Popen(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "5%+" if up_v else "5%-", "-l", "1.5"], stdout=litio_daemon.subprocess.DEVNULL, stderr=litio_daemon.subprocess.DEVNULL, env=_audio_env())
                    else:
                        litio_daemon.execute_action(act_w, 3, True, show_osd=self.show_osd)
                else:
                    litio_daemon.execute_action(act_w, 3, True, show_osd=self.show_osd)
                if act_w in ("bri_up", "bri_down", "fine_vol_up", "fine_vol_down", "XF86AudioRaiseVolume", "XF86AudioLowerVolume"):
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
            is_m_live = (kind == "vol" and (val == 0 or (cur_it and cur_it.get("_muted"))))
            if is_m_live and cur_it and cur_it.get("mute_dim_gauge", True):
                mc = _parse_hex_rgba(cur_it.get("mute_gauge_color", "")) or QColor("#64748B")
                glow, edge, core, hi = QColor(mc.red(), mc.green(), mc.blue(), 75), QColor(mc.red()//2, mc.green()//2, mc.blue()//2, 235), mc, QColor(226, 232, 240, 120)
            else:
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
            if cur_sl.get("show_scale_ticks"):
                for tk in range(0, 360, 15):
                    tr_a = math.radians(tk - 90.0)
                    r_in, r_out = (128.0 if tk % 45 == 0 else 133.0), 160.0
                    p.setPen(QPen(QColor(255, 255, 255, 185 if tk % 45 == 0 else 105), 2.0 if tk % 45 == 0 else 1.1))
                    p.drawLine(QPointF(220.0 + math.cos(tr_a) * r_in, 220.0 + math.sin(tr_a) * r_in), QPointF(220.0 + math.cos(tr_a) * r_out, 220.0 + math.sin(tr_a) * r_out))
            if kind == "vol" and val > 100 and cur_sl.get("allow_overdrive", cur_sl.get("overdrive_enabled", True)):
                if is_m_live:
                    od_c = _parse_hex_rgba(cur_sl.get("mute_gauge_color", "")) or QColor("#64748B")
                    flick = 1.0
                else:
                    od_c = _parse_hex_rgba(cur_sl.get("overdrive_color", "")) or QColor("#FF1EAD")
                    flick = (0.78 + 0.22 * math.sin(time.monotonic() * 34.0)) if cur_sl.get("overdrive_sparkle", True) else 1.0
                od_pct = min(50.0, float(val) - 100.0)
                od_span = -int(round(od_pct * 3.3 * 16))
                for col_i, w_i in ((QColor(od_c.red(), od_c.green(), od_c.blue(), int(145 * flick)), 44), (od_c.darker(230), 33), (od_c, 24), (od_c.lighter(175), 7)):
                    p.setPen(QPen(col_i, w_i, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    p.drawArc(arc_r, int(round(st_deg * 16)), od_span)
                if (not is_m_live) and cur_sl.get("overdrive_sparkle", True):
                    t_now = time.monotonic()
                    tip_deg = st_deg - od_pct * 3.3
                    sp_c = _parse_hex_rgba(cur_sl.get("overdrive_sparkle_color", "")) or QColor(253, 242, 248)
                    for si in range(7):
                        ph = (t_now * 9.5 + si * 0.37) % 1.0
                        a_rad = math.radians(tip_deg + math.sin(t_now * 21.0 + si * 2.1) * 10.0)
                        r_sp = 145.0 + (ph - 0.5) * 34.0 + math.cos(si * 3.1 + t_now * 17.0) * 8.0
                        sx, sy = 220.0 + math.cos(a_rad) * r_sp, 220.0 - math.sin(a_rad) * r_sp
                        al = int(255 * (1.0 - ph))
                        p.setPen(Qt.PenStyle.NoPen)
                        p.setBrush(QColor(sp_c.red(), sp_c.green(), sp_c.blue(), al) if si % 2 == 0 else QColor(od_c.red(), od_c.green(), od_c.blue(), al))
                        sz = 3.6 * (1.0 - 0.55 * ph)
                        p.drawEllipse(QPointF(sx, sy), sz, sz)
        b_pos = []
        for i, item in enumerate(self.slots):
            rad = math.radians(i * (360.0 / len(self.slots)) - 90.0 + getattr(self, "_dial_deg", 0.0))
            bx, by = 220 + math.cos(rad) * 145, 220 + math.sin(rad) * 145; act = (i == self.hovered)
            rb = 50 if act else 45; b_pos.append((bx, by, rb, act, item))
            item_muted = bool(item.get("_muted"))
            if act:
                base_c = (_parse_hex_rgba(item.get("state_muted_fill", "")) if item_muted else None) or _parse_hex_rgba(item.get("hover_fill_color", "")) or _parse_hex_rgba(item.get("fill_color", "")) or QColor(th["bub_act"])
            else:
                base_c = _parse_hex_rgba(item.get("fill_color", "")) or QColor("#221C30")
            rg = QRadialGradient(QPointF(bx, by), rb)
            c_in, c_mid, c_out = QColor(base_c), QColor(base_c), QColor(base_c)
            has_custom_a = (base_c.alpha() < 255)
            a0 = int(base_c.alpha() * asc) if has_custom_a else int((244 if act else 226) * asc)
            c_in.setAlpha(a0); c_mid.setAlpha(int(a0 * 0.84)); c_out.setAlpha(int(a0 * 0.56))
            rg.setColorAt(0.0, c_in); rg.setColorAt(0.65, c_mid); rg.setColorAt(1.0, c_out)
            is_pinned_b = (item.get("action", "") == "orbit_pin" and getattr(self, "_pinned", False))
            if act or is_pinned_b:
                if item_muted:
                    sp_glow = _parse_hex_rgba(item.get("mute_gauge_color", "")) or QColor("#64748B")
                else:
                    sp_glow = _parse_hex_rgba(item.get("hover_glow_color", "")) or _special_bubble_glow(item.get("action", ""), getattr(self, "_gauge", None), item.get("glow_color", "")) or QColor(th["bub_act_pen"])
            else:
                sp_glow = None
            b_out_lv = (_parse_hex_rgba(item.get("state_muted_outline_color", "")) if item_muted else None) or (_parse_hex_rgba(item.get("state_hover_outline_color", "")) if act else None) or _parse_hex_rgba(item.get("outline_color", ""))
            if sp_glow:
                p.setBrush(Qt.BrushStyle.NoBrush)
                g_c = b_out_lv or sp_glow
                g_out, g_in = QColor(g_c), QColor(g_c)
                ga_s = g_c.alpha() / 255.0
                g_out.setAlpha(int(68 * ga_s)); g_in.setAlpha(int(142 * ga_s))
                p.setPen(QPen(g_out, 10.5)); p.drawEllipse(QPointF(bx, by), rb, rb)
                p.setPen(QPen(g_in, 5.5)); p.drawEllipse(QPointF(bx, by), rb, rb)
                p.setPen(QPen(g_c, 2.8))
            else:
                p.setPen(QPen(b_out_lv or (th["bub_act_pen"] if act else th["bub_pen"]), 2.8 if act else 1.8))
            p.setBrush(QBrush(rg))
            p.drawEllipse(QPointF(bx, by), rb, rb)
            is_ts_b = (item.get("plugin_id") == "track_skip" or item.get("action", "") == "sys_track_skip")
            if act and is_ts_b:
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
            cdisp_l = item.get("comp_center") or item.get("center_display", "")
            if cdisp_l in ("waveform", "both") or item.get("visual_style") == "waveform":
                _draw_audio_waveform(p, bx, by, rb, item)
            if act and not is_ts_b and item.get("action", "") != "sys_media" and (item.get("outline_scale_ticks") or item.get("comp_outline_scroll") not in (None, "", "none", "default") or item.get("comp_outline_thumb") not in (None, "", "none", "default")):
                _draw_outline_wheel_rings(p, bx, by, rb, item)
            if act and (item.get("visual_style") == "balance" or item.get("trigger_thumbwheel") in ("balance", "balance_lr")):
                _draw_balance_ring(p, bx, by, rb, item)
            if act and not is_ts_b and (item.get("plugin_id") == "media_seek" or item.get("action", "") == "sys_media"):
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
            st_ico, st_col, st_bdg = _resolve_bubble_state(item)
            if cdisp_l != "waveform":
                draw_orbit_icon(p, QRectF(bx - rb, by - rb, rb * 2, rb * 2), st_ico or item.get("icon", "vec:star"), ((_parse_hex_rgba(item.get("state_hover_icon_color", "")) if act else None) or _parse_hex_rgba(item.get("icon_color", "")) or st_col or (sp_glow if (is_pinned_b and not act) else (QColor("#FFFFFF") if act else th["lbl_act"]))), 23 if act else 21)
            _draw_bubble_badge(p, bx, by, rb, st_bdg)

        if not getattr(self, "show_labels", True): return
        lf = QFont("Sans", 9, QFont.Weight.Bold); lf.setItalic(True); p.setFont(lf)
        for bx, by, rb, act, item in b_pos:
            if item.get("plugin_id") == "media_target" or item.get("action") in ("media_target_cycle", "media_target_next", "media_target_prev"):
                _draw_media_target_ring(p, bx, by, rb, item)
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
    for fp in (os.path.join(_RT, "litio_orbit.vis"),):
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
                try: inst._write_vis_state()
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
        w._last_slot_arg = s_name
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
        vis_pins = [po for po in pinned_orbits if po.isVisible()]
        if vis_pins:
            try: vis_pins[-1]._write_vis_state()
            except Exception: pass
        else:
            try: os.remove(os.path.join(_RT, "litio_orbit.vis"))
            except Exception: pass
    def _poll_cmd():
        if os.path.exists(CMD_F):
            try:
                cmd = open(CMD_F, encoding="utf-8").read(8192).strip(); os.remove(CMD_F)
                if not cmd: return
                if not cmd.startswith("__SLOT__:") and (len(cmd) > 256 or ".." in cmd or "/" in cmd or "\\" in cmd or any(ord(c) < 32 for c in cmd)): return
                if cmd.startswith("__THUMB__:"):
                    d_tw = int(cmd.split(":", 1)[1])
                    for ow in ([w] + list(pinned_orbits)):
                        if ow.isVisible() and 0 <= ow.hovered < len(ow.slots):
                            it_h = ow.slots[ow.hovered]
                            nb = max(-1.0, min(1.0, round(float(it_h.get("_thumb_orb_val", it_h.get("_balance_val", 0.0))) + (0.14 if d_tw > 0 else -0.14), 2)))
                            it_h["_thumb_orb_val"] = nb; it_h["_balance_val"] = nb
                            ow.update()
                elif cmd.startswith("__SLOT__:"):
                    _, s_idx_s, s_json = cmd.split(":", 2)
                    s_idx_i = int(s_idx_s); s_obj = json.loads(s_json)
                    for ow in ([w] + list(pinned_orbits)):
                        if ow.isVisible() and 0 <= s_idx_i < len(ow.slots):
                            ow.slots[s_idx_i].clear(); ow.slots[s_idx_i].update(s_obj)
                            ow._refresh_gauge(); ow.update()
                elif cmd == "__RELOAD__":
                    cfg_r = json.load(open(PROFILES_FILE, encoding="utf-8")) if os.path.exists(PROFILES_FILE) else {}
                    for ow in ([w] + list(pinned_orbits)):
                        if not ow.isVisible(): continue
                        nsl, _, _ = get_active_orbit_slots(cfg_r, getattr(ow, "_last_slot_arg", ""))
                        if isinstance(nsl, list) and len(nsl) == len(ow.slots):
                            for i_s in range(len(ow.slots)): ow.slots[i_s].clear(); ow.slots[i_s].update(nsl[i_s])
                            ow._refresh_gauge(); ow.update()
                elif cmd == "__HIDE__": _hide_orbit()
                elif cmd == "__TRIGGER__": w.trigger_and_close(); _hide_orbit()
                elif cmd in ("__DIAL_NEXT__", "__DIAL_PREV__"):
                    go_right = (cmd == "__DIAL_NEXT__")
                    handled_tw = False
                    for ow in ([w] + list(pinned_orbits)):
                        if not ow.isVisible() or not (0 <= ow.hovered < len(ow.slots)): continue
                        h_it = ow.slots[ow.hovered]
                        tw_fn = h_it.get("thumbwheel_mode") if h_it.get("thumbwheel_mode") not in (None, "", "none") else h_it.get("trigger_thumbwheel", "")
                        if tw_fn in ("balance", "balance_lr"):
                            nb = max(-1.0, min(1.0, round(float(h_it.get("_balance_val", 0.0)) + (0.12 if go_right else -0.12), 2)))
                            if abs(nb) < 0.07: nb = 0.0
                            h_it["_balance_val"] = nb
                            ow.update()
                            ow._save_slot_to_disk(ow.hovered)
                            def _apply_bal(b_val=nb):
                                try:
                                    import shutil, re
                                    if shutil.which("pactl"):
                                        out = litio_daemon.subprocess.check_output(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], text=True, env=_audio_env(), stderr=litio_daemon.subprocess.DEVNULL)
                                        pcts = [int(x) for x in re.findall(r"(\d+)%", out)]
                                        base = max(pcts[:2]) if len(pcts) >= 2 else (pcts[0] if pcts else 60)
                                        l_v = max(0, int(round(base * min(1.0, 1.0 - b_val))))
                                        r_v = max(0, int(round(base * min(1.0, 1.0 + b_val))))
                                        litio_daemon.subprocess.Popen(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{l_v}%", f"{r_v}%"], env=_audio_env(), stdout=litio_daemon.subprocess.DEVNULL, stderr=litio_daemon.subprocess.DEVNULL)
                                except Exception: pass
                            threading.Thread(target=_apply_bal, daemon=True).start()
                            threading.Thread(target=lambda: haptic_mx4.play_haptic(0), daemon=True).start()
                            handled_tw = True; break
                        elif tw_fn == "seek":
                            act_s = "media_seek_fwd" if go_right else "media_seek_back"
                            ow._seek_spin_v = max(-42.0, min(42.0, getattr(ow, "_seek_spin_v", 0.0) + (-24.0 if go_right else 24.0)))
                            ow.update()
                            litio_daemon.execute_action(act_s, 3, True, show_osd=ow.show_osd)
                            threading.Thread(target=lambda: haptic_mx4.play_haptic(0), daemon=True).start()
                            handled_tw = True; break
                    if not handled_tw and w.isVisible() and not getattr(w, "_pinned", False):
                        st_a = 360.0 / max(1, len(w.slots))
                        w._dial_target += st_a if go_right else -st_a
                        threading.Thread(target=lambda: haptic_mx4.play_haptic(0), daemon=True).start()
                else: _open_for_slot(cmd)
            except Exception as ex: import traceback; traceback.print_exc(); sys.stderr.flush()
        for ow in ([w] + list(pinned_orbits)):
            if ow.isVisible() and any((s.get("comp_center") or s.get("center_display")) in ("waveform", "both") or s.get("comp_donut_hole") == "hole_waveform" for s in ow.slots):
                ow.update()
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
    t = QTimer(); t.timeout.connect(_poll_cmd); t.start(25)
    if "--daemon" not in sys.argv: _open_for_slot(slot_arg)
    try: sys.exit(app.exec())
    finally:
        for fp in (PID_FILE, os.path.join(_RT, "litio_orbit.vis")):
            try: os.remove(fp)
            except Exception: pass
