#!/usr/bin/env python3
import os, sys, re, json, signal, time, select, threading, subprocess, evdev
from pynput import mouse, keyboard

sys.path.insert(0, "/opt/ai-workspace/litio-optionless")
import haptic_mx4, hover_haptic

CONFIG_DIR = os.path.expanduser("~/.config/litio-optionless")
PROFILES_FILE = os.path.join(CONFIG_DIR, "profiles.json")
KEY_SLOTS = {evdev.ecodes.KEY_F13: "gesture_click", evdev.ecodes.KEY_F14: "back", evdev.ecodes.KEY_F15: "forward", evdev.ecodes.KEY_F16: "middle_click", evdev.ecodes.KEY_F17: "thumb_up", evdev.ecodes.KEY_F18: "thumb_down", evdev.ecodes.KEY_F19: "mode_shift", evdev.ecodes.KEY_F20: "haptic_panel"}
HOLD_MAP = {"Control_L": keyboard.Key.ctrl_l, "Control_R": keyboard.Key.ctrl_r, "Shift_L": keyboard.Key.shift_l, "Shift_R": keyboard.Key.shift_r, "Alt_L": keyboard.Key.alt_l, "Alt_R": keyboard.Key.alt_r, "Super_L": keyboard.Key.cmd}
KB = keyboard.Controller()

def ensure_config():
    os.makedirs(CONFIG_DIR, exist_ok=True)
    if not os.path.exists(PROFILES_FILE):
        json.dump({"language": "de", "volume_step": 3, "profiles": {"Global (Standard)": {"buttons": {}, "gestures": {}}}}, open(PROFILES_FILE, "w", encoding="utf-8"), indent=2)

def active_wm_class():
    try:
        wid = subprocess.check_output(["xdotool", "getactivewindow"], stderr=subprocess.DEVNULL).decode().strip()
        return subprocess.check_output(["xprop", "-id", wid, "WM_CLASS"], stderr=subprocess.DEVNULL).decode().lower()
    except Exception: return ""

def send_combo(sc):
    if sc.lower() in ("xf86audioplay","xf86audioprev","xf86audionext"):
        cmd = {"xf86audioplay":"play-pause","xf86audioprev":"previous","xf86audionext":"next"}[sc.lower()]
        pls = subprocess.getoutput("playerctl -l 2>/dev/null").splitlines()
        wm = active_wm_class()
        keys = ["firefox", "chromium", "chrome", "brave", "vivaldi", "spotify", "rhythmbox", "vlc", "mpv"]
        fg = next((k for k in keys if k in wm), None)
        target = next((x for x in pls if fg and fg in x.lower()), None) if fg else None
        if not target: target = next((x for x in pls if "rhythmbox" in x.lower()), None)
        subprocess.Popen(["playerctl", "-p", target, cmd] if target else ["playerctl", cmd]); return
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

