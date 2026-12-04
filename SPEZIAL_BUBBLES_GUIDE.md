# LiTiO – Entwickler- & KI-Übergabeprompt: Eigene Spezial-Bubbles erstellen

Dieses Dokument dient als direkte Vorlage für Entwicklerinnen, Entwickler und KI-Assistenten, um neue **Spezial-Bubbles** mit eigener Klick-Aktion, Scrollrad-Funktion, Daumenrad-Achse (Thumbwheel) und visuellem Ring-Gauge für **LiTiO** zu entwickeln.

---

## Kopierbares Übergabeprompt

> **Kontext & Architektur (LiTiO – Linux Input Tools & Orbit Overlay):**
> LiTiO besteht aus drei zusammenspielenden Modulen:
> 1. `orbit_ring.py`: Zeichnet das kreisförmige Orbit-Overlay (`OrbitRingOverlay`), verwaltet Hover-Zustände, Scrollrad-Events (`wheelEvent`), die Dial-Rotation (`_dial_deg`) sowie die visuellen Ring-Gauges (`_gauge = (kind, val, ...)`).
> 2. `litio_daemon.py`: Führt Systembefehle aus (`execute_action`), liest/schreibt Systemwerte (PulseAudio/PipeWire `pactl`, `playerctl`, `brightnessctl`, `powerprofilesctl`, `xdotool`) und leitet Daumenrad-Impulse (`thumb_up` / `thumb_down`) bei geöffnetem Orbit an `litio_orbit.cmd` weiter.
> 3. `gui.py`: Bietet den visuellen Orbit-Editor (`open_orbit_editor`) inklusive Farbgebungs-Overlay (`_open_sp_color`) und speichert Slot-Konfigurationen in `~/.config/litio-optionless/profiles.json`.
>
> **Wie eine Spezial-Bubble aufgebaut ist (4 Bausteine):**
> - **1. Klick-Aktion (`action`)**: Wird ausgelöst, wenn die Bubble im Orbit anvisiert und losgelassen oder angeklickt wird (z. B. `XF86AudioPlay` oder `XF86AudioMute`).
> - **2. Mausrad-Verhalten (`get_bubble_wheel_class(act)` in `orbit_ring.py`)**: Ordnet einer `action` eine Wheel-Klasse zu, z. B.:
>   - `{"up": "seek_fwd", "down": "seek_back", "gauge": "media", "ratchet": False, "delay": 50}` (für **Play/Pause + Audio/Video-Spulen** via `playerctl position 5+` / `5-` mit sanftem Freilauf-Scrollrad), oder
>   - `{"up": "bal_right", "down": "bal_left", "gauge": "bal", "ratchet": True, "delay": 40}` (für **Audio/Mute + Links/Rechts-Balance** via `pactl set-sink-volume` Kanal-Balance mit Raster-Feedback).
> - **3. Daumenrad-Verhalten (Thumbwheel-Achse)**: Standardmäßig dreht das Daumenrad bei geöffnetem Orbit das Dial (`__DIAL_NEXT__` / `__DIAL_PREV__`). Soll eine Spezial-Bubble stattdessen das Daumenrad als **zweite Steuerachse** übernehmen (z. B. *Mausrad = Lautstärke, Daumenrad = Audio-Balance*), prüft `OrbitRingOverlay` bei `__DIAL_NEXT__` / `__DIAL_PREV__`, ob die aktuell gehoverte Bubble eine eigene `thumb_up` / `thumb_down`-Sonderfunktion besitzt – andernfalls dreht sich das Dial.
> - **4. Gauge- & Farb-Pipeline (`_refresh_gauge`, `_gauge_colors_for`, `SpecialBubblePreview`)**: Jede Spezial-Bubble kann einen eigenen Ring-Bogen (`_gauge`) vom aktuellen Bubble-Winkel `st_deg` aus zeichnen und über `gui.py` (`_open_sp_color`) eigene HEX/Alpha-Farben (`glow_color`, `fill_color`) erhalten.
>
> **Aufgabe für die nächste Session:**
> Implementiere die Spezial-Bubble **[HIER WUNSCH-FUNKTION EINTRAGEN, z. B. „Play/Pause + Audio-Spulen (playerctl)“ oder „Audio-Mute + Balance“]** sauber über alle 4 Bausteine (`orbit_ring.py`, `litio_daemon.py`, `gui.py`, `locales/*.json`), ohne bestehende Bubbles oder die Dial-Rotation zu beeinträchtigen.

---

## Aktuelle Spezial-Bubbles im Überblick
* **`sys_media` (Media Play/Pause & Seek)**: Zweifarbiger Rotationsring, Track-Anzeige im Orbit-Zentrum und Daumenrad-Spulen (Vor/Zurück).
* **`orbit_pin` (Orbit anpinnen)**: Pinnt den aktiven Orbit frei verschiebbar auf dem Bildschirm an (goldener Indikator), während weitere Orbits parallel geöffnet und bedient werden können.
