# Network-Audit-Tool

A network audit tool that collects data about the devices and traffic on a network, stores the results in a database, and shows them in a web-based dashboard. Data can come from a Python scanner and from an ESP32-based sniffer. A Node.js server provides the backend and serves the front-end.

---

## Table of Contents

1. [Motivation](#motivation)
2. [Project Overview](#project-overview)
3. [How It Fits Together](#how-it-fits-together)
4. [Hardware Used](#hardware-used)
5. [Project Structure](#project-structure)
6. [Where Is What? (Quick Map)](#where-is-what-quick-map)
7. [File-by-File Description](#file-by-file-description)
8. [Requirements](#requirements)
9. [Installation](#installation)
10. [Running the Project](#running-the-project)
11. [Configuration](#configuration)
12. [Databases](#databases)
13. [Previous Versions](#previous-versions)
14. [Notes](#notes)

---

## Motivation

The goal of this project was to build an **embedded system that scans the local network**, using small microcontrollers to do the scanning instead of a full computer.
 
It is deliberately a **bare-bones proof of concept**. Rather than a finished product, it is a working skeleton that shows the idea is practical and actually doable: from collecting data on the devices, to storing it in a database, to displaying it in a web dashboard.
 
It is also meant as a **foundation for future development**. Each part of the system (scanning, data transfer, storage and display) is kept separate and simple, so the project can later be extended with new scan types, deeper analysis or entirely different uses, without starting from scratch.

---

## Project Overview

The tool is split into three main parts:

| Part | Technology | Purpose |
|------|-----------|---------|
| **Data collection** | MicroPython (Raspberry Pi Pico W) + C++ /PlatformIO (ESP32-U) | Scans the network and sniffs packets to collect raw data |
| **Backend** | Node.js (`server.js`, `database.js`) | Receives data, stores it in the database, and exposes it to the front-end |
| **Frontend** | HTML / CSS / JS (`public/`) | Web interface where the audit results are displayed |

### Two Levels of Scanning

The audit is done in two levels, each handled by a different microcontroller:

| Level | Device | What it does |
|-------|--------|--------------|
| **Level 1: Surface scan** | Raspberry Pi Pico W | Basic scanning of the network (finding what is on the network and its general state) |
| **Level 2: Deep scan** | ESP32-U | Deep Layer 2 (data-link layer) sniffing and scanning |

---

## How It Fits Together

```
 ┌──────────────────────┐
 │  ESP32-U sniffer     │
 │  LEVEL 2: deep       │
 │  Layer 2 scan        │
 │  (esp32-sniffer-     │
 │   file/main.cpp)     │
 └──────────┬───────────┘
            │ UART (JSON, one line per captured frame)
            ▼
 ┌─────────────────────────────────────────┐
 │  RASPBERRY PI PICO W  (MicroPython)     │
 │                                         │
 │  esp32_bridge.py  receives ESP32 data   │
 │  main.py          LEVEL 1 Wi-Fi scan,   │
 │                   builds JSON, uploads  │
 │  ui.py            TFT screen + LEDs     │
 │  config.py        settings and pins     │
 └────────────────────┬────────────────────┘
                      │ Wi-Fi: HTTP POST /api/scan (JSON)
                      ▼
 ┌───────────────────┐         ┌──────────────────┐
 │  server.js        │◀───────▶│  audit.db        │
 │  database.js      │         │  scanner.db      │
 │  (Node.js backend)│         │  (databases)     │
 └─────────┬─────────┘         └──────────────────┘
           │ serves
           ▼
 ┌───────────────────┐
 │  public/          │
 │  (web front-end)  │
 └───────────────────┘

 (Pico W, LEDs, TFT screen and breadboard are all on the JOY-iT RB-P-XPLR kit.)
 (The ESP32-U is wired to the Pico W, and uses the breadboard for the connection.)
```

**In short:** the ESP32-U sniffs Wi-Fi frames and passes them to the Pico W over UART. Every few seconds the Pico W does its own Wi-Fi scan, merges both results into one JSON message, and sends it to the Node.js server. The server saves the scan in the database and the web front-end displays it. While this happens, the Pico shows its status on the TFT screen and LEDs.

---

## Hardware Used

The project runs on a **JOY-iT RB-P-XPLR** experiment board, a kit designed for use with the Raspberry Pi Pico. Not every part of the kit is used; only the components below are part of this project.

| Component | Role in the project |
|-----------|---------------------|
| **Raspberry Pi Pico W** | Mounted on the JOY-iT board. Performs the basic (Level 1) surface scanning of the network. |
| **ESP32-U** | Performs the deep Layer 2 sniffing and scanning (Level 2). Its code is in `esp32-sniffer-file/`. |
| **JOY-iT LEDs** (on the kit, GP1) | Addressable NeoPixel LEDs used as a visual status indicator: a running light animation whose colour can change with the scan state (`ui.py`). |
| **JOY-iT TFT screen** (on the kit) | ST7735 display connected over SPI. Shows text status messages directly on the device without needing a computer (`ui.py`). |
| **Breadboard** (on the kit) | Used to rewire and make the flow of information from Pico to ESP32 simpler and easy. |

### Kit pin reference (printed on the JOY-iT board)

| Kit module | Pin(s) |
|------------|--------|
| LEDs | GP1 |
| TFT screen | CS: GP17, DC: GP3, RES: GP6, BL: GP2 |

> **Note:** Each module on the board has a small slide switch (ON / OFF). The switch of a module must be set to **ON** for the Pico to use it, so make sure the LEDs and TFT switches are on.

### ESP32-U to Pico W wiring

The ESP32-U and the Pico W talk over a serial (UART) connection at **115200 baud**. On the ESP32-U side, `main.cpp` uses `Serial1` with **GPIO 12 as RX** and **GPIO 13 as TX**. Connect the two boards crosswise:

| ESP32-U | Pico W |
|---------|--------|
| GPIO 12 (TX) | the pin set as `UART_RX` in `config.py` |
| GPIO 13 (RX) | the pin set as `UART_TX` in `config.py` |
| GND | GND |

The speed set as `UART_BAUD` in `config.py` must match the 115200 baud used by the ESP32-U.

The kit also contains a buzzer, relay, DHT11 temperature sensor and buttons. These are **not used** in this project.

---

## Project Structure

```
Network-Audit-Tool/
├── esp32-sniffer-file/     # ESP32-U firmware (main.cpp): Wi-Fi packet sniffer
├── Prev-versions/          # Older versions of the project (archive)
├── public/index.html       # FRONT-END (what the user sees in the browser)
├── .gitignore              # Files/folders Git should ignore
├── audit.db                # Database with audit results
├── config.py               # Pico W settings: Wi-Fi, server, UART, screen and LED pins
├── database.js             # Database logic for the Node.js backend
├── esp32_bridge.py         # Pico W: receives and stores the ESP32-U sniffer data (UART)
├── main.py                 # Pico W main program (Wi-Fi scan + upload to the server)
├── package.json            # Node.js dependencies and scripts
├── scanner.db              # Database with scanner data
├── server.js               # BACK-END server (Node.js)
├── ui.py                   # Pico W TFT screen and LED control (MicroPython)
README.md                   # This file
README (information about the ...)   # Extra documentation file
```

---

## Where Is What? (Quick Map)

| I'm looking for... | Go to |
|--------------------|-------|
| **The front-end** (web page, styling, browser scripts) | `public/` |
| **The back-end** (server, API, routes) | `server.js` |
| **Database code** (queries, tables, read/write) | `database.js` |
| **The databases** | `audit.db`, `scanner.db` |
| **The scanning / main logic** | `main.py` |
| **The TFT screen and LEDs** (Runs on Pico) | `ui.py` |
| **ESP32 hardware code** | `esp32-sniffer-file/main.cpp` |
| **Link between ESP32 and the software** | `esp32_bridge.py` |
| **Settings** | `config.py` |
| **Node dependencies and run scripts** | `package.json` |
| **Old versions of the project** | `Prev-versions/` |

---

## File-by-File Description

### Folders

#### `esp32-sniffer-file/`
Contains the code that runs on the **ESP32-U** microcontroller, in **`main.cpp`** (C++ with the Arduino framework). The ESP32-U handles the **deep Layer 2 sniffing and scanning**: it listens to wireless network traffic at the data-link level and sends the captured information to the Pico W over UART, where `esp32_bridge.py` receives it.

**How `main.cpp` works:**

1. **Promiscuous mode:** in `setup()` the ESP32-U is put in Wi-Fi station mode, disconnected from any network, and switched to *promiscuous mode*. In this mode it receives every Wi-Fi frame in range, not only the ones addressed to it. A callback function (`onPacket`) is called for each frame.
2. **Reading each frame:** `onPacket` reads the 802.11 frame header (frame type, source, destination and BSSID MAC addresses) together with the signal strength (RSSI) and channel. For the frames that carry a network name, it also extracts the **SSID** (limited to 32 characters, with unusual characters replaced by `_`).
3. **Frame types that are captured:**

| `frame_type` sent | Meaning |
|-------------------|---------|
| `BEACON` | An access point announcing itself |
| `PROBE_RESP` | An access point answering a device's search |
| `PROBE_REQ` | A device searching for known networks |
| `DEAUTH` | A deauthentication / disassociation frame |
| `DATA` | A data frame (only the header details are read, never the content) |

4. **Queue:** captured frames are placed in a queue (up to 32 at a time) so the fast callback is never slowed down by sending data.
5. **Output:** the main `loop()` takes frames from the queue and turns each one into a **single line of JSON** with the fields `frame_type`, `src_mac`, `dst_mac`, `bssid`, `ssid`, `channel` and `rssi`. The line is sent to the Pico W over `Serial1` (115200 baud) and also printed on the USB serial monitor, which is useful for debugging.
6. **Channel hopping:** every 250 ms the ESP32-U switches to the next Wi-Fi channel (1 to 13), so it sees traffic on all channels over time.

`esp32_bridge.py` on the Pico currently uses the `BEACON`, `PROBE_RESP` and `PROBE_REQ` frames. `DEAUTH` and `DATA` frames are sent but not stored yet.

#### `public/`
**This is the front-end.** Everything the user sees in the browser lives here (HTML pages, CSS styles, client-side JavaScript, images). The Node.js server (`server.js`) serves this folder as static files, so opening the server address in a browser loads the interface from here. The file from `main.py` is sent to the database which sends it to this file which is then shown in the web-page.

#### `Prev-versions/`
An archive of earlier versions of the project. It is kept as documentation and process tracking. It is **not used** when running this tool.

---

### Back-end (Node.js)

#### `server.js`
The **main back-end file**. It starts the Node.js server, serves the front-end from `public/`, and handles requests between the front-end and the database (for example, sending the audit results to the browser).

#### `database.js`
Handles the **database logic** for the back-end: connecting to the database, creating tables, and reading/writing audit and scanner data. `server.js` uses this file whenever it needs to access stored data.

#### `package.json`
Describes the Node.js project: its name, the list of dependencies (installed with `npm install`) and the scripts used to start the server.

---

### Python side (scanner, bridge and interface)

> All four files in this section (`main.py`, `ui.py`, `esp32_bridge.py` and `config.py`) are **MicroPython** files that run **on the Raspberry Pi Pico W itself**, not on your computer.

#### `main.py`
The **main program of the Raspberry Pi Pico W**, written in **MicroPython**. This is the main file that contains the main part of the whole project: it ties `config.py`, `ui.py` and `esp32_bridge.py` together. It runs on the Pico itself and starts automatically when the Pico is powered.

When it starts, it shows `Initializing...` on the screen, connects to Wi-Fi with the login from `config.py`, and starts two background tasks: listening to the ESP32-U (`esp32_bridge.py`) and the LED animation (`ui.py`). After that it repeats a **scan cycle about every 4 seconds**:

1. **Level 1 scan:** scans the nearby Wi-Fi networks and records the name (SSID), MAC address (BSSID), security type, channel, signal strength (RSSI) and whether the network is hidden.
2. **Level 2 data:** collects the access points and client devices that the ESP32-U has sniffed in the meantime.
3. **Combine:** puts everything into **one JSON message** with `device_id`, `networks`, `esp32_sniffed_aps` and `sniffed_clients`.
4. **Upload:** sends the message to the Node.js server with `POST /api/scan` (`SERVER_IP` and `SERVER_PORT` from `config.py`). It tries twice and reconnects to Wi-Fi if the first attempt fails.
5. **Confirm:** when the server answers that the scan was saved, the ESP32 data buffers are cleared (so the same data is not sent twice) and the LEDs turn green.

If the program is stopped (Ctrl+C), the LEDs are turned off and the screen shows `Stopped`.

What the TFT screen shows while it runs:

| Screen message | Meaning |
|----------------|---------|
| `Initializing...` | The device is starting up (also shows the UART pins) |
| `Scanning #N` | Scan cycle N is running, with the number of devices sniffed so far |
| `Sending to DB...` | The results are being uploaded to the server |
| `DB #N Saved` | The server saved the scan as number N |
| `Wi-Fi Error` / `Server Error` / `Upload Failed` | Something went wrong while uploading |
| `Stopped` | The program was stopped |

#### `ui.py`
The **on-device interface of the Raspberry Pi Pico W**, written in **MicroPython**. It controls the two output components of the JOY-iT kit:
 
- **TFT screen (ST7735):** set up over SPI using the pins from `config.py`. The function `show_lcd(line1, line2)` clears the screen and prints up to two lines of text, which is how the scanner shows its current status on the device.
- **LEDs (NeoPixel):** the kit's LEDs are addressable NeoPixels. The background task `led_cycle()` runs the LEDs one after another in the order set by `LED_SEQUENCE` in `config.py`, as a loading animation. `set_color(rgb)` changes the animation colour (for example, to show a different scan state) and `clear_leds()` turns all LEDs off.

The LED animation uses `uasyncio`, so it keeps running in the background while the scanner does its work. `main.py` imports `ui.py` and uses these functions to show the scan status: the LEDs are **white** while a scan is running and turn **green** after a scan was saved to the database.

#### `esp32_bridge.py`
The **bridge between the ESP32-U sniffer and the Pico W**, written in **MicroPython**. It runs on the Pico itself and is imported by `main.py`. It receives what the ESP32-U sniffs over a **UART serial connection** (pins and speed set in `config.py`), keeps it in memory, and hands it to `main.py` when the next upload is built.

**How it works:**

- The ESP32-U sends its findings as **one JSON message per line**. The background task `listen_esp32()` reads the UART continuously, splits the incoming data into lines, and ignores any line that is incomplete or not valid JSON.
- Each message describes one captured Layer 2 (Wi-Fi management) frame, with its type, MAC addresses, network name, channel and signal strength (RSSI). Depending on the frame type, it is stored in one of two lists:

| Frame type from the ESP32-U | Stored as | What is kept |
|-----------------------------|-----------|--------------|
| `BEACON`, `PROBE_RESP` | **Sniffed access point** (identified by its BSSID) | Network name (SSID), channel, signal strength. If a network hides its name, the earlier name is kept, or `<Hidden Network>` if it was never seen. |
| `PROBE_REQ` | **Sniffed client device** (identified by its MAC address) | Signal strength and up to 5 network names the device has been searching for (its probed SSIDs) |

- To protect the Pico's limited memory, each list has a maximum size (`MAX_SNIFFED_APS` and `MAX_CLIENTS` in `config.py`). When a list is full, the oldest entry is removed to make room for a new one.

**Functions used by `main.py`:**

| Function | What it does |
|----------|--------------|
| `listen_esp32()` | Background task that reads and processes the data coming from the ESP32-U |
| `get_counts()` | Returns how many access points and client devices have been sniffed so far (shown on the TFT screen) |
| `export_lists()` | Returns the sniffed access points and client devices as lists, ready to be put into the JSON upload |
| `clear_buffers()` | Empties both lists. `main.py` calls it after the server confirms a scan was saved, so the same data is not sent twice |

#### `config.py`
Central **configuration** for the Pico W. Change values here instead of editing the main code:

- **Wi-Fi login:** `WIFI_SSID`, `WIFI_PASS`
- **Server address:** `SERVER_IP`, `SERVER_PORT`
- **Device name:** `DEVICE_ID`, the name this device uses when uploading
- **ESP32-U connection (UART):** `UART_ID`, `UART_BAUD`, `UART_TX`, `UART_RX`, `UART_RXBUF`
- **Memory limits for sniffed data:** `MAX_SNIFFED_APS`, `MAX_CLIENTS`
- **TFT screen and SPI:** `LCD_BL`, `LCD_RST`, `LCD_CE`, `LCD_DC`, `SPI_ID`, `SPI_BAUD`, `SPI_SCK`, `SPI_MOSI`, `SPI_MISO`
- **LEDs:** `LED_PIN`, `NUM_LEDS`, `LED_SEQUENCE`
- **`AUTH_MODES`:** translates the Wi-Fi security codes into readable names (for example for the Level 1 scan)

---

### Databases

#### `audit.db`
Database that stores the **audit results**.

#### `scanner.db`
Database that stores the **scanner data** collected during network scans.

---

### Other files

#### `.gitignore`
Lists the files and folders that Git should not track (for example `node_modules/` or temporary files).

#### `README.md`
This file: the main documentation of the project.

#### `README (information about the ...)`
An additional documentation file with more detailed information about a specific part of the project.

---

## Requirements

- **Node.js** (and npm) on the computer that runs the back-end
- A **JOY-iT RB-P-XPLR** kit (LEDs, TFT screen and breadboard are used)
- A **Raspberry Pi Pico W** running **MicroPython** firmware, for the basic (Level 1) network scanning
- The **ST7735 display driver** (`ST7735.py`) on the Pico W, since `ui.py` imports it (`machine`, `neopixel`, `uasyncio`, `network` and `ujson` are built into MicroPython)
- An **ESP32-U** for the deep (Level 2) sniffing and scanning
- A tool to upload `main.cpp` to the ESP32-U (for example the Arduino IDE or PlatformIO) and a tool to copy files to the Pico (for example Thonny or `mpremote`)
- A **Wi-Fi network** that both the Pico W and the computer running the server are connected to
- A modern web browser for the front-end

---

## Installation

```bash
# 1. Clone the repository
git clone <your-repository-url>
cd Network-Audit-Tool

# 2. Install the Node.js dependencies (back-end)
npm install
```

**3. Configure the Pico W.** Open `config.py` and set your Wi-Fi name and password, and the IP address and port of the computer that runs `server.js` (`SERVER_IP`, `SERVER_PORT`).

**4. Copy the Pico files.** Copy `main.py`, `ui.py`, `config.py`, `esp32_bridge.py` and the `ST7735.py` driver onto the Raspberry Pi Pico W.

**5. Flash the ESP32-U.** Upload `esp32-sniffer-file/main.cpp` to the ESP32-U.

**6. Wire it up.** Connect the ESP32-U to the Pico W over UART (see [ESP32-U to Pico W wiring](#esp32-u-to-pico-w-wiring)) and set the LED and TFT slide switches on the JOY-iT board to **ON**.

---

## Running the Project

**1. Start the back-end server**

```bash
node server.js
```

Then open the address shown in the terminal (for example `http://localhost:3000`) in your browser to see the front-end.

**2. Power the ESP32-U** (for example over USB). It starts sniffing right away and sends what it captures to the Pico W.

**3. Power the Pico W** (for example over USB). `main.py` starts automatically: the screen shows `Initializing...`, the Pico connects to Wi-Fi, and then it begins its scan cycles. Nothing needs to be run on the computer except the server.

**4. Watch the results.** After each successful upload the screen shows `DB #N Saved`, the LEDs turn green, and the new scan appears in the web front-end.

---

## Configuration

- **Pico W settings** (Wi-Fi, server address, UART, screen and LED pins): edit `config.py`
- **ESP32-U settings** (UART pins, baud rate, channel hopping speed): edit `setup()` (UART pins and baud rate) and `loop()` (channel hopping every 250 ms) in `esp32-sniffer-file/main.cpp` and re-upload it
- **Node.js settings and scripts:** edit `package.json` and the top of `server.js`

---

## Databases

| File | Used for |
|------|----------|
| `audit.db` | Stored audit results |
| `scanner.db` | Stored scanner data |

Database access from the Node.js side is handled by `database.js`.

---

## Working Video



https://github.com/user-attachments/assets/7b65bb81-15be-434c-b6ce-8a53a63f7477



---

## Previous Versions

Older versions of the tool are stored in `Prev-versions/`. They are only kept as a reference to show how the project evolved and are not part of the current build.

---

## Authors

- **Praful Sharma**: Pico W Firmware, front-end, Wire Harness, Prototyping, Debugging. [GitHub Profile](https://github.com/PrafulS22001)

- **Waltteri Jokinen**: ESP32-u Firmware, Back-end, Prototyping, debugging. [GitHub Profile](https://github.com/waltterijok)

---

## Notes

- `config.py` contains your Wi-Fi name and password. **Do not upload real credentials to a public repository**: replace them with placeholders before committing, or add `config.py` to `.gitignore`.
- The Pico W and the computer running `server.js` must be on the same network, and `SERVER_IP` in `config.py` must be the computer's IP address on that network.
- Make sure the ESP32, the computer and the network you are auditing are set up correctly before starting a scan.
- Only audit networks you own or have explicit permission to test.
