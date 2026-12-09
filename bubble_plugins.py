#!/usr/bin/env python3
import os, json, importlib.util

APP_DIR = os.path.dirname(os.path.abspath(__file__))
SYS_PLUGIN_DIR = os.path.join(APP_DIR, "plugins", "bubbles")
USER_PLUGIN_DIR = os.path.expanduser("~/.config/litio-optionless/plugins/bubbles")
DISABLED_FILE = os.path.expanduser("~/.config/litio-optionless/disabled_plugins.json")

def _load_disabled():
    try:
        with open(DISABLED_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    except Exception:
        return set()

def is_disabled(pid):
    return str(pid) in _load_disabled()

def set_disabled(pid, disabled=True):
    s = _load_disabled()
    if disabled: s.add(str(pid))
    else: s.discard(str(pid))
    os.makedirs(os.path.dirname(DISABLED_FILE), exist_ok=True)
    with open(DISABLED_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(s), f, indent=2)

def uninstall_plugin(pid):
    import shutil
    plg = get_plugin(pid)
    if not plg or plg.manifest.get("_source") != "user":
        return False
    shutil.rmtree(plg.plugin_dir, ignore_errors=True)
    reload_plugins()
    return True


def trigger_mx4_haptic(pattern="tick"):
    try:
        import haptic_mx4
        for fn_name in ("trigger_pattern", "pulse", "vibrate", "haptic_pulse"):
            if hasattr(haptic_mx4, fn_name):
                getattr(haptic_mx4, fn_name)(); return True
    except Exception:
        pass
    return False

def play_smooth_chime(preset="soft_bell"):
    def _synth():
        try:
            import math, struct, wave, tempfile, subprocess
            sr = 22050
            specs = {
                "soft_bell": [(523.25, 0.55, 0.45), (1046.5, 0.35, 0.25)],
                "crystal": [(659.25, 0.45, 0.40), (987.77, 0.45, 0.30), (1318.5, 0.30, 0.20)],
                "pulse": [(440.0, 0.22, 0.45), (587.33, 0.28, 0.45)],
                "zen": [(392.0, 0.75, 0.42), (587.33, 0.65, 0.22)],
            }
            tones = specs.get(preset, specs["soft_bell"])
            pulse_dur = max(t[1] for t in tones)
            gap_dur = 0.14
            pulses = 3
            total_dur = pulses * pulse_dur + (pulses - 1) * gap_dur
            n = int(sr * total_dur)
            buf = bytearray()
            for i in range(n):
                t_all = i / sr
                t = t_all % (pulse_dur + gap_dur)
                s = 0.0
                for freq, tdur, amp in tones:
                    if t <= tdur:
                        env = math.sin(math.pi * min(1.0, t / 0.02)) * math.exp(-3.8 * (t / tdur))
                        s += amp * env * math.sin(2.0 * math.pi * freq * t)
                v = max(-32767, min(32767, int(s * 32767)))
                buf.extend(struct.pack("<h", v))
            fd, path = tempfile.mkstemp(suffix=".wav", prefix="litio_chime_")
            os.close(fd)
            with wave.open(path, "wb") as wf:
                wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(bytes(buf))
            env_a = dict(os.environ); rdir = f"/run/user/{os.getuid()}"; env_a["XDG_RUNTIME_DIR"] = rdir
            
            subprocess.run(["pw-play" if __import__("shutil").which("pw-play") else "paplay", path], stderr=subprocess.DEVNULL, env=env_a)
            os.remove(path)
        except Exception:
            pass
    __import__("threading").Thread(target=_synth, daemon=True).start()

class BubblePlugin:
    plugin_id = ""
    name = "Unnamed Bubble"
    version = "1.0.0"
    author = "LiTiO"
    category = "Special"
    description = ""
    default_icon = "vec:star"
    default_label = "Bubble"
    actions = ()
    primary_action = ""
    wheel_spec = None
    has_thumbwheel = False
    gauge_kind = None
    default_glow = "#A855F7"
    tip = ""

    def __init__(self, manifest=None, plugin_dir=""):
        self.manifest = manifest or {}
        self.plugin_dir = plugin_dir
        for k in ("plugin_id", "name", "version", "author", "category", "description", "default_icon", "default_label", "primary_action", "default_glow", "tip"):
            if k in self.manifest:
                setattr(self, k, self.manifest[k])
        if "actions" in self.manifest:
            self.actions = tuple(self.manifest["actions"])
        if not self.primary_action and self.actions:
            self.primary_action = self.actions[0]

    @property
    def states(self): return self.manifest.get("states", {})
    @property
    def functions(self): return self.manifest.get("functions", [])
    @property
    def click_modes(self): return self.manifest.get("click_modes", [])
    def default_config(self):
        return {f["key"]: f["default"] for f in self.config_schema() if "key" in f and "default" in f}
    def trigger_options(self):
        opts = [
            {"value": "default", "label": "⚡ Standard-Aktion des Plugins"},
            {"value": "cycle_mode", "label": "🔄 Bubble-Modus durchschalten (Icon / Waveform / Balance)"},
        ]
        for m in self.click_modes:
            if not any(o["value"] == m["id"] for o in opts):
                opts.append({"value": m["id"], "label": m.get("label", m["id"])})
        for entry in self.context_menu({}):
            eid = entry.get("id")
            if eid and not any(o["value"] == eid for o in opts):
                opts.append({"value": eid, "label": entry.get("label", eid)})
        for fn in self.functions:
            fid = fn.get("id")
            if fid and not any(o["value"] == fid for o in opts):
                opts.append({"value": fid, "label": fn.get("label", fid)})
        return opts

    def trigger_schema(self):
        opts = self.trigger_options()
        none_opts = [{"value": "none", "label": "— Keine Aktion —"}] + opts
        tw_opts = [
            {"value": "default", "label": "🎡 Standard-Daumenrad des Plugins"},
            {"value": "balance_lr", "label": "⚖️ Audio-Balance (Links ↔ Rechts)"},
            {"value": "fine_vol", "label": "🔊 Lautstärke fein regeln"},
            {"value": "seek", "label": "⏩ Titel / Position spulen"},
            {"value": "cycle_mode", "label": "🔄 Bubble-Modus durchschalten"},
            {"value": "none", "label": "— Deaktiviert —"},
        ]
        return [
            {"key": "trigger_left", "type": "select", "label": "🖱️ Linksklick-Funktion", "options": opts, "default": "default"},
            {"key": "trigger_double", "type": "select", "label": "🖱️ Doppelklick-Funktion", "options": none_opts, "default": "none"},
            {"key": "trigger_middle", "type": "select", "label": "🖱️ Mittelklick-Funktion", "options": none_opts, "default": "cycle_mode"},
            {"key": "trigger_thumbwheel", "type": "select", "label": "🎡 Daumenrad-Funktion auf Bubble", "options": tw_opts, "default": "default"},
            {"key": "trigger_right", "type": "select", "label": "🖱️ Rechtsklick-Verhalten", "options": [
                {"value": "menu", "label": "Bubble-Kontextmenü öffnen (Konfig- / Testmodus)"},
                {"value": "action", "label": "Normale Funktion ausführen"}
            ], "default": "menu"},
            {"key": "trigger_right_fn", "type": "select", "label": "🖱️ Rechtsklick-Funktion (Normalmodus)", "options": none_opts, "default": "none"},
            {"key": "wheel_mode", "type": "select", "label": "🧲 Scrollrad-Modus (Bubble-weit)", "options": [
                {"value": "default", "label": "⚙️ Plugin-Standard"},
                {"value": "ratchet", "label": "🧲 Einrasten (Ratchet / Knob-Stufen)"},
                {"value": "freespin", "label": "🌀 Freilauf (Smooth / Free-Spin)"},
            ] + ([{"value": "threshold_detent", "label": "⚡ Freilauf mit Rast-Schwelle (z. B. >100%)"}] if getattr(self, "gauge_kind", "") else []), "default": "default"},
            {"key": "outline_scale_ticks", "type": "bool", "label": "📏 Skalenmarkierungen entlang der Bubble-Outline", "default": False},
        ] + ([{"key": "show_scale_ticks", "type": "bool", "label": "📐 Skalenmarkierungen entlang des Orbit-Gauges", "default": False}] if getattr(self, "gauge_kind", "") else []) + [
            {"key": "haptic_pattern", "type": "select", "label": "📳 MX Master 4 Haptik-Feedback", "options": [
                {"value": "default", "label": "Standard (Dezent)"},
                {"value": "none", "label": "Aus (Kein Haptik-Feedback)"},
                {"value": "tick", "label": "Feine Rast-Ticks (Outline)"},
                {"value": "countdown_pulse", "label": "Pulsierender Countdown"},
                {"value": "heartbeat", "label": "Heartbeat (Herzschlag)"},
                {"value": "alarm_pulse", "label": "Alarm / Abgelaufener Timer"}
            ], "default": "default"},
        ]

    def config_schema(self): return []
    def context_menu(self, slot_item): return list(self.manifest.get("context_menu", []))
    def get_center_overlay(self, slot_item, hovered=False, active_scroll=False):
        return None

    def get_gauge_layers(self, slot_item, hovered=False):
        return None

    def get_bubble_value_text(self, slot_item):
        return None

    def on_menu_action(self, menu_id, slot_item, context=None):
        for entry in self.manifest.get("context_menu", []):
            if entry.get("id") == menu_id and entry.get("cmd"):
                import subprocess, shlex
                subprocess.Popen(shlex.split(entry["cmd"]))
                return True
        return False
    def get_glow_color(self, act_s, gauge_state=None, slot_item=None): return self.default_glow
    def on_click(self, act_s, slot_item, context=None): return False
    def on_wheel(self, direction, act_s, slot_item, context=None): return False
    def get_state(self, slot_item):
        it = slot_item or {}
        sid = it.get("_preview_state") or next(iter(self.states), "")
        sd = self.states.get(sid, {})
        u_icos = it.get("state_icons") or {}
        u_cols = it.get("state_colors") or {}
        ico = u_icos.get(sid) or it.get("_custom_icon_override") or sd.get("icon") or it.get("icon", "")
        col = u_cols.get(sid) or sd.get("color", "")
        return {"state": sid, "label": sd.get("label", ""), "icon": ico, "color": col, "badge": sd.get("badge", "")}
    def on_thumbwheel(self, direction, act_s, slot_item, context=None): return False
    def poll_gauge(self, act_s, slot_item): return None

_REGISTRY = {}
_ACTION_MAP = {}
_LOADED = False


PRESETS_FILE = os.path.expanduser("~/.config/litio-optionless/bubble_presets.json")

def _load_presets():
    if not os.path.exists(PRESETS_FILE): return {}
    try: return json.load(open(PRESETS_FILE, encoding="utf-8"))
    except Exception: return {}

def _save_presets(data):
    os.makedirs(os.path.dirname(PRESETS_FILE), exist_ok=True)
    json.dump(data, open(PRESETS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def save_user_preset(name, base_plugin_id, cfg_dict, preset_id=None):
    data = _load_presets()
    pid = preset_id or f"preset_{int(__import__('time').time()*1000)}"
    clean = {k: v for k, v in (cfg_dict or {}).items() if not str(k).startswith("_")}
    data[pid] = {"preset_id": pid, "name": name.strip() or "Meine Bubble", "base_plugin_id": base_plugin_id, "config": clean}
    _save_presets(data); reload_plugins(); return pid

def delete_user_preset(preset_id):
    data = _load_presets()
    if preset_id in data:
        del data[preset_id]; _save_presets(data); reload_plugins(); return True
    return False


BUILTIN_ACTION_PROFILES = [
    {"plugin_id": "media_target", "name": "Medienziel & Player-Wahl", "category": "Audio & Medien", "default_icon": "vec:media", "default_label": "Medienziel", "primary_action": "media_target_cycle", "actions": ["media_target_cycle", "media_target_next", "media_target_prev"], "default_glow": "#06B6D4", "wheel_spec": {"up": "media_target_next", "down": "media_target_prev", "delay": 140, "ratchet": True, "debounce": 0.14}, "gauge_kind": "media_target",
     "states": {"auto": {"label": "Auto (Smart)", "icon": "vec:media", "color": "#06B6D4", "badge": "AUTO"}, "locked": {"label": "Fixiert", "icon": "vec:media", "color": "#22C55E", "badge": "LOCK"}},
     "click_modes": [{"id": "media_target_cycle", "label": "🎯 Nächsten Medien-Player wählen"}]},
    {"plugin_id": "mic_control", "name": "Mikrofon & Pegel", "category": "Audio & Medien", "default_icon": "vec:mic", "default_label": "Mikrofon", "primary_action": "mic_mute", "actions": ["mic_mute", "mic_vol_up", "mic_vol_down"], "default_glow": "#EC4899", "wheel_spec": {"up": "mic_vol_up", "down": "mic_vol_down", "delay": 60, "ratchet": False}, "gauge_kind": "mic",
     "states": {"active": {"label": "Aktiv", "icon": "vec:mic", "color": "#EC4899", "badge": "ON"}, "muted": {"label": "Stumm", "icon": "vec:mute", "color": "#EF4444", "badge": "MUTE"}},
     "click_modes": [{"id": "mic_mute", "label": "🎙️ Mikrofon Stummschalten"}, {"id": "sys_sound", "label": "🎚️ Eingangspegel öffnen"}]},
    {"plugin_id": "brightness_ctrl", "name": "Bildschirm-Helligkeit", "category": "Display & Optik", "default_icon": "vec:brightness", "default_label": "Helligkeit", "primary_action": "XF86MonBrightnessUp", "actions": ["XF86MonBrightnessUp", "XF86MonBrightnessDown", "bri_up", "bri_down", "sys_display"], "default_glow": "#FACC15", "wheel_spec": {"up": "bri_up", "down": "bri_down", "delay": 60, "ratchet": False}, "gauge_kind": "bri",
     "states": {"day": {"label": "Tag", "icon": "vec:sun", "color": "#FACC15", "badge": "85%"}, "night": {"label": "Nacht / Gedimmt", "icon": "vec:moon", "color": "#818CF8", "badge": "25%"}},
     "click_modes": [{"id": "sys_display", "label": "🖥️ Display-Einstellungen"}, {"id": "bri_up", "label": "☀️ Helligkeit +10%"}, {"id": "bri_down", "label": "🌙 Helligkeit -10%"}]},
    {"plugin_id": "track_skip_ctrl", "name": "Track Vor / Zurück", "category": "Audio & Medien", "default_icon": "vec:next", "default_label": "Track Skip", "primary_action": "sys_track_skip", "actions": ["sys_track_skip", "XF86AudioNext", "XF86AudioPrev"], "default_glow": "#38BDF8", "wheel_spec": {"up": "XF86AudioNext", "down": "XF86AudioPrev", "delay": 120, "ratchet": True, "debounce": 0.14}, "schema": [{"key": "skip_ring_color", "type": "color", "label": "⭕ Skip-Ring-Farbe (Outline)", "default": "#06B6D4"}, {"key": "skip_dot_color", "type": "color", "label": "🟢 LED-Punkt-Farbe (Indikator)", "default": "#22C55E"}],
     "states": {"ready": {"label": "Bereit", "icon": "vec:track_skip", "color": "#38BDF8", "badge": "SKIP"}},
     "click_modes": [{"id": "XF86AudioNext", "label": "⏭️ Nächster Titel"}, {"id": "XF86AudioPrev", "label": "⏮️ Vorheriger Titel"}]},
    {"plugin_id": "bluetooth_ctrl", "name": "Bluetooth & Geräte", "category": "Konnektivität", "default_icon": "vec:bluetooth", "default_label": "Bluetooth", "primary_action": "sys_bluetooth", "actions": ["sys_bluetooth"], "default_glow": "#3B82F6",
     "states": {"on": {"label": "Verbunden", "icon": "vec:bluetooth", "color": "#3B82F6", "badge": "BT"}, "off": {"label": "Aus", "icon": "vec:bluetooth", "color": "#64748B", "badge": "OFF"}},
     "click_modes": [{"id": "sys_bluetooth", "label": "📶 Bluetooth-Manager öffnen"}]},
    {"plugin_id": "network_ctrl", "name": "Netzwerk & WLAN", "category": "Konnektivität", "default_icon": "vec:network", "default_label": "Netzwerk", "primary_action": "sys_network", "actions": ["sys_network"], "default_glow": "#10B981",
     "states": {"online": {"label": "Verbunden", "icon": "vec:wifi", "color": "#10B981", "badge": "NET"}},
     "click_modes": [{"id": "sys_network", "label": "🌐 Netzwerkeinstellungen öffnen"}]},
    {"plugin_id": "power_ctrl", "name": "Energie & Leistungsprofil", "category": "System & Energie", "default_icon": "vec:bolt", "default_label": "Energie", "primary_action": "sys_power", "actions": ["sys_power", "power_profile_cycle", "power_profile_up", "power_profile_down"], "default_glow": "#22C55E", "wheel_spec": {"up": "power_profile_up", "down": "power_profile_down", "delay": 240, "ratchet": True}, "gauge_kind": "power",
     "states": {"balanced": {"label": "Ausbalanciert", "icon": "vec:bolt", "color": "#22C55E", "badge": "BAL"}, "performance": {"label": "Leistung", "icon": "vec:rocket", "color": "#F97316", "badge": "PERF"}, "saver": {"label": "Energiesparen", "icon": "vec:battery", "color": "#38BDF8", "badge": "ECO"}},
     "click_modes": [{"id": "power_profile_cycle", "label": "⚡ Energieprofil wechseln"}, {"id": "sys_power", "label": "🔋 Energieoptionen öffnen"}]},
    {"plugin_id": "system_ctrl", "name": "System & Einstellungen", "category": "System & Energie", "default_icon": "vec:settings", "default_label": "System", "primary_action": "sys_settings", "actions": ["sys_settings", "sys_updates"], "default_glow": "#A855F7",
     "states": {"normal": {"label": "System", "icon": "vec:settings", "color": "#A855F7", "badge": "SYS"}},
     "click_modes": [{"id": "sys_settings", "label": "⚙️ Systemeinstellungen"}, {"id": "sys_updates", "label": "🔄 System-Updates prüfen"}]}
]




BASE_ACTIONS = [
    {"value": "default", "label": "⚙️ Plugin-Standardaktion"},
    {"value": "sys_media", "label": "⏯️ Status-Icon: Play / Pause"},
    {"value": "XF86AudioMute", "label": "🔊 Status-Icon: Lautsprecher / Mute"},
    {"value": "mic_mute", "label": "🎙️ Status-Icon: Mikrofon / Mute"},
    {"value": "sys_power", "label": "🔋 Status-Icon: Akku / Energieprofil"},
    {"value": "sys_network", "label": "📶 Status-Icon: WLAN / Netzwerk"},
    {"value": "sys_bluetooth", "label": "🔵 Status-Icon: Bluetooth"},
    {"value": "pin_orbit", "label": "📌 Orbit anpinnen / lösen"},
    {"value": "copy", "label": "📋 Kopieren (Strg+C)"},
    {"value": "paste", "label": "📥 Einfügen (Strg+V)"},
    {"value": "cut", "label": "✂️ Ausschneiden (Strg+X)"},
    {"value": "ws_next", "label": "🖥️ Nächste Arbeitsfläche"},
    {"value": "win_overview", "label": "🪟 Fenster-Übersicht"},
    {"value": "open_terminal", "label": "⌨️ Terminal öffnen"},
    {"value": "open_files", "label": "📁 Ordner / Dateien öffnen"},
    {"value": "sys_updates", "label": "🔄 System-Updates prüfen"},
    {"value": "sys_settings", "label": "🛠️ Systemübersicht / Einstellungen"}
]

def unified_states_for(plugin):
    st = {}
    if plugin and plugin.states:
        for k, v in plugin.states.items():
            st[k] = dict(v)
    if st and not set(st.keys()).issubset({"normal", "hover", "muted", "overdrive"}):
        return st
    if "normal" not in st and "idle" not in st and "playing" not in st and "active" not in st:
        st["normal"] = {"label": "Normal", "icon": plugin.default_icon if plugin else "vec:star", "color": (plugin.default_glow if plugin else "") or "#A855F7"}
    if "hover" not in st:
        st["hover"] = {"label": "Hover", "icon": "", "color": "#C084FC"}
    return st

def state_fields_for(plugin, state_id):
    explicit = [f for f in (plugin.config_schema() if plugin else []) if f.get("state") == state_id]
    sdef = (unified_states_for(plugin)).get(state_id, {})
    is_base_st = state_id in ("normal", "idle", "playing", "active", "ready", "online", "on", "day", "balanced")
    out_key = "outline_color" if is_base_st else f"state_{state_id}_outline_color"
    ic_key = "icon_color" if is_base_st else f"state_{state_id}_icon_color"
    out_field = {"key": out_key, "type": "color", "state": state_id, "label": "Bubble-Outline", "default": ""}
    ic_field = {"key": ic_key, "type": "color", "state": state_id, "label": "Icon-Farbe", "default": sdef.get("color") or "#FFFFFF"}
    if explicit:
        extra = ([out_field] if not any(f.get("key") == out_key for f in explicit) else []) + ([ic_field] if not any(f.get("key") == ic_key for f in explicit) else [])
        return explicit + extra
    ust = unified_states_for(plugin)
    sdef = ust.get(state_id, {})
    def_col = sdef.get("color") or (plugin.default_glow if plugin else "") or "#A855F7"
    has_g = bool(getattr(plugin, "gauge_kind", ""))
    if state_id in ("normal", "idle", "playing", "active", "ready", "online", "on", "day", "balanced"):
        return ([{"key": "glow_color", "type": "color", "state": state_id, "label": "Gauge & Outline", "default": def_col}] if has_g else []) + [
            {"key": "fill_color", "type": "color", "state": state_id, "label": "Bubble-Fläche", "default": "#221C30"},
            out_field,
            ic_field,
        ]
    if state_id == "hover":
        return [
            {"key": "hover_glow_color", "type": "color", "state": "hover", "label": "Hover-Glow & Outline", "default": def_col},
            {"key": "hover_fill_color", "type": "color", "state": "hover", "label": "Hover-Fläche", "default": "#2E2244"},
            out_field,
            ic_field,
        ]
    return [
        {"key": f"state_{state_id}_color", "type": "color", "state": state_id, "label": "Zustand Gauge & Ring", "default": def_col},
        {"key": f"state_{state_id}_fill", "type": "color", "state": state_id, "label": "Zustand Fläche", "default": "#221C30"},
        out_field,
        ic_field,
    ]

def export_plugin_bundle(plugin_id):
    p = get_plugin(plugin_id)
    if not p: return "{}"
    bundle = {k: v for k, v in p.manifest.items() if not str(k).startswith("_")}
    py_path = os.path.join(p.plugin_dir, "plugin.py") if getattr(p, "plugin_dir", "") else ""
    if py_path and os.path.exists(py_path):
        bundle["python_code"] = open(py_path, encoding="utf-8").read()
    return json.dumps(bundle, ensure_ascii=False, indent=2)

def save_plugin_bundle(raw_json_text, fallback_id=None):
    txt = raw_json_text.strip()
    if txt.startswith("```"):
        txt = "\n".join(ln for ln in txt.splitlines() if not ln.strip().startswith("```")).strip()
    obj = json.loads(txt)
    if not isinstance(obj, dict): raise ValueError("JSON-Wurzel muss ein Objekt {...} sein.")
    pid = str(obj.get("plugin_id") or fallback_id or f"custom_{int(__import__('time').time())}").strip()
    obj["plugin_id"] = pid
    py_c = obj.pop("python_code", None)
    if py_c: compile(py_c, f"{pid}/plugin.py", "exec")
    pdir = os.path.join(USER_DIR, pid)
    os.makedirs(pdir, exist_ok=True)
    json.dump(obj, open(os.path.join(pdir, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if py_c:
        open(os.path.join(pdir, "plugin.py"), "w", encoding="utf-8").write(py_c)
    reload_plugins()
    return pid

def reload_plugins():
    global _REGISTRY, _ACTION_MAP, _LOADED
    _REGISTRY.clear()
    for bdef in BUILTIN_ACTION_PROFILES:
        if bdef["plugin_id"] not in _REGISTRY:
            bmf = dict(bdef, version="1.0.0", author="LiTiO", _source="builtin")
            bp_obj = BubblePlugin(bmf, os.path.join(os.path.dirname(os.path.abspath(__file__)), "plugins", "bubbles"))
            if bdef.get("wheel_spec"): bp_obj.wheel_spec = bdef["wheel_spec"]
            if bdef.get("gauge_kind"): bp_obj.gauge_kind = bdef["gauge_kind"]
            _REGISTRY[bdef["plugin_id"]] = bp_obj
    for pid, pinfo in _load_presets().items():
        base_p = _REGISTRY.get(pinfo.get("base_plugin_id", ""))
        pcfg = dict(pinfo.get("config", {}))
        mf = dict(base_p.manifest) if base_p else {}
        mf.update({"plugin_id": pid, "name": pinfo.get("name", pid), "category": "★ Eigene Bubble-Profile", "default_icon": pcfg.get("icon") or (base_p.default_icon if base_p else "vec:star"), "default_label": pcfg.get("label") or pinfo.get("name", pid), "primary_action": pcfg.get("action") or (base_p.primary_action if base_p else "sys_media"), "_source": "preset", "_base_plugin_id": pinfo.get("base_plugin_id", ""), "_preset_cfg": pcfg})
        up_obj = BubblePlugin(mf, USER_DIR)
        if base_p:
            up_obj.wheel_spec = base_p.wheel_spec; up_obj.gauge_kind = base_p.gauge_kind; up_obj.has_thumbwheel = base_p.has_thumbwheel
            up_obj.config_schema = base_p.config_schema; up_obj.context_menu = base_p.context_menu; up_obj.on_menu_action = base_p.on_menu_action
        _REGISTRY[pid] = up_obj
    _ACTION_MAP.clear()
    for base_dir, source in ((SYS_PLUGIN_DIR, "builtin"), (USER_PLUGIN_DIR, "user")):
        if not os.path.isdir(base_dir):
            continue
        for entry in sorted(os.listdir(base_dir)):
            pdir = os.path.join(base_dir, entry)
            mf_path = os.path.join(pdir, "manifest.json")
            py_path = os.path.join(pdir, "plugin.py")
            if not (os.path.isdir(pdir) and os.path.isfile(mf_path) and os.path.isfile(py_path)):
                continue
            try:
                manifest = json.load(open(mf_path, encoding="utf-8"))
                pid = manifest.get("plugin_id") or entry
                manifest["plugin_id"] = pid
                manifest["_source"] = source
                spec = importlib.util.spec_from_file_location(f"litio_bplug_{pid}", py_path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                cls = getattr(mod, "Plugin", BubblePlugin)
                inst = cls(manifest=manifest, plugin_dir=pdir)
                _REGISTRY[pid] = inst
                for act in inst.actions:
                    _ACTION_MAP[act] = inst
            except Exception as ex:
                print(f"[BubblePlugin] Fehler beim Laden von {entry}: {ex}")
    _LOADED = True
    return _REGISTRY

def ensure_loaded():
    if not _LOADED:
        reload_plugins()

def list_plugins():
    ensure_loaded()
    return list(_REGISTRY.values())

def get_plugin(plugin_id):
    ensure_loaded()
    return _REGISTRY.get(plugin_id)

def get_plugin_for_action(act):
    ensure_loaded()
    return _ACTION_MAP.get(act)

def get_wheel_classes():
    ensure_loaded()
    res = {}
    for pid, plg in _REGISTRY.items():
        if plg.wheel_spec:
            spec = dict(plg.wheel_spec)
            spec["actions"] = tuple(plg.actions)
            res[pid] = spec
    return res

_EPHEMERAL_VISUAL_KEYS = ("visual_style", "outline_scale_ticks", "comp_outline_scroll", "comp_outline_thumb", "comp_center", "outer_ring_wheel", "outer_ring_thumbwheel", "trigger_thumbwheel")

def to_orbit_slot(plugin_id, overrides=None):
    plg = get_plugin(plugin_id)
    if not plg:
        return None
    slot = {"icon": plg.default_icon, "label": plg.default_label, "action": plg.primary_action, "plugin_id": plg.plugin_id}
    for field in getattr(plg, "schema", []) or []:
        if "default" in field and field.get("key") and field["key"] not in _EPHEMERAL_VISUAL_KEYS:
            slot[field["key"]] = field["default"]
    if overrides:
        for k, v in overrides.items():
            if v is not None and k not in _EPHEMERAL_VISUAL_KEYS:
                slot[k] = v
    return slot
