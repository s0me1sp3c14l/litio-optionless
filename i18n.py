#!/usr/bin/env python3
import os, json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOCALES_DIR = os.path.join(BASE_DIR, "locales")
PROFILES_FILE = os.path.expanduser("~/.config/litio-optionless/profiles.json")

LANGUAGES = [
    ("de", "🇩🇪 Deutsch"),
    ("en", "🇬🇧 English"),
    ("es", "🇪🇸 Español"),
    ("fr", "🇫🇷 Français"),
    ("eo", "🟢 Esperanto"),
]

_CUR_LANG = None
_DICT = {}

def detect_lang():
    if os.path.exists(PROFILES_FILE):
        try:
            saved = json.load(open(PROFILES_FILE, encoding="utf-8")).get("language")
            if saved in {c for c, _ in LANGUAGES}: return saved
        except Exception: pass
    sys_l = (os.environ.get("LC_ALL") or os.environ.get("LANG") or "en")[:2].lower()
    return sys_l if sys_l in {c for c, _ in LANGUAGES} else "en"

def set_lang(code):
    global _CUR_LANG, _DICT
    _CUR_LANG = code if code in {c for c, _ in LANGUAGES} else "de"
    fp = os.path.join(LOCALES_DIR, f"{_CUR_LANG}.json")
    if _CUR_LANG != "de" and os.path.exists(fp):
        try: _DICT = json.load(open(fp, encoding="utf-8"))
        except Exception: _DICT = {}
    else:
        _DICT = {}

def get_lang():
    if _CUR_LANG is None: set_lang(detect_lang())
    return _CUR_LANG

def tr(text):
    if _CUR_LANG is None: set_lang(detect_lang())
    if _CUR_LANG == "de" or not text: return text
    return _DICT.get(text, text)
