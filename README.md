<p align="center">
  <img src="docs/images/trilola-logo.png" width="420" alt="TriLola – Lola wearing a crown">
</p>

<p align="center"><b>Where is Lola?</b> – Indoor tracking for a cat with a Bluetooth collar,<br>
sensors around the home and Home Assistant.</p>

<p align="center">
  <b>English</b> · <a href="README.de.md">Deutsch</a>
</p>

<p align="center">
  <a href="deploy/ha_addon/CHANGELOG.md"><img alt="Version" src="https://img.shields.io/badge/dynamic/yaml?url=https%3A%2F%2Fraw.githubusercontent.com%2FIamDiesel%2Fbluecat_26%2Fmain%2Fdeploy%2Fha_addon%2Fconfig.yaml&query=%24.version&label=version&color=blue"></a>
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-green"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-blue">
  <img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-MQTT%20%2B%20app-41BDF5">
</p>

<p align="center">
  <a href="#installation">Installation</a> ·
  <a href="#home-assistant-integration">Home Assistant</a> ·
  <a href="docs/BEDIENUNG.md">User guide (German)</a> ·
  <a href="docs/MODELL.md">Model &amp; parameters (German)</a> ·
  <a href="docs/TECHNIK.md">Technical reference (German)</a>
</p>

---

## What is TriLola?

Lola wears a small **Bluetooth collar** (BLE tag). **Sensors** spread around the home –
Raspberry Pis, Shellys and ESP32s – listen for its signal and report how strongly they receive it.
A central **tracker** continuously works out **where Lola is, which room she is in and whether she
is moving**, and reports that to **Home Assistant**. There she shows up like a family member:
on the map, as a room sensor, as “home / away”.

```mermaid
flowchart LR
  H(["🐈 Collar<br/>(Bluetooth)"]) -. "radio" .-> SENS
  subgraph SENS["Sensors – also hear each other (mesh)"]
    direction TB
    S1["Raspberry Pi"]
    S2["Shelly"]
    S3["ESP32"]
  end
  SENS -- "MQTT:<br/>signal strength" --> T["Tracker<br/>(Pi or HA app)"]
  T -- "MQTT: position,<br/>room, motion" --> HA["Home Assistant"]
  UI["TriLola interface<br/>(PC or HA app)"] -. "set up, map,<br/>tuning" .-> SENS
  UI -.-> T
```

What makes it special:

* **One tool for everything.** The TriLola interface sets up and updates all devices and shows
  Lola live on the floor plan – on your PC with a double-click or as an app in Home Assistant,
  in English or German.
* **Walls count.** From the floor plan you draw, the model knows where radio signals are damped
  and where Lola cannot pass.
* **The sensors check each other.** They also hear one another (mesh). From that the tracker
  notices when a sensor hears worse than usual, and it draws a radio map of the home.
* **Honest uncertainty.** A particle filter delivers not just a point but also how certain it is –
  shown as an accuracy circle and a “position cloud”.
