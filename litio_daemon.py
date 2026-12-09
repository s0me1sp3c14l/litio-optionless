import math
import os, stat, tempfile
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
#!/usr/bin/env python3
import os, sys, re, json, signal, time, select, threading, subprocess, evdev
from pynput import mouse, keyboard

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import haptic_mx4, hover_haptic

CONFIG_DIR = os.path.expanduser("~/.config/litio-optionless")
PROFILES_FILE = os.path.join(CONFIG_DIR, "profiles.json")
KEY_SLOTS = {evdev.ecodes.KEY_F13: "gesture_click", evdev.ecodes.KEY_F14: "back", evdev.ecodes.KEY_F15: "forward", evdev.ecodes.KEY_F16: "middle_click", evdev.ecodes.KEY_F17: "thumb_up", evdev.ecodes.KEY_F18: "thumb_down", evdev.ecodes.KEY_F19: "mode_shift", evdev.ecodes.KEY_F20: "haptic_panel"}
HOLD_MAP = {"Control_L": keyboard.Key.ctrl_l, "Control_R": keyboard.Key.ctrl_r, "Shift_L": keyboard.Key.shift_l, "Shift_R": keyboard.Key.shift_r, "Alt_L": keyboard.Key.alt_l, "Alt_R": keyboard.Key.alt_r, "Super_L": keyboard.Key.cmd}
KB = keyboard.Controller()

def ensure_config():
    os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
    try: os.chmod(CONFIG_DIR, 0o700)
    except Exception: pass
    if not os.path.exists(PROFILES_FILE):
        json.dump({"language": "de", "volume_step": 3, "profiles": {"Global (Standard)": {"buttons": {}, "gestures": {}}}}, open(PROFILES_FILE, "w", encoding="utf-8"), indent=2)

_LAST_WM = ("", 0.0)
def active_wm_class():
    global _LAST_WM
    try:
        root_out = subprocess.check_output(["xprop", "-root", "_NET_ACTIVE_WINDOW"], stderr=subprocess.DEVNULL, timeout=0.4).decode()
        wid = next((tok for tok in root_out.split() if tok.startswith("0x") and tok != "0x0"), "")
        if not wid:
            wid = subprocess.check_output(["xdotool", "getactivewindow"], stderr=subprocess.DEVNULL, timeout=0.4).decode().strip()
        if wid:
            info = subprocess.check_output(["xprop", "-id", wid, "WM_CLASS", "_NET_WM_NAME", "WM_NAME"], stderr=subprocess.DEVNULL, timeout=0.4).decode("utf-8", "ignore").lower()
            if info.strip():
                _LAST_WM = (info, time.monotonic())
                return info
    except Exception:
        pass
    return _LAST_WM[0] if (time.monotonic() - _LAST_WM[1]) < 0.8 else ""

