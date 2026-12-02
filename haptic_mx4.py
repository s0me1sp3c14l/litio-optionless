import os, tempfile; _RT = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
#!/usr/bin/env python3
import os, glob, json, select, time, threading

PROFILES_FILE = os.path.expanduser("~/.config/litio-optionless/profiles.json")
CID_SLOTS = {
    b'\x00\x52': "middle_click", b'\x00\x53': "back", b'\x00\x56': "forward",
    b'\x00\xc3': "gesture_click", b'\x00\xc4': "mode_shift", b'\x01\xa0': "haptic_panel",
}

MX_BT_PIDS = ("0000046D:0000B012", "0000046D:0000B019", "0000046D:0000B01E", "0000046D:0000B023", "0000046D:0000B028", "0000046D:0000B034", "0000046D:0000B042", "0000046D:0000B043")
def _is_mx_bt(ut):
    u = ut.upper()
    return any(p in u for p in MX_BT_PIDS) or ("0000046D:" in u and "MX MASTER" in u)

def _open_mx4():
    for p in sorted(glob.glob('/dev/hidraw*')):
        b = os.path.basename(p)
        u, r = f"/sys/class/hidraw/{b}/device/uevent", f"/sys/class/hidraw/{b}/device/report_descriptor"
        if os.path.exists(u) and os.path.exists(r):
            ut = open(u).read().upper()
            if "C548" in ut and b'\x06\x00\xff\x09\x02' in open(r, 'rb').read():
                fd = os.open(p, os.O_RDWR | os.O_NONBLOCK)
                for sl in range(1, 7):
                    os.write(fd, bytes([0x11, sl, 0x00, 0x0A, 0x19, 0xB0]) + bytes(14))
                    if select.select([fd], [], [], 0.05)[0]:
                        d = os.read(fd, 64)
                        if len(d) >= 5 and d.startswith(bytes([0x11, sl, 0x00])) and d[4] != 0:
                            print("[MX4] Gefunden auf Bolt Slot", sl, flush=True)
                            return fd, sl
                os.close(fd)
            if _is_mx_bt(ut):
                return os.open(p, os.O_RDWR | os.O_NONBLOCK), 0xFF
    return None, None

def _send(feat_idx, fn, payload=b''):
    fd, slot = _open_mx4()
    if fd is None: return None
    try:
        os.write(fd, bytes([0x11, slot, feat_idx, (fn << 4) | 0x0A]) + payload.ljust(16, b'\x00'))
        t0 = time.time()
        while time.time() - t0 < 0.5:
            r, _, _ = select.select([fd], [], [], 0.1)
            if r:
                d = os.read(fd, 64)
                if d.startswith(bytes([0x11, slot, feat_idx])): return d
    except Exception: pass
    finally: os.close(fd)

def play_haptic(pattern=1):
    return _send(0x0B, 4, bytes([max(0, min(14, int(pattern)))]))

def set_haptic_level(enabled=True, level=60):
    return _send(0x0B, 2, bytes([1 if enabled else 0, max(0, min(100, int(level)))]))

def set_force_threshold(val=4646):
    v = max(274, min(8974, int(val)))
    return _send(0x0C, 3, bytes([(v >> 8) & 0xFF, v & 0xFF]))

def _init_mx4(fd, slot):
    for cid_b in CID_SLOTS:
        os.write(fd, bytes([0x11, slot, 13, (3 << 4) | 0x0A]) + cid_b + b'\x03' + bytes(13))
        time.sleep(0.03)
    if os.path.exists(PROFILES_FILE):
        hc = json.load(open(PROFILES_FILE, encoding="utf-8")).get("mx4_haptic", {})
        lv, frc = hc.get("level", 60), hc.get("force", 4646)
        os.write(fd, bytes([0x11, slot, 0x0B, (2 << 4) | 0x0A, 1 if lv > 0 else 0, lv]) + bytes(14))
        time.sleep(0.03)
        os.write(fd, bytes([0x11, slot, 0x0C, (3 << 4) | 0x0A, (frc >> 8) & 0xFF, frc & 0xFF]) + bytes(14))
        ss = _active_ss_cfg(); threading.Thread(target=lambda: (time.sleep(0.35), queue_smartshift_cmd("apply", ss.get("on", True), ss.get("threshold", 15))), daemon=True).start()

SS_CMD_FILE = os.path.join(_RT, "litio_ss.json")
_saved_ss_before_lock = None
_cur_wheel_mode = 2

def queue_smartshift_cmd(cmd, active=True, threshold=15):
    try: json.dump({"cmd": cmd, "active": bool(active), "threshold": int(threshold), "ts": time.time()}, open(SS_CMD_FILE, "w"))
    except Exception: pass

def _apply_mx4_wheel(fd, slot, idx_ss, idx_tq, mode, thr, pct):
    global _cur_wheel_mode
    _cur_wheel_mode = mode
    ad = 255 if (mode == 2 and (thr == 0 or thr >= 50)) else (max(1, min(50, int(thr))) if mode == 2 else 18)
    tq = max(10, min(100, int(pct))) if mode == 2 else 14
    r1 = _hid_xfer(fd, bytes([0x11, slot, idx_ss, 0x2A, mode, ad, tq]), wait=0.15)
    print("[SS-IPC] 0x2111:", (mode, ad, tq), "->", list(r1) if r1 else None, flush=True)