def execute_action(sc, step=3, pressed=True):
    if not sc or sc in ("none", "gesture_mode"): return
    if sc == "smartshift_toggle" and pressed:
        haptic_mx4.toggle_smartshift(); return
    if sc == "orbit_ring":
        pid_f = "/tmp/litio_orbit.pid"
        if pressed:
            if os.path.exists(pid_f):
                try: os.kill(int(open(pid_f).read().strip()), signal.SIGTERM); return
                except Exception: os.remove(pid_f)
            execute_action._orb_t0 = time.monotonic()
            subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "orbit_ring.py")], stderr=open("/tmp/litio_orbit.log", "w"))
        elif os.path.exists(pid_f) and time.monotonic() - getattr(execute_action, "_orb_t0", 0.0) >= 0.25:
            try: os.kill(int(open(pid_f).read().strip()), signal.SIGUSR1)
            except Exception: pass
        return
    if sc in HOLD_MAP:
        KB.press(HOLD_MAP[sc]) if pressed else KB.release(HOLD_MAP[sc]); return
    if not pressed: return
    if sc in ("XF86AudioRaiseVolume", "XF86AudioLowerVolume", "XF86AudioMute", "XF86MonBrightnessUp", "XF86MonBrightnessDown"):
        subprocess.Popen(["xdotool", "key", "--clearmodifiers", sc])
    elif sc in ("fine_vol_up", "fine_vol_down"):
        step_s = "+2%" if sc == "fine_vol_up" else "-2%"
        subprocess.Popen(["bash", "-c", f"pactl set-sink-volume @DEFAULT_SINK@ {step_s}; v=$(pactl get-sink-volume @DEFAULT_SINK@ | grep -oE '[0-9]+%' | head -n1 | tr -d '%'); [ $v -gt 150 ] && pactl set-sink-volume @DEFAULT_SINK@ 150% && v=150; ov=$((v*100/150)); gdbus call --session --dest org.Cinnamon --object-path /org/Cinnamon --method org.Cinnamon.ShowOSD \"{{\'icon\': <\'audio-volume-high\'>, \'level\': <int32 $ov>}}\" >/dev/null 2>&1"])
    elif sc == "system_lock": subprocess.Popen(["loginctl", "lock-session"])
    elif sc == "system_suspend": subprocess.Popen(["systemctl", "suspend"])
    elif sc in ("%", "percent"): subprocess.Popen(["xdotool", "key", "--clearmodifiers", "percent"])
    else: send_combo(sc)

class LitioDaemon:
    def __init__(self):
        ensure_config(); self.m_ctrl = mouse.Controller(); self.gest_starts, self.last_tap, self.gest_fired, self.slot_sc, self.last_prof = {}, {}, {}, {}, None
    def get_profile(self):
        cfg = json.load(open(PROFILES_FILE, encoding="utf-8")); wm = active_wm_class()
        gl = cfg.get("profiles", {}).get("Global (Standard)", {})
        if ("orbit_ring" in wm or "litio" in wm) and self.last_prof and self.last_prof in cfg.get("profiles", {}):
            return cfg, cfg["profiles"][self.last_prof], gl
        for name, pd in cfg.get("profiles", {}).items():
            if name != "Global (Standard)" and any(c in wm for c in pd.get("wm_classes", [])):
                self.last_prof = name; return cfg, pd, gl
        self.last_prof = None; return cfg, gl, gl
    def handle_slot(self, slot, pressed):
        print("SLOT:", slot, pressed, flush=True)
        cfg, pd, gl = self.get_profile()
        if pressed: sc = pd.get("buttons", {}).get(slot) or gl.get("buttons", {}).get(slot, ""); self.slot_sc[slot] = sc
        else: sc = self.slot_sc.pop(slot, pd.get("buttons", {}).get(slot) or gl.get("buttons", {}).get(slot, ""))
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
                if not slot.startswith("thumb_") and now - self.last_tap.get(slot, 0.0) < 0.35: return
                self.last_tap[slot] = now
            eff_sc = ("fine_vol_up" if sc == "XF86AudioRaiseVolume" else ("fine_vol_down" if sc == "XF86AudioLowerVolume" else sc)) if slot.startswith("thumb_") else sc
            execute_action(eff_sc, cfg.get("volume_step", 3), pressed)

def run():
    d = LitioDaemon(); haptic_mx4.start_mx4_bridge(d.handle_slot); hover_haptic.start_hover_bridge(d.get_profile); known = {}; hw_acc = 0; last_f_thumb = 0.0
    while True:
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
                            d.handle_slot(KEY_SLOTS[ev.code], ev.value == 1)
                        elif ev.type == evdev.ecodes.EV_REL and ev.code == 12 and ev.value != 0:
                            if time.monotonic() - last_f_thumb < 0.5: hw_acc = 0; continue
                            hw_acc += ev.value
                            while abs(hw_acc) >= 120:
                                d.handle_slot("thumb_up" if hw_acc < 0 else "thumb_down", True); hw_acc += 120 if hw_acc < 0 else -120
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
    import fcntl; _lk = open("/tmp/litio_daemon.lock", "w")
    try: fcntl.flock(_lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: sys.exit(0)
    threading.Thread(target=_watch_suspend, args=(_lk,), daemon=True).start()
    run()