* **Hotspots.** Where Lola likes to spend her time – over a day, week, month or year, indoors
  (TriLola) and, with a [Kippy integration](https://github.com/IamDiesel/kippy-homeassistant-lola),
  outdoors via GPS; shown as heat clouds, squares or clusters.
* **Recording & replay.** Record everything the sensors and the tracker report straight from the
  interface, mark where Lola really was with a tap on the map, and recompute the situation later –
  handy when she is shown in the wrong place.

How the model works is described in [Model & parameters](docs/MODELL.md) (German).

> **Status:** TriLola is a hobby project that runs every day in one home with one cat. It works, but
> it is not a finished product – expect rough edges. What changed in each version is in the
> [changelog](deploy/ha_addon/CHANGELOG.md).

---

## What you need

| | |
|---|---|
| **Collar** | a BLE tag that transmits regularly (you enter its MAC address once) |
| **Sensors** | any mix, **at least 3**, better 5+ spread well: Raspberry Pi (built-in Bluetooth or a USB Bluetooth dongle), Shelly Gen2+ with Bluetooth (Plus, Pro, Gen3/Gen4), ESP32 (e.g. ESP32-DevKit) |
| **Home Assistant** | with an MQTT broker (app/add-on **Mosquitto**) |
| **PC** | Windows, Linux or macOS with **Python 3.10+** – for the setup and for the first USB flash of the ESP32s |
| *optional* | the Kippy integration for outdoor GPS hotspots |

All devices must be on the same network as Home Assistant.

---

## Installation

Everything happens in the **TriLola interface**. It keeps all devices and credentials in a
single file, `deploy/fleet.toml`, and installs the right software on every device.
Order: start the interface → Settings → Pis → Shellys → ESP32s → tracker → done.

### 1. Start the interface (`rollout.bat`)

1. Download the repository (green *Code → Download ZIP* button or `git clone`) and unpack it.
2. **Double-click `rollout.bat`** (Linux/macOS: `./rollout.sh`).
   On the first start it sets up its own Python environment (about a minute) and then opens the
   interface in your browser.
   * No Python? Install it from [python.org](https://www.python.org) and tick
     **“Add python.exe to PATH”**.
3. The interface only runs on your PC (`127.0.0.1`) and is protected by a key in the link.
   So always start it via `rollout.bat` – a bookmark does not contain the key.

**Language:** the interface starts in your browser’s language (in Home Assistant: the language set
there). Switch it at the top right – **EN · English / DE · Deutsch**; your browser remembers the
choice. Messages and logs appear in that language as well.

<details>
<summary>What exactly does <code>rollout.bat</code> do?</summary>

It creates `deploy/.venv`, installs the packages from `deploy/requirements-gui.txt` (only the first
time or when the list changes) and starts `deploy/bluecat_gui.py`. To quit, close the window.
Every function is also available on the command line – see the
[technical reference](docs/TECHNIK.md#kommandozeile-gleiche-funktionen) (German); it answers in the
system language (`TRILOLA_LANG=en` or `de` forces one).
</details>

### 2. Settings

**Settings** tab – fill it in once, everything else builds on it:

| Field | Purpose |
|---|---|
| **MQTT broker** – address, port, user, password | All sensors, the tracker and Home Assistant talk through it. Check with *Test connection*. |
| **Wi-Fi** – name and password | built into the ESP32 firmware |
| **ESP32 updates** – OTA password | protects updates over Wi-Fi; *Generate* gives you a secure one |
| **Shellys** – user, password, network to search | access to the Shelly web interface (only if a password is set there) |
| **Tracker** – *Runs on*, *Collar MAC* | which Pi does the computing (see step 6) and which collar to look for |

> Coming from an older Bluecat installation? **⋯ → Import old settings** on a Pi fetches the MQTT
> credentials and the map origin from there automatically.

### 3. Raspberry Pi (Unix)

A Pi can be a **sensor**, the **tracker** or both.

**Prepare** (once, on the Pi): current Raspberry Pi OS with **SSH enabled**
(e.g. in Raspberry Pi Imager under *Settings → Services*), Bluetooth on, reachable on the network.
Note the user name and password.

**In the interface** (**Devices → Add Raspberry Pi**):

1. Enter name, IP address and SSH user.
2. **⋯ → Set up SSH access** – enter the Pi password once. From then on the interface logs in with
   a key; the password is not stored.
3. **Install** – asks for the sudo password once (kept in memory only). The interface
   * creates its own Python environment under `~/bluecat`,
   * installs the sensor as the service `bluecat-sensor` (and, if chosen, the tracker as `trilola`),
   * enables Bluetooth’s extended mode (BlueZ `-E`) and unblocks Bluetooth on every start,
   * detects a **USB Bluetooth dongle** (e.g. LogiLink BT0067 / RTL8761BU): installs the firmware,
     disables the built-in chip and reboots the Pi once
     (`bluetooth = "usb" | "intern" | "auto"` on the device in `fleet.toml`),
   * replaces old Bluecat services – **⋯ → Roll back to the old installation** undoes that.

Afterwards the Pi’s card shows *online*, its version and whether it currently sees Lola.

### 4. Shellys

Suitable are Shellys of the **2nd generation or newer with Bluetooth** (Plus, Pro, Gen3/Gen4),
firmware 2.0 or newer, Eco mode off (the interface takes care of that). Gen1 devices cannot run scripts.

1. Bring the Shelly onto your Wi-Fi as usual (Shelly app or web interface).
2. **Devices → Shelly → Search network**. Found devices appear under **“New devices found”** →
   **As a new device** (or **Assign to existing device…**; **Hide** for Shellys that should not
   become sensors).
3. **Set up**. The interface
   * uploads and starts the TriLola script,
   * enables **Bluetooth**, enters the **MQTT broker** and turns **Eco mode** off,
   * reboots the Shelly if a setting requires it.

TriLola derives the Bluetooth address from the Wi-Fi address (Wi-Fi MAC + 2). If it differs on a
device, enter it on the device under *Edit* or in `fleet.toml` (`ble_mac`).

### 5. ESP32 – first via USB, then over Wi-Fi

All ESP32s get **the same firmware**. Which sensor an ESP32 is, it learns by itself via MQTT after
starting – so there is nothing to configure per device.

**Once: install the tools.** *Maintenance → ESP32 tools → Install*
(PlatformIO, a few minutes; the first build additionally downloads the ESP32 compiler).
Later the button reads *Reinstall / update*.

**First flash via USB** – exactly once for every new ESP32:

1. Connect the ESP32 to the PC with a USB cable. If no port shows up, usually the driver
   (**CP210x** or **CH340**) is missing or the cable is charge-only.
2. **Devices → ESP32 → New ESP32 via USB** → choose the port (the interface usually detects ESP32s
   itself) → **Flash**.
   * Stuck at “Connecting…”: hold the ESP32’s **BOOT button** until it continues.
3. The ESP32 starts, joins the Wi-Fi and appears under **“New devices found”** → **As a new device**.
   Its Bluetooth address is filled in automatically. (If you flash via ⋯ → *Flash via USB* on an
   ESP32 that already exists, it is assigned to that one directly.)

**Afterwards over Wi-Fi (OTA).** Updates no longer need a cable: **Update over Wi-Fi** on the device
or **Update all** at the top right. The update is protected by the OTA password.

* On Windows the firewall asks the first time whether Python may accept connections –
  **allow** it (private network), because the ESP32 fetches the firmware from the PC.
* “No response from the ESP32”: is it online and is the IP right? If in doubt, power-cycle it.

### 6. Choose where the tracker runs

Under **Settings → Tracker → Runs on** you choose who does the computing – usually a Pi that runs
anyway (a Pi 3/4/5 is enough; on a Pi Zero lower the *Number of particles* to about 800).
The next **Install/Update** of that Pi brings the tracker along. If you move it later, it takes its
configuration, learned values and calibration along – optionally even into the Home Assistant app
(that option is available in the app’s interface).

Also enter the **Collar MAC** (printed on the tag or shown in its app). Without it the sensors
record nothing. It can also be changed in Home Assistant via **TriLola Zielobjekt-MAC**.

### 7. Done – and updating later

* **Update all** (top right) brings Pis, Shellys and ESP32s up to the state of the repository.
* The **Log** tab shows every action live; passwords are redacted there.
* **Maintenance → Back up tracker state** saves floor plan, georeference, positions, heights,
  calibration and tuning to a file – useful before a tracker Pi is set up again.
* **Maintenance → Recording** (or **Start recording** in the map’s **Live** mode) records all sensor and
  tracker messages; **Mark true position** plus a tap on the map notes where Lola really is. Saved
  recordings can be downloaded there and replayed with `python -m tools.replay <file>` in `bt_tracker/`.
  On the PC a recording runs only while `rollout.bat` is open, in the Home Assistant app permanently;
  it stops by itself after 24 hours.
* Next step: **set up your home** – georeference, floor plan, placing devices (also by importing
  positions from a CSV file, e.g. from SweetHome3D) and calibration. The
  [user guide](docs/BEDIENUNG.md) (German) describes it; the interface itself guides you in English.

---

## Home Assistant integration

### Automatically via MQTT

As soon as the tracker runs, it creates everything in Home Assistant via **MQTT discovery** –
nothing to configure apart from the MQTT integration:

| Entity | Content |
|---|---|
| **Lola** (`device_tracker`) | position for the HA map (the zone, usually “Home”, follows from the coordinates); `not_home` when out of range |
| **Lola Raum** | current room from the floor plan; “unbekannt” (unknown) outside all rooms, “außer Reichweite” (out of range) when she is gone |
| **Lola in Bewegung** | moving on/off |
| **Lola GPS Position** | coordinates plus diagnostics (which sensor measures what) |
| **TriLola Modell** | model choice `pf` (default) or `legacy` |
| **TriLola Zielobjekt-MAC**, **Mesh-Baseline neu lernen** | change the collar; relearn the mesh after rearranging |
| **App-Version** (diagnostic) | installed version of the TriLola app – only while the app runs |
| per sensor | BLE MAC, position X/Y, height above floor, calibration values, “active” switch |

The entity names are German; rename them in Home Assistant as you like.
For the HA map to be right, TriLola needs the **georeference** (where the house is in the world) –
see the user guide, section *Kartenbezug* (German), or the hints in the interface’s *Georeference* mode.
Old, orphaned entries are removed by **Maintenance → Clean up Home Assistant** (with a preview).

### TriLola as an app in Home Assistant

The interface can run permanently **in Home Assistant OS**: in the sidebar, with the HA login,
its data in the HA backups. Only the app records the **hotspots**. The computing still stays on
the tracker Pi – the app needs almost nothing when idle.

1. In Home Assistant install the **“Terminal & SSH”** app, set a password (or a key) and start it.
2. On the PC in `rollout.bat`: **Maintenance → As an app on Home Assistant → Install / update app** –
   enter Home Assistant’s IP, SSH port, user and password, and the first time tick
   **“Transfer data”**. That copies devices, credentials, the floor plan image and a separate SSH key
   for the Pis into the app; Home Assistant then builds it (5–15 minutes).
   The app asks for access to the Home Assistant API and read access to the configuration folder –
   both for the hotspots (history, Kippy service).
3. In Home Assistant: *Settings → Apps → TriLola* → **“Show in sidebar”**
   (and preferably enable the **watchdog**).

**Updating:** bring the repository on the PC up to date, then run *Install / update app* again –
this time **without** “Transfer data”. The **Devices** page shows the installed app version and tells
you when the repository is newer. If the SSH route does not work, see the
[technical reference → app](docs/TECHNIK.md#0a-als-app-in-home-assistant-früher-add-on) (German).

<details>
<summary>Where does the app keep its data?</summary>

In `addon_configs/local_trilola/` (visible via Samba/SSH, part of the backups): `fleet.toml` with
all devices and credentials, `plan/` with the floor plan image and calibration plan, `ssh/` with the
app’s key for the Pis, `hotspots/` with the recorded time spent (about a year), and `tracker/` only if
the tracker runs in the app.
</details>

---

## Further reading

The detailed documentation is currently available in German:

| | |
|---|---|
| 📖 [**User guide**](docs/BEDIENUNG.md) | setting up the home, placing devices, calibration, live mode, hotspots, all options and tuning |
| 📐 [**Model & parameters**](docs/MODELL.md) | the maths behind the tracking and what every parameter does |
| 🔧 [**Technical reference**](docs/TECHNIK.md) | architecture, MQTT topics, file formats, command line, translations, development and tests |

## More languages

All texts are written in German in the code; `deploy/i18n/<language>.json` translates them. A new
language is just a new file: copy `en.json` (e.g. to `fr.json`), adjust `_meta`, translate the
values – done, the interface offers it automatically. `python3 deploy/i18n.py missing fr` lists what
is still missing. Details: [technical reference → translations](docs/TECHNIK.md#10-übersetzungen-i18n) (German).

## Privacy

Credentials, floor plan, positions and MAC addresses stay local: `deploy/fleet.toml`,
`bt_tracker/config/`, `deploy/plan/`, `deploy/backup/`, `deploy/recordings/` and the built ESP32
firmware are in `.gitignore`. The interface is only reachable from your own PC or through the
Home Assistant login, sudo passwords are kept in memory only, and logs redact passwords.

Working on your own fork? `.gitignore` only protects files that have never been committed – a file that
is already tracked stays in Git. Remove such a file from the index with `git rm --cached <file>` (it
stays on your disk) and check `git status` before every commit.
Details: [technical reference → what does not belong in Git](docs/TECHNIK.md#9-was-nicht-ins-git-gehört) (German).

## Reporting issues

Found a bug or have an idea? Please open an [issue](https://github.com/IamDiesel/bluecat_26/issues) and include:

* the versions (**Maintenance** shows those of the repository, **Devices** the installed ones),
* which sensors you use (Pi / Shelly / ESP32, how many) and where the tracker runs,
* what you did, what you expected and what happened instead,
* the matching lines from the **Log** tab.

**Before posting, check what you share:** logs redact passwords, but they still contain IP addresses and
device names. Never attach `fleet.toml`, backups or the floor plan. Recordings contain MAC addresses
and your georeference (where your home is) – share them only privately.

## Contributing

Pull requests are welcome – small, focused changes are easiest to review.

* Code, comments and interface texts are written in German; the English interface comes from
  `deploy/i18n/en.json`. A new interface text needs an entry there – `python3 deploy/i18n_extract.py`
  lists missing ones.
* Run the tests before a pull request: `python -m pytest deploy/tests` in the repository root and
  `python -m pytest tests` in `bt_tracker/`.
* Never commit real credentials, MAC addresses, IP addresses, coordinates or floor plans – tests use
  made-up values (`bt_tracker/tests/fixtures/config/`).

## License

TriLola is licensed under the [Apache License 2.0](LICENSE).

* The interface ships [Leaflet](https://leafletjs.com) (BSD 2-Clause, see
  `deploy/gui/vendor/LEAFLET-LICENSE`).
* Map tiles are loaded from [OpenStreetMap](https://www.openstreetmap.org/copyright)
  (© OpenStreetMap contributors, ODbL) and Esri World Imagery; their terms of use apply. The interface
  caches tiles and loads them sparingly.
* TriLola is an independent project and not affiliated with Home Assistant, Shelly, Raspberry Pi,
  Espressif or Kippy. Product names are trademarks of their respective owners.