def process_smartshift_ipc(fd, slot):
    global _saved_ss_before_lock, _cur_wheel_mode
    if not os.path.exists(SS_CMD_FILE): return
    try: req = json.load(open(SS_CMD_FILE)); os.remove(SS_CMD_FILE)
    except Exception: return
    cmd = req.get("cmd", ""); print("[SS-IPC] recv:", req, flush=True)
    r_ss = _hid_xfer(fd, bytes([0x11, slot, 0x00, 0x0A, 0x21, 0x11]), wait=0.15)
    idx_ss = r_ss[4] if (r_ss and len(r_ss) >= 5 and r_ss[4]) else 17
    pct = int(_active_ss_cfg().get("torque", 75))
    if cmd in ("lock", "ratchet", "freespin"):
        if _saved_ss_before_lock is None:
            _saved_ss_before_lock = (_cur_wheel_mode, _active_ss_cfg().get("threshold", 15), 18)
        if cmd in ("lock", "ratchet"): _apply_mx4_wheel(fd, slot, idx_ss, 0, 2, 255, 85)
        else: _apply_mx4_wheel(fd, slot, idx_ss, 0, 1, 18, 14)
    elif cmd == "restore":
        m, t1, _ = _saved_ss_before_lock or (2 if _active_ss_cfg().get("on", True) else 1, _active_ss_cfg().get("threshold", 15), 18)
        _saved_ss_before_lock = None
        _apply_mx4_wheel(fd, slot, idx_ss, 0, m, t1, pct)
    elif cmd == "toggle":
        nxt = 1 if _cur_wheel_mode == 2 else 2
        thr = max(1, min(50, int(_active_ss_cfg().get("threshold", 15)))) if nxt == 2 else 18
        _apply_mx4_wheel(fd, slot, idx_ss, 0, nxt, thr, pct)
        _save_ss_state(nxt == 2, thr if nxt == 2 else None)
    elif cmd == "apply":
        act, thr = req.get("active", True), req.get("threshold", 15)
        _apply_mx4_wheel(fd, slot, idx_ss, 0, 2 if act else 1, thr if act else 18, pct)

def start_mx4_bridge(on_slot):
    def _loop():
        active_slot = None
        while True:
            fd, slot = _open_mx4()
            if fd is None: time.sleep(2.0); continue
            try:
                _init_mx4(fd, slot)
                hdr = bytes([0x11, slot, 0x0D, 0x00]); last_ka = time.time()
                while True:
                    process_smartshift_ipc(fd, slot)
                    r, _, _ = select.select([fd], [], [], 0.08)
                    if not r:
                        if time.time() - last_ka >= 4.0:
                            [os.write(fd, bytes([0x11, slot, 13, (3 << 4) | 0x0A]) + cb + b"\x03" + bytes(13)) for cb in CID_SLOTS]; last_ka = time.time()
                        continue
                    d = os.read(fd, 64)
                    if d.startswith(bytes([0x10, slot, 0x41])) or d.startswith(bytes([0x10, slot, 0x4B])): _init_mx4(fd, slot)
                    elif d.startswith(hdr):
                        hit = next((s for b_cid, s in CID_SLOTS.items() if b_cid in d), None)
                        if hit: active_slot = hit; on_slot(active_slot, True)
                        elif active_slot: on_slot(active_slot, False); active_slot = None
            except Exception: time.sleep(1.0)
            finally:
                try: os.close(fd)
                except Exception: pass
    threading.Thread(target=_loop, daemon=True).start()

def _open_any_mx():
    res = []
    for p in sorted(glob.glob('/dev/hidraw*')):
        b = os.path.basename(p)
        u, r = f"/sys/class/hidraw/{b}/device/uevent", f"/sys/class/hidraw/{b}/device/report_descriptor"
        if os.path.exists(u) and os.path.exists(r):
            ut = open(u).read().upper()
            if ("C548" in ut or "C52B" in ut) and b'\x06\x00\xff\x09\x02' in open(r, 'rb').read():
                try:
                    fd = os.open(p, os.O_RDWR | os.O_NONBLOCK)
                    for sl in range(1, 7):
                        os.write(fd, bytes([0x11, sl, 0x00, 0x0A, 0x21, 0x11]) + bytes(14))
                        if select.select([fd], [], [], 0.04)[0]:
                            d = os.read(fd, 64)
                            if len(d) >= 5 and d.startswith(bytes([0x11, sl, 0x00])) and d[4] != 0: res.append((p, sl))
                    os.close(fd)
                except Exception: pass
            elif _is_mx_bt(ut):
                res.append((p, 0xFF))
    return res

