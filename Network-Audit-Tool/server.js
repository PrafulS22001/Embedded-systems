const express = require("express");
const Database = require("better-sqlite3");
const path = require("path");

const app = express();
const PORT = 3000;
const db = new Database(path.join(__dirname, "scanner.db"));

app.use(express.json({ limit: "1mb" }));
app.use(express.static("public"));

// Initialize SQLite schema
db.exec(`
  PRAGMA journal_mode = WAL;

  CREATE TABLE IF NOT EXISTS scans (
    scan_id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime'))
  );

  CREATE TABLE IF NOT EXISTS active_aps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES scans(scan_id) ON DELETE CASCADE,
    ssid TEXT,
    mac TEXT,
    security TEXT,
    channel INTEGER,
    rssi INTEGER,
    hidden INTEGER
  );

  CREATE TABLE IF NOT EXISTS esp32_sniffed_aps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES scans(scan_id) ON DELETE CASCADE,
    mac TEXT,
    ssid TEXT,
    channel INTEGER,
    rssi INTEGER
  );

  CREATE TABLE IF NOT EXISTS sniffed_clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES scans(scan_id) ON DELETE CASCADE,
    mac TEXT,
    probed_ssids TEXT,
    rssi INTEGER,
    seen_at TEXT DEFAULT (datetime('now', 'localtime'))
  );
`);

// Prepared statements for fast transactional inserts
const insertScan = db.prepare("INSERT INTO scans (device_id) VALUES (?)");
const insertActiveAp = db.prepare(`
  INSERT INTO active_aps (scan_id, ssid, mac, security, channel, rssi, hidden)
  VALUES (?, ?, ?, ?, ?, ?, ?)
`);
const insertPassiveAp = db.prepare(`
  INSERT INTO esp32_sniffed_aps (scan_id, mac, ssid, channel, rssi)
  VALUES (?, ?, ?, ?, ?)
`);
const insertClient = db.prepare(`
  INSERT INTO sniffed_clients (scan_id, mac, probed_ssids, rssi)
  VALUES (?, ?, ?, ?)
`);

const saveScanTransaction = db.transaction((deviceId, networks, passiveAps, clients) => {
  const scanId = Number(insertScan.run(deviceId).lastInsertRowid);

  for (const ap of networks) {
    insertActiveAp.run(
      scanId,
      ap.ssid || "<Hidden Network>",
      ap.mac || "",
      ap.security || "UNKNOWN",
      ap.channel ?? 0,
      ap.rssi ?? -100,
      ap.hidden ? 1 : 0
    );
  }

  for (const ap of passiveAps) {
    insertPassiveAp.run(
      scanId,
      ap.mac || "",
      ap.ssid || "<Hidden Network>",
      ap.channel ?? 0,
      ap.rssi ?? -100
    );
  }

  for (const client of clients) {
    insertClient.run(
      scanId,
      client.mac || "",
      JSON.stringify(Array.isArray(client.probed_ssids) ? client.probed_ssids : []),
      client.rssi ?? -100
    );
  }

  return scanId;
});

// Connected SSE browser clients
const sseClients = new Set();

function broadcastEvent(payload) {
  const frame = `data: ${JSON.stringify(payload)}\n\n`;
  for (const res of sseClients) {
    res.write(frame);
  }
}

// Endpoint called by Pico W main.py
app.post("/api/scan", (req, res) => {
  try {
    const {
      device_id = "PicoW_Scanner",
      networks = [],
      esp32_sniffed_aps = [],
      sniffed_clients = [],
    } = req.body || {};

    const scanId = saveScanTransaction(device_id, networks, esp32_sniffed_aps, sniffed_clients);
    const timestamp = new Date().toLocaleTimeString();

    broadcastEvent({
      scan_id: scanId,
      device_id,
      timestamp,
      networks,
      esp32_sniffed_aps,
      sniffed_clients,
    });

    // Must return { scan: { scan_id } } with 200 OK so Pico W clears its buffers
    res.status(200).json({ scan: { scan_id: scanId } });
  } catch (err) {
    console.error("[POST /api/scan Error]", err);
    res.status(500).json({ error: "Failed to save scan" });
  }
});

// Initial hydration endpoint when dashboard loads/refreshes
app.get("/api/latest", (req, res) => {
  const latestScan = db.prepare("SELECT * FROM scans ORDER BY scan_id DESC LIMIT 1").get();
  if (!latestScan) {
    return res.json({ scan: null, networks: [], esp32_sniffed_aps: [], recent_clients: [] });
  }

  const networks = db
    .prepare("SELECT ssid, mac, security, channel, rssi, hidden FROM active_aps WHERE scan_id = ?")
    .all(latestScan.scan_id);

  const esp32_sniffed_aps = db
    .prepare("SELECT mac, ssid, channel, rssi FROM esp32_sniffed_aps WHERE scan_id = ?")
    .all(latestScan.scan_id);

  const recent_clients = db
    .prepare("SELECT scan_id, mac, probed_ssids, rssi, seen_at FROM sniffed_clients ORDER BY id DESC LIMIT 60")
    .all()
    .map((row) => ({
      ...row,
      probed_ssids: JSON.parse(row.probed_ssids || "[]"),
    }));

  res.json({ scan: latestScan, networks, esp32_sniffed_aps, recent_clients });
});

// Live Server-Sent Events stream
app.get("/api/stream", (req, res) => {
  res.setHeader("Content-Type", "text/event-stream");
  res.setHeader("Cache-Control", "no-cache");
  res.setHeader("Connection", "keep-alive");
  res.flushHeaders();

  sseClients.add(res);
  req.on("close", () => sseClients.delete(res));
});

app.listen(PORT, "0.0.0.0", () => {
  console.log(`Scanner Dashboard running at http://0.0.0.0:${PORT}`);
});