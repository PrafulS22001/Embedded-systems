const Database = require('better-sqlite3');
const path = require('path');

const DB_PATH = path.join(__dirname, 'audit.db');
const db = new Database(DB_PATH);

db.pragma('journal_mode = WAL');
db.pragma('foreign_keys = ON');

db.exec(`
    CREATE TABLE IF NOT EXISTS scans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id TEXT NOT NULL,
        scanner_type TEXT DEFAULT 'pico_w_ap',
        network_count INTEGER DEFAULT 0,
        packet_count INTEGER DEFAULT 0,
        scanned_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS networks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        scan_id INTEGER NOT NULL,
        ssid TEXT,
        mac TEXT NOT NULL,
        security TEXT DEFAULT 'UNKNOWN',
        channel INTEGER,
        rssi INTEGER,
        hidden INTEGER DEFAULT 0,
        FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS packets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        scan_id INTEGER NOT NULL,
        frame_type TEXT,
        src_mac TEXT,
        dst_mac TEXT,
        bssid TEXT,
        ssid TEXT,
        channel INTEGER,
        rssi INTEGER,
        FOREIGN KEY (scan_id) REFERENCES scans(id) ON DELETE CASCADE
    );

    CREATE INDEX IF NOT EXISTS idx_networks_scan_id ON networks(scan_id);
    CREATE INDEX IF NOT EXISTS idx_networks_mac ON networks(mac);
    CREATE INDEX IF NOT EXISTS idx_packets_scan_id ON packets(scan_id);
`);

console.log(`SQLite3 database created at: ${DB_PATH}`);

module.exports = db;