def send_combo(sc):
    if sc.lower() in ("xf86audioplay","sys_media","sys_track_skip","xf86audioprev","xf86audionext","media_seek_fwd","media_seek_back"):
        cmd = {"xf86audioplay":"play-pause","sys_media":"play-pause","sys_track_skip":"play-pause","xf86audioprev":"previous","xf86audionext":"next","media_seek_fwd":"position 5+","media_seek_back":"position 5-"}[sc.lower()]
        try:
            raw = subprocess.check_output(["playerctl", "-a", "-f", "{{playerInstance}} {{status}}"], stderr=subprocess.DEVNULL, timeout=0.35).decode("utf-8", "ignore").splitlines()
        except Exception:
            raw = []
        players = [(ln.rsplit(" ", 1)[0].strip(), ln.rsplit(" ", 1)[1].strip().lower()) for ln in raw if " " in ln]
        browsers = ("firefox", "chromium", "chrome", "brave", "vivaldi", "opera", "edge")
        dedicated = ("rhythmbox", "spotify", "vlc", "mpv", "strawberry", "clementine", "audacious", "elisa", "lollypop", "amberol")
        pref = ""
        try:
            _c = json.load(open(PROFILES_FILE, encoding="utf-8"))
            pref = str(_c.get("media_target_player") or _c.get("media_player") or "").lower()
        except Exception: pass
        target = next((p for p, _ in players if pref and pref in p.lower()), None)
        if not target:
            target = next((p for p, st in players if st == "playing" and not any(b in p.lower() for b in browsers)), None)
        if cmd.startswith("position "):
            chk_p = target or (players[0][0] if players else "")
            try:
                m_out = subprocess.check_output(["playerctl"] + (["-p", chk_p] if chk_p else []) + ["metadata", "--format", "{{mpris:length}}|{{xesam:url}}"], stderr=subprocess.DEVNULL, timeout=0.25).decode("utf-8", "ignore").strip()
                m_len, m_url = (m_out.split("|", 1) + [""])[:2]
                v_len = int(float(m_len)) if m_len.strip() else 0
                if v_len <= 0 or v_len >= 8000000000000000 or any(k in m_url.lower() for k in ("twitch.tv/", "/live", ".m3u8", "https://youtube.com", "https://kick.com")):
                    return
            except Exception:
                return
        if not target:
            target = next((p for p, st in players if st == "playing"), None)
        if not target:
            target = next((p for p, _ in players if any(d in p.lower() for d in dedicated)), None)
        if not target and players:
            target = players[0][0]
        subprocess.Popen(["playerctl", "-p", target, *cmd.split()] if target else ["playerctl", *cmd.split()]); return
    parts = [p.strip() for p in sc.split("+") if p.strip()]
    mod_map = {"ctrl": keyboard.Key.ctrl_l, "control_l": keyboard.Key.ctrl_l, "alt": keyboard.Key.alt_l, "alt_l": keyboard.Key.alt_l, "shift": keyboard.Key.shift_l, "super_l": keyboard.Key.cmd}
    sp_map = {"up": keyboard.Key.up, "down": keyboard.Key.down, "left": keyboard.Key.left, "right": keyboard.Key.right, "return": keyboard.Key.enter, "escape": keyboard.Key.esc, "tab": keyboard.Key.tab, "backspace": keyboard.Key.backspace, "delete": keyboard.Key.delete, "space": keyboard.Key.space, "plus": "+", "minus": "-", "percent": "%", "bracketleft": "[", "bracketright": "]", "xf86audioprev": keyboard.Key.media_previous, "xf86audionext": keyboard.Key.media_next, "xf86audioplay": keyboard.Key.media_play_pause}
    held = []
    for p in parts[:-1]:
        mk = mod_map.get(p.lower())
        if mk: KB.press(mk); held.append(mk)
    last = parts[-1] if parts else ""
    try:
        if last == "%" or last.lower() == "percent":
            KB.press(keyboard.Key.shift_l); time.sleep(0.012); KB.press("5"); time.sleep(0.012); KB.release("5"); time.sleep(0.012); KB.release(keyboard.Key.shift_l)
        else:
            key_obj = sp_map.get(last.lower()) or (getattr(keyboard.Key, last.lower()) if last.lower().startswith("f") and last[1:].isdigit() else (last if len(last) == 1 else None))
            if key_obj: KB.press(key_obj); time.sleep(0.01); KB.release(key_obj)
    finally:
        for mk in reversed(held):
            try: KB.release(mk)
            except Exception: pass
        try: KB.release(keyboard.Key.shift_l); KB.release(keyboard.Key.shift_r)
        except Exception: pass

_BRI_LOCK = threading.Lock()
_BRI_STATE = {"val": None, "ts": 0.0, "pending": 0, "busy": False, "osd": True}

def _read_sys_brightness():
    for dest, path in (("org.cinnamon.SettingsDaemon.Power", "/org/cinnamon/SettingsDaemon/Power"), ("org.gnome.SettingsDaemon.Power", "/org/gnome/SettingsDaemon/Power")):
        try:
            out = subprocess.check_output(["gdbus", "call", "--session", "--dest", dest, "--object-path", path, "--method", f"{dest}.Screen.GetPercentage"], stderr=subprocess.DEVNULL, timeout=0.3).decode()
            digits = "".join(ch for ch in out.split(" ", 1)[-1] if ch.isdigit())
            if digits: return max(0, min(100, int(digits)))
        except Exception: pass
    try:
        c = int(subprocess.check_output([(shutil.which("qdbus6") or shutil.which("qdbus-qt6") or "qdbus"), "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement/Actions/BrightnessControl", "brightness"], stderr=subprocess.DEVNULL, timeout=0.3))
        m = int(subprocess.check_output([(shutil.which("qdbus6") or shutil.which("qdbus-qt6") or "qdbus"), "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement/Actions/BrightnessControl", "brightnessMax"], stderr=subprocess.DEVNULL, timeout=0.3))
        if m > 0: return max(0, min(100, round(c * 100 / m)))
    except Exception: pass
    try:
        out = subprocess.check_output(["brightnessctl", "-m"], stderr=subprocess.DEVNULL, timeout=0.3).decode()
        return max(0, min(100, int(out.split(",")[3].rstrip("%"))))
    except Exception: return None

