# TriLola

**[English](#english) · [Deutsch](#deutsch)**

## English

The interface of the Lola cat tracker: set up and update devices (Raspberry Pis, Shellys, ESP32),
map with floor plan and live mode, calibration, filter tuning and hotspots. The interface is available
in English and German (switch at the top right; it starts in the language set in Home Assistant).

### Open

Settings → Apps → TriLola → “Show in sidebar”. Home Assistant handles the login; there is no
separate account.

### What runs where?

- **Interface and rollout:** in this app. It needs almost nothing when idle.
- **Tracker (computing):** on a Raspberry Pi by default. Under *Settings → Tracker → Runs on* it can
  be moved into this app and back; configuration, mesh baselines and calibration move along.
- **Building the ESP32 firmware (updates over Wi-Fi):** in this app. The first time it downloads the
  tools (about 1 GB, not included in backups) – that takes a few minutes.
- **Flashing an ESP32 via USB for the first time:** plug the ESP32 into this Home Assistant machine.
- **Hotspots:** only this app records them (indoors from TriLola, outdoors from the Kippy integration
  via `kippy.export_history`). That is why the app asks for access to the Home Assistant API and read
  access to the configuration folder.

### Data

`addon_configs/local_trilola` (visible via Samba/SSH, part of the HA backups):

| File | Content |
|---|---|
| `fleet.toml` | all devices and credentials (Wi-Fi, MQTT, Shelly, OTA) |
| `plan/` | floor plan image, calibration plan |
| `hotspots/` | recorded time spent per day (about a year) |
| `recordings/` | recordings made in the interface (Maintenance → Recording) |
| `tracker/` | only if the tracker runs in the app: configuration and learned values |
| `ssh/` | key the app uses to reach the Pis |

### Updating

On the PC, start `rollout.bat` in the repository → *Maintenance* → “Install / update app”
(without “Transfer data”). Home Assistant then rebuilds the app.

### Network

The app uses the host network: ESP32 updates over Wi-Fi connect back to the app, and the Shelly
search reads the neighbour table. The interface itself only answers Home Assistant.

---

## Deutsch

Die Oberfläche zum Katzen-Tracker Lola: Geräte einrichten und aktualisieren (Raspberry Pis,
Shellys, ESP32), Karte mit Grundriss und Livemodus, Kalibrierung, Filter-Feintuning und Hotspots.
Die Oberfläche gibt es auf Deutsch und Englisch (Umschalter oben rechts; sie startet in der Sprache
von Home Assistant).

### Öffnen

Einstellungen → Apps → TriLola → „In der Seitenleiste anzeigen“. Die Anmeldung übernimmt
Home Assistant, einen eigenen Zugang gibt es nicht.

### Wo läuft was?

- **Oberfläche und Rollout:** in dieser App. Im Leerlauf braucht sie fast nichts.
- **Tracker (Rechenarbeit):** standardmäßig auf einem Raspberry Pi (z. B. Ron). Unter
  *Einstellungen → Tracker → Läuft auf* lässt er sich auch in diese App holen und wieder
  zurückschicken; Konfiguration, Mesh-Baselines und Kalibrierung ziehen mit um.
- **ESP32-Firmware bauen (Updates per WLAN):** in dieser App. Beim ersten Mal lädt sie die
  Werkzeuge (ca. 1 GB, nicht in den Backups) – das dauert einige Minuten.
- **ESP32 zum ersten Mal per USB flashen:** den ESP32 an diesen Home-Assistant-Rechner stecken.
- **Hotspots:** zeichnet nur diese App auf (drinnen aus TriLola, draußen aus der Kippy-Integration über
  `kippy.export_history`). Dafür fragt die App nach Zugriff auf die Home-Assistant-API und lesend auf
  den Konfigurationsordner.

### Daten

`addon_configs/local_trilola` (per Samba/SSH sichtbar, Teil der HA-Backups):

| Datei | Inhalt |
|---|---|
| `fleet.toml` | alle Geräte und Zugangsdaten (WLAN, MQTT, Shelly, OTA) |
| `plan/` | Grundriss-Bild, Kalibrierplan |
| `hotspots/` | aufgezeichnete Aufenthalte je Tag (etwa ein Jahr) |
| `recordings/` | Aufnahmen aus der Oberfläche (Wartung → Aufnahme) |
| `tracker/` | nur wenn der Tracker in der App läuft: Konfiguration und gelernte Werte |
| `ssh/` | Schlüssel, mit dem die App die Pis erreicht |

### Aktualisieren

Am PC im Repo `rollout.bat` starten → *Wartung* → „App installieren / aktualisieren“
(ohne „Daten übernehmen“). Die App wird dann in Home Assistant neu gebaut.

### Netzwerk

Die App nutzt das Host-Netz: ESP32-Updates per WLAN verbinden sich zurück zur App, und die
Shelly-Suche liest die Nachbartabelle. Die Oberfläche selbst antwortet nur Home Assistant.