def _hid_xfer(fd, pkt, wait=0.25):
    h0, h1, h2, *_ = pkt
    hdr = bytes([h0, h1, h2])
    os.write(fd, pkt.ljust(20, b'\x00')); t0 = time.time()
    while time.time() - t0 < wait:
        if select.select([fd], [], [], 0.04)[0]:
            d = os.read(fd, 64)
            if len(d) >= 7 and d.startswith(hdr): return d
    return None

def _ss_feat(fd, sl):
    for feat, fn_g, fn_s in ((0x2111, 1, 2), (0x2110, 0, 1)):
        r = _hid_xfer(fd, bytes([0x11, sl, 0x00, 0x0A, (feat >> 8) & 0xFF, feat & 0xFF]))
        if r:
            _, _, r_fn, _, f_idx, *_ = r
            if r_fn == 0x00 and f_idx != 0: return f_idx, fn_g, fn_s
    return None, None, None

def get_smartshift():
    for _ in range(3):
        for path, sl in _open_any_mx():
            try: fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
            except Exception: continue
            try:
                idx, fn_g, _ = _ss_feat(fd, sl)
                if idx:
                    c = _hid_xfer(fd, bytes([0x11, sl, idx, (fn_g << 4) | 0x0A]))
                    if c:
                        _, _, _, _, m, t1, t2, *_ = c
                        if m in (1, 2): return (m, t1, t2)
            except Exception: pass
            finally: os.close(fd)
    return None

def set_smartshift(active=True, threshold=15, raw_state=None):
    thr = 255 if (active and threshold == 0) else (max(1, min(254, int(threshold))) if active else 15)
    mode, t1, t2 = raw_state if raw_state else ((2 if active else 1), thr, thr)
    for _ in range(3):
        for path, sl in _open_any_mx():
            try: fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
            except Exception: continue
            try:
                idx, _, fn_s = _ss_feat(fd, sl)
                if idx and _hid_xfer(fd, bytes([0x11, sl, idx, (fn_s << 4) | 0x0A, mode, t1, t2])):
                    time.sleep(0.06)
                    trq = _hid_xfer(fd, bytes([0x11, sl, 0x00, 0x0A, 0x22, 0x51]), wait=0.08)
                    if trq:
                        _, _, _, _, trq_idx, *_ = trq
                        if trq_idx != 0:
                            tq_lv = 7 if (active and threshold == 0) else (max(1, min(7, round(_active_ss_cfg().get("torque", 70) * 7 / 100))) if mode == 2 else 0)
                            _hid_xfer(fd, bytes([0x11, sl, trq_idx, (2 << 4) | 0x0A, tq_lv]), wait=0.08)
                    return True
            except Exception: pass
            finally: os.close(fd)
    return False

def _active_ss_cfg():
    if not os.path.exists(PROFILES_FILE): return {"on": True, "threshold": 15}
    cfg = json.load(open(PROFILES_FILE, encoding="utf-8"))
    ap = cfg.get("_active_profile", "")
    prof = cfg.get("profiles", {}).get(ap, {}) if ap else {}
    return prof.get("smartshift") or cfg.get("smartshift") or {"on": True, "threshold": 15}

def _save_ss_state(is_ratchet, thr=None):
    if not os.path.exists(PROFILES_FILE): return
    cfg = json.load(open(PROFILES_FILE, encoding="utf-8"))
    ap = cfg.get("_active_profile", "")
    trg = cfg["profiles"][ap].setdefault("smartshift", {}) if ap in cfg.get("profiles", {}) else cfg.setdefault("smartshift", {})
    trg["on"] = bool(is_ratchet)
    if thr is not None: trg["threshold"] = int(thr)
    cfg.setdefault("smartshift", {})["on"] = bool(is_ratchet)
    json.dump(cfg, open(PROFILES_FILE, "w", encoding="utf-8"), indent=2)

def toggle_smartshift():
    cur = get_smartshift()
    ss = _active_ss_cfg()
    m = next(iter(cur)) if cur else (2 if ss.get("on", True) else 1)
    nxt = 1 if m == 2 else 2
    thr = max(1, min(254, int(ss.get("threshold", 15)))) if nxt == 2 else 15
    if set_smartshift(raw_state=(nxt, thr, thr)):
        _save_ss_state(nxt == 2, thr if nxt == 2 else None)
        return nxt
    return None

_rst_timer = None
BUSY_FILE = os.path.join(_RT, "litio_haptic_busy")
def play_pulse(pattern, level, base_level=60, priority=False):
    global _rst_timer
    now = time.time()
    if not priority and os.path.exists(BUSY_FILE):
        try:
            if now < float(open(BUSY_FILE).read().strip()): return
        except Exception: pass
    if _rst_timer: _rst_timer.cancel()
    set_haptic_level(level > 0, level)
    play_haptic(pattern)
    wait = 4.3 if int(pattern) >= 10 else 0.7
    if priority:
        try: open(BUSY_FILE, "w").write(str(now + wait))
        except Exception: pass
    _rst_timer = threading.Timer(wait, lambda: set_haptic_level(base_level > 0, base_level))
    _rst_timer.daemon = True; _rst_timer.start()