def _write_sys_brightness(pct, show_osd):
    for dest, path in (("org.cinnamon.SettingsDaemon.Power", "/org/cinnamon/SettingsDaemon/Power"), ("org.gnome.SettingsDaemon.Power", "/org/gnome/SettingsDaemon/Power")):
        if subprocess.call(["gdbus", "call", "--session", "--dest", dest, "--object-path", path, "--method", f"{dest}.Screen.SetPercentage", f"uint32 {pct}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
            if show_osd and "cinnamon" in dest:
                subprocess.Popen(["gdbus", "call", "--session", "--dest", "org.Cinnamon", "--object-path", "/org/Cinnamon", "--method", "org.Cinnamon.ShowOSD", f"{{'icon': <'display-brightness-symbolic'>, 'level': <int32 {pct}>}}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
    try:
        m = int(subprocess.check_output(["qdbus", "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement/Actions/BrightnessControl", "brightnessMax"], stderr=subprocess.DEVNULL, timeout=0.3))
        m_name = "setBrightness" if show_osd else "setBrightnessSilent"
        if subprocess.call([(shutil.which("qdbus6") or shutil.which("qdbus-qt6") or "qdbus"), "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement/Actions/BrightnessControl", m_name, str(round(m * pct / 100))], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0: return
    except Exception: pass
    subprocess.call(["brightnessctl", "set", f"{pct}%"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def _adjust_brightness_smooth(delta, show_osd):
    with _BRI_LOCK:
        _BRI_STATE["pending"] += delta; _BRI_STATE["osd"] = show_osd
        if _BRI_STATE["busy"]: return
        _BRI_STATE["busy"] = True
    def _worker():
        while True:
            time.sleep(0.032)
            with _BRI_LOCK:
                raw_d = _BRI_STATE["pending"]
                d = max(-8, min(8, raw_d))
                _BRI_STATE["pending"] = max(-16, min(16, raw_d - d))
                osd = _BRI_STATE["osd"]
                if d == 0: _BRI_STATE["busy"] = False; return
                now = time.monotonic()
                if _BRI_STATE["val"] is None or now - _BRI_STATE["ts"] > 1.2:
                    cur = _read_sys_brightness()
                    _BRI_STATE["val"] = cur if cur is not None else 50
                nxt = max(0, min(100, _BRI_STATE["val"] + d))
                _BRI_STATE["val"] = nxt; _BRI_STATE["ts"] = now
            _write_sys_brightness(nxt, osd)
    threading.Thread(target=_worker, daemon=True).start()

_OD_CACHE = {"max": 100, "ts": 0.0}
def _get_max_vol():
    now = time.monotonic()
    if now - _OD_CACHE["ts"] < 0.8: return _OD_CACHE["max"]
    mx = 100
    for sch, key in (("org.cinnamon.desktop.sound", "allow-amplified-volume"), ("org.gnome.desktop.sound", "allow-volume-above-100-percent")):
        try:
            out = subprocess.check_output(["gsettings", "get", sch, key], stderr=subprocess.DEVNULL, timeout=0.2).decode().strip().lower()
            if out == "true": mx = 150; break
            if out == "false": mx = 100; break
        except Exception: pass
    _OD_CACHE["max"], _OD_CACHE["ts"] = mx, now
    return mx

def _adjust_mic_smooth(delta, show_osd):
    try:
        out = subprocess.check_output(["pactl", "get-source-volume", "@DEFAULT_SOURCE@"], stderr=subprocess.DEVNULL, timeout=0.25).decode()
        cur = next((int(tok[:-1]) for tok in out.split() if tok.endswith("%") and tok[:-1].isdigit()), 50)
    except Exception: cur = 50
    nxt = max(0, min(100, cur + delta))
    subprocess.Popen(["pactl", "set-source-volume", "@DEFAULT_SOURCE@", f"{nxt}%"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if show_osd:
        subprocess.Popen(["gdbus", "call", "--session", "--dest", "org.Cinnamon", "--object-path", "/org/Cinnamon", "--method", "org.Cinnamon.ShowOSD", f"{{'icon': <'microphone-sensitivity-high-symbolic'>, 'level': <int32 {nxt}>}}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

_VOL_LOCK = threading.Lock()
_VOL_STATE = {"val": None, "ts": 0.0, "pending": 0, "busy": False, "osd": True}

def _read_sys_volume():
    try:
        if shutil.which("wpctl"):
            out = subprocess.check_output(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], stderr=subprocess.DEVNULL, timeout=0.3, env=_user_audio_env()).decode()
            for tok in out.split():
                try:
                    return max(0, min(_get_max_vol(), int(round(float(tok) * 100))))
                except ValueError:
                    pass
    except Exception: pass
    try:
        out = subprocess.check_output(["pactl", "get-sink-volume", "@DEFAULT_SINK@"], stderr=subprocess.DEVNULL, timeout=0.3).decode()
        for tok in out.split():
            if tok.endswith("%") and tok[:-1].isdigit():
                return max(0, min(_get_max_vol(), int(tok[:-1])))
    except Exception: pass
    return None

def _user_audio_env():
    env_w = dict(os.environ)
    uid = 1000
    try: uid = os.stat(PROFILES_FILE).st_uid
    except Exception: pass
    env_w["XDG_RUNTIME_DIR"] = f"/run/user/{uid}"
    return env_w

def _write_sys_volume(pct, show_osd):
    env_w = _user_audio_env()
    if shutil.which("wpctl"):
        subprocess.call(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{pct / 100.0:.2f}", "-l", "1.5"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env_w)
    else:
        subprocess.call(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{pct}%"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env_w)
    if show_osd:
        mx = _get_max_vol(); ov = min(100, round(pct * 100 / mx))
        subprocess.Popen(["gdbus", "call", "--session", "--dest", "org.Cinnamon", "--object-path", "/org/Cinnamon", "--method", "org.Cinnamon.ShowOSD", f"{{'icon': <'audio-volume-high'>, 'level': <int32 {ov}>}}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def _adjust_volume_smooth(delta, show_osd):
    with _VOL_LOCK:
        _VOL_STATE["pending"] += delta; _VOL_STATE["osd"] = show_osd
        if _VOL_STATE["busy"]: return
        _VOL_STATE["busy"] = True
    def _worker():
        while True:
            time.sleep(0.032)
            with _VOL_LOCK:
                raw_d = _VOL_STATE["pending"]
                d = max(-8, min(8, raw_d))
                _VOL_STATE["pending"] = max(-20, min(20, raw_d - d))
                osd = _VOL_STATE["osd"]
                if d == 0: _VOL_STATE["busy"] = False; return
                now = time.monotonic()
                if _VOL_STATE["val"] is None or now - _VOL_STATE["ts"] > 1.2:
                    cur = _read_sys_volume()
                    _VOL_STATE["val"] = cur if cur is not None else 50
                nxt = max(0, min(_get_max_vol(), _VOL_STATE["val"] + d))
                _VOL_STATE["val"] = nxt; _VOL_STATE["ts"] = now
            _write_sys_volume(nxt, osd)
    threading.Thread(target=_worker, daemon=True).start()

def execute_action(sc, step=3, pressed=True, show_osd=True, slot="", dev_name="", prof_name=""):
    if not sc or sc in ("none", "gesture_mode"): return
    if sc == "smartshift_toggle" and pressed:
        haptic_mx4.queue_smartshift_cmd("toggle"); return
    if sc == "orbit_ring":

        pid_f, cmd_f, vis_f = os.path.join(_RT, "litio_orbit.pid"), os.path.join(_RT, "litio_orbit.cmd"), os.path.join(_RT, "litio_orbit.vis")
        alive = False
        if os.path.exists(pid_f):
            try: os.kill(int(open(pid_f).read().strip()), 0); alive = True
            except Exception: pass
        if not alive:
            subprocess.Popen([sys.executable, "-O", os.path.join(os.path.dirname(os.path.abspath(__file__)), "orbit_ring.py"), "--daemon"], close_fds=True, stderr=open(os.path.join(_RT, "litio_orbit.log"), "w"))
        if pressed:
            prev_slot = open(vis_f).read().strip().partition("@")[0] if os.path.exists(vis_f) else ""
            tok = f"{slot or 'default'}|{dev_name}" if dev_name else (slot or "default")
            if os.path.exists(vis_f) and prev_slot == tok:
                open(cmd_f, "w").write("__HIDE__"); return
            open(cmd_f, "w").write(tok)
        return
    if sc in HOLD_MAP:
        KB.press(HOLD_MAP[sc]) if pressed else KB.release(HOLD_MAP[sc]); return
    if not pressed: return
    os.environ["LITIO_OSD"] = "1" if show_osd else "0"
    if sc in ("XF86AudioRaiseVolume", "XF86AudioLowerVolume", "XF86AudioMute", "XF86MonBrightnessUp", "XF86MonBrightnessDown"):
        subprocess.Popen(["xdotool", "key", "--clearmodifiers", sc]) if re.fullmatch(r"[A-Za-z0-9_+.-]{1,64}", sc) else None
    elif sc in ("bri_up", "bri_down"):
        _adjust_brightness_smooth(4 if sc == "bri_up" else -4, show_osd)
    elif sc in ("fine_vol_up", "fine_vol_down"):
        _adjust_volume_smooth(4 if sc == "fine_vol_up" else -4, show_osd)
    elif sc in ("sys_updates", "sys_display", "sys_network", "sys_bluetooth", "sys_sound", "sys_power", "sys_settings", "sys_terminal"):
        if sc == "sys_terminal": subprocess.Popen(["bash", "-c", "for t in x-terminal-emulator gnome-terminal konsole xfce4-terminal tilix kitty alacritty xterm; do command -v $t >/dev/null && exec $t; done"]); return
        de = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
        cmds = {
            "sys_updates":   ["mintupdate", "gnome-software --mode=updates", "plasma-discover --mode update", "pamac-manager --updates", "gpk-update-viewer"],
            "sys_display":   (["systemsettings kcm_kscreen", "kcmshell6 kcm_kscreen", "kcmshell5 kcm_kscreen"] if "kde" in de or "plasma" in de else ["gnome-control-center display"] if "gnome" in de else ["xfce4-display-settings"] if "xfce" in de else ["mate-display-properties"] if "mate" in de else []) + ["cinnamon-settings display", "gnome-control-center display", "systemsettings kcm_kscreen", "xfce4-display-settings", "arandr"],
            "sys_network":   (["systemsettings kcm_networkmanagement", "kcmshell6 kcm_networkmanagement"] if "kde" in de or "plasma" in de else ["gnome-control-center network"] if "gnome" in de else []) + ["cinnamon-settings network", "gnome-control-center network", "systemsettings kcm_networkmanagement", "nm-connection-editor"],
            "sys_bluetooth": (["systemsettings kcm_bluetooth", "kcmshell6 kcm_bluetooth"] if "kde" in de or "plasma" in de else ["gnome-control-center bluetooth"] if "gnome" in de else []) + ["blueman-manager", "cinnamon-settings bluetooth", "gnome-control-center bluetooth", "systemsettings kcm_bluetooth"],
            "sys_sound":     (["systemsettings kcm_pulseaudio", "kcmshell6 kcm_pulseaudio"] if "kde" in de or "plasma" in de else ["gnome-control-center sound"] if "gnome" in de else []) + ["cinnamon-settings sound", "pavucontrol", "gnome-control-center sound", "systemsettings kcm_pulseaudio"],
            "sys_power":     (["systemsettings kcm_powerdevilprofilesconfig", "kcmshell6 kcm_powerdevilprofilesconfig"] if "kde" in de or "plasma" in de else ["gnome-control-center power"] if "gnome" in de else ["xfce4-power-manager-settings"] if "xfce" in de else ["mate-power-preferences"] if "mate" in de else []) + ["cinnamon-settings power", "gnome-control-center power", "xfce4-power-manager-settings"],
            "sys_settings":  (["systemsettings"] if "kde" in de or "plasma" in de else ["gnome-control-center"] if "gnome" in de else ["xfce4-settings-manager"] if "xfce" in de else ["mate-control-center"] if "mate" in de else []) + ["cinnamon-settings", "gnome-control-center", "systemsettings", "xfce4-settings-manager"],
        }[sc]
        subprocess.Popen(["bash", "-c", " || ".join(cmds)])
    elif sc in ("media_target_cycle", "media_target_next", "media_target_prev"):
        step = -1 if sc == "media_target_prev" else 1
        try: raw = subprocess.check_output(["playerctl", "-l"], stderr=subprocess.DEVNULL, timeout=0.35).decode("utf-8", "ignore").splitlines()
        except Exception: raw = []
        choices = [""] + [x.strip() for x in raw if x.strip()]
        cfg = {}
        try: cfg = json.load(open(PROFILES_FILE, encoding="utf-8"))
        except Exception: pass
        cur = str(cfg.get("media_target_player") or "").strip()
        cur_i = next((i for i, c in enumerate(choices) if c == cur or (cur and c and cur.lower() in c.lower())), 0)
        nxt = choices[(cur_i + step) % len(choices)]
        cfg["media_target_player"] = nxt
        tmp_f = PROFILES_FILE + ".tmp"
        with open(tmp_f, "w", encoding="utf-8") as f: json.dump(cfg, f, indent=2, ensure_ascii=False)
        os.replace(tmp_f, PROFILES_FILE)
        if show_osd:
            lbl = "Auto (Smart)" if not nxt else nxt.split(".")[0].capitalize()
            subprocess.Popen(["notify-send", "-t", "1200", "-h", "string:x-canonical-private-synchronous:litio-mtarget", "🎯 Medienziel", lbl])
    elif sc in ("power_profile_cycle", "power_profile_up", "power_profile_down"):
        mode = "up" if sc == "power_profile_up" else ("down" if sc == "power_profile_down" else "cycle")
        def _do_pwr(m=mode, osd=show_osd):
            import shutil
            if shutil.which("powerprofilesctl"):
                lst = subprocess.check_output(["powerprofilesctl", "list"], text=True, stderr=subprocess.DEVNULL)
                avail = [x for x in ("power-saver", "balanced", "performance") if f"{x}:" in lst] or ["power-saver", "balanced"]
                cur = subprocess.check_output(["powerprofilesctl", "get"], text=True, stderr=subprocess.DEVNULL).strip()
                idx = avail.index(cur) if cur in avail else 0
                nxt = avail[min(len(avail)-1, idx+1)] if m == "up" else (avail[max(0, idx-1)] if m == "down" else avail[(idx+1) % len(avail)])
                if nxt != cur: subprocess.run(["powerprofilesctl", "set", nxt], stderr=subprocess.DEVNULL)
            elif shutil.which("system76-power"):
                avail = ["battery", "balanced", "performance"]
                out = subprocess.check_output(["system76-power", "profile"], text=True, stderr=subprocess.DEVNULL).lower()
                cur = next((x for x in avail if x in out), "balanced"); idx = avail.index(cur)
                nxt = avail[min(2, idx+1)] if m == "up" else (avail[max(0, idx-1)] if m == "down" else avail[(idx+1) % 3])
                if nxt != cur: subprocess.run(["system76-power", "profile", nxt], stderr=subprocess.DEVNULL)
            else: return
            if osd: subprocess.Popen(["notify-send", "-t", "1400", "-h", "string:x-canonical-private-synchronous:litio-pwr", "Power Profile", nxt])
        threading.Thread(target=_do_pwr, daemon=True).start()
    elif sc == "mic_mute":
        subprocess.Popen(["bash", "-c", "pactl set-source-mute @DEFAULT_SOURCE@ toggle; m=$(pactl get-source-mute @DEFAULT_SOURCE@ | awk '{print $2}'); [ \"$m\" = yes ] && ic=microphone-sensitivity-muted-symbolic || ic=microphone-sensitivity-high-symbolic; true && [ \"$LITIO_OSD\" != \"0\" ] && gdbus call --session --dest org.Cinnamon --object-path /org/Cinnamon --method org.Cinnamon.ShowOSD \"{'icon': <'$ic'>}\" >/dev/null 2>&1 || notify-send -t 1200 -i $ic -h string:x-canonical-private-synchronous:litio-mic 'Microphone' \"$m\""])
    elif sc in ("mic_vol_up", "mic_vol_down"):
        _adjust_mic_smooth(4 if sc == "mic_vol_up" else -4, show_osd)
    elif sc == "system_lock": subprocess.Popen(["loginctl", "lock-session"])
    elif sc == "system_suspend": subprocess.Popen(["systemctl", "suspend"])
    elif sc in ("%", "percent"): subprocess.Popen(["xdotool", "key", "--clearmodifiers", "percent"])
    elif sc in ("hscroll_left", "hscroll_right"): return
    elif sc in ("hscroll_left", "hscroll_right"): pass
    else: send_combo(sc)

class LitioDaemon:
    def __init__(self):
        ensure_config(); self.m_ctrl = mouse.Controller(); self.gest_starts, self.last_tap, self.gest_fired, self.slot_sc, self.last_prof = {}, {}, {}, {}, None
    def get_profile(self, dev_name=""):
        cfg = json.load(open(PROFILES_FILE, encoding="utf-8")); wm = active_wm_class()
        profs = cfg.get("profiles", {})
        if dev_name:
            dl = dev_name.lower(); dp = cfg.get("device_profiles", {}); au = cfg.get("active_device_uid", "")
            if au and au in dp and (au.split("|")[0].lower() in dl or dl in au.split("|")[0].lower()):
                profs = dp[au]
            else:
                matched_dev = False
                for uid, dprofs in dp.items():
                    m_base = uid.split("|")[0].lower()
                    if m_base in dl or dl in m_base: profs = dprofs; matched_dev = True; break
                if not matched_dev: profs = {"Global (Standard)": {"wm_classes": [], "buttons": {}, "gestures": {}}}
        gl = profs.get("Global (Standard)", {})
        if ("orbit_ring" in wm or "litio" in wm) and self.last_prof and self.last_prof in profs:
            return cfg, profs[self.last_prof], gl
        for name, pd in profs.items():
            wmcs = [c.lower() for c in pd.get("wm_classes", []) if c] or [name.lower()]
            if name != "Global (Standard)" and any(c in wm for c in wmcs):
                self.last_prof = name; return cfg, pd, gl
        self.last_prof = None; return cfg, gl, gl
    def route_wheel_intent(self, code, val):
        vis_f = os.path.join(_RT, "litio_orbit.vis")
        if not os.path.exists(vis_f): return
        parts_v = open(vis_f).read().strip().split("@")
        v_pos = parts_v[1] if len(parts_v) > 1 else ""
        v_hold = parts_v[2] if len(parts_v) > 2 else ""
        if v_hold not in HOLD_MAP: return
        on_donut = False
        if "," in v_pos:
            try:
                ox, oy = (int(v) for v in v_pos.split(",", 1))
                mx, my = self.m_ctrl.position
                on_donut = (92 <= math.hypot(mx - (ox + 220), my - (oy + 220)) <= 212)
            except Exception: pass
        if on_donut: return
        hk = HOLD_MAP[v_hold]
        now = time.monotonic()
        if code == 12:
            if getattr(self, "_w_intent", "") != "hscroll":
                KB.release(hk); self._w_intent = "hscroll"
            self._rehold_until = now + 0.36
            if not getattr(self, "_rehold_th", False):
                self._rehold_th = True
                def _repress(k=hk, vf=vis_f):
                    while time.monotonic() < getattr(self, "_rehold_until", 0.0):
                        time.sleep(0.025)
                    if os.path.exists(vf) and getattr(self, "_w_intent", "") == "hscroll":
                        KB.press(k); self._w_intent = "vzoom"
                    self._rehold_th = False
                threading.Thread(target=_repress, daemon=True).start()
        elif code in (8, 11) and getattr(self, "_w_intent", "") == "hscroll":
            KB.press(hk); self._w_intent = "vzoom"; self._rehold_until = 0.0
    def handle_slot(self, slot, pressed, dev_name=""):
        vis_f, cmd_f = os.path.join(_RT, "litio_orbit.vis"), os.path.join(_RT, "litio_orbit.cmd")
        if os.path.exists(vis_f):
            parts_v = open(vis_f).read().strip().split("@")
            v_main = parts_v[0]
            v_pos = parts_v[1] if len(parts_v) > 1 else ""
            v_hold = parts_v[2] if len(parts_v) > 2 else ""
            if slot in ("thumb_up", "thumb_down"):
                on_donut = False
                if "," in v_pos:
                    try:
                        ox, oy = (int(v) for v in v_pos.split(",", 1))
                        mx, my = self.m_ctrl.position
                        on_donut = (92 <= math.hypot(mx - (ox + 220), my - (oy + 220)) <= 212)
                    except Exception: pass
                if on_donut:
                    if pressed: open(cmd_f, "w").write("__DIAL_NEXT__" if slot == "thumb_down" else "__DIAL_PREV__")
                    return

            vis_slot = v_main.split("|")[0]
            if pressed and slot != vis_slot and not slot.startswith("thumb_"):
                open(cmd_f, "w").write("__HIDE__")
                try: os.remove(vis_f)
                except Exception: pass
                time.sleep(0.035)
        cfg, pd, gl = self.get_profile(dev_name)
        p_b = pd.get("buttons", {}).get(slot, "")
        eff_sc = p_b if p_b not in ("", None, "none") else gl.get("buttons", {}).get(slot, "")
        if pressed: sc = eff_sc; self.slot_sc[slot] = sc
        else: sc = self.slot_sc.pop(slot, eff_sc)
        if sc == "gesture_mode":
            gcfg = (pd.get("gestures", {}).get(slot) if pd.get("gestures", {}).get(slot) else None) or gl.get("gestures", {}).get(slot) or {}
            if pressed:
                self.gest_starts[slot] = self.m_ctrl.position; self.gest_fired[slot] = False
                def _track(s=slot, gc=gcfg, st=cfg.get("volume_step", 3)):
                    cont = {"XF86MonBrightnessUp", "XF86MonBrightnessDown", "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "fine_vol_up", "fine_vol_down", "hscroll_left", "hscroll_right"}
                    while s in self.gest_starts:
                        time.sleep(0.028)
                        if s not in self.gest_starts: break
                        sx, sy = self.gest_starts[s]; ex, ey = self.m_ctrl.position; dx, dy = ex - sx, ey - sy
                        if abs(dx) >= 36 or abs(dy) >= 36:
                            dr = ("right" if dx > 0 else "left") if abs(dx) > abs(dy) else ("down" if dy > 0 else "up")
                            act = gc.get(dr, "")
                            if act in cont: self.gest_fired[s] = True; execute_action(act, st, True); self.gest_starts[s] = (ex, ey)
                            elif abs(dx) >= 48 or abs(dy) >= 48: self.gest_fired[s] = True; execute_action(act, st, True); break
                threading.Thread(target=_track, daemon=True).start()
            else:
                self.gest_starts.pop(slot, None); now = time.monotonic()
                if not self.gest_fired.pop(slot, False) and gcfg.get("click") and now - self.last_tap.get(slot + "_clk", 0.0) >= 0.35:
                    self.last_tap[slot + "_clk"] = now; execute_action(gcfg.get("click", ""), cfg.get("volume_step", 3), True)
        else:
            if pressed and sc not in HOLD_MAP:
                now = time.monotonic()
                if not slot.startswith("thumb_") and now - self.last_tap.get(slot, 0.0) < (0.48 if eff_sc == "orbit_ring" else 0.35): return
                self.last_tap[slot] = now
            eff_sc = ("fine_vol_up" if sc == "XF86AudioRaiseVolume" else ("fine_vol_down" if sc == "XF86AudioLowerVolume" else sc)) if slot.startswith("thumb_") else sc
            execute_action(eff_sc, cfg.get("volume_step", 3), pressed, slot=slot, dev_name=dev_name, prof_name=self.last_prof or "Global (Standard)")

def run():
    d = LitioDaemon(); haptic_mx4.start_mx4_bridge(lambda sl, pr: d.handle_slot(sl, pr, "MX Master 4")); hover_haptic.start_hover_bridge(d.get_profile); known = {}; hw_acc = 0; last_f_thumb = 0.0
    while True:
        for p in list(known.keys()):
            if not os.path.exists(p): known.pop(p, None)
        for p in evdev.list_devices():
            if p not in known:
                try:
                    dev = evdev.InputDevice(p)
                    if any(k in dev.name.lower() for k in ("logiops", "virtual", "mx master", "usb receiver mouse", "consumer control")): known[p] = dev
                except Exception: pass
        if not known: time.sleep(1.0); continue
        try:
            r, _, _ = select.select(list(known.values()), [], [], 1.0)
            for dev in r:
                try:
                    for ev in dev.read():
                        if ev.type == evdev.ecodes.EV_KEY and ev.code in KEY_SLOTS and ev.value in (0, 1):
                            if ev.code in (evdev.ecodes.KEY_F17, evdev.ecodes.KEY_F18): last_f_thumb = time.monotonic(); hw_acc = 0
                            d.handle_slot(KEY_SLOTS[ev.code], ev.value == 1, "" if "logiops" in dev.name.lower() else dev.name)
                        elif ev.type == evdev.ecodes.EV_REL and ev.code in (8, 11, 12) and ev.value != 0:
                            d.route_wheel_intent(ev.code, ev.value)
                            if ev.code == 12:
                                if time.monotonic() - last_f_thumb < 0.5: hw_acc = 0; continue
                                if (hw_acc > 0 and ev.value < 0) or (hw_acc < 0 and ev.value > 0): hw_acc = 0
                                hw_acc += ev.value
                                if abs(hw_acc) >= 120:
                                    d.handle_slot("thumb_up" if hw_acc < 0 else "thumb_down", True)
                                    hw_acc = 0
                except OSError: known.pop(dev.path, None)
        except Exception: known.clear(); time.sleep(0.5)

def _watch_suspend(lock_fh):
    prev_diff = time.time() - time.monotonic()
    while True:
        time.sleep(2.0)
        cur_diff = time.time() - time.monotonic()
        if abs(cur_diff - prev_diff) > 4.0:
            print("System-Resume erkannt -> Daemon wird in 2.5s frisch neu gestartet...", flush=True)
            time.sleep(2.5)
            try: lock_fh.close()
            except Exception: pass
            os.execv(sys.executable, [sys.executable, "-u"] + sys.argv)
        prev_diff = cur_diff

if __name__ == "__main__":
    import fcntl; _lk = open(os.path.join(_RT, "litio_daemon.lock"), "w")
    try: fcntl.flock(_lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: sys.exit(0)
    threading.Thread(target=_watch_suspend, args=(_lk,), daemon=True).start()
    run()
