import network
import time

# 1. Initialize the Wi-Fi interface in Station mode (STA_IF)
wlan = network.WLAN(network.STA_IF)
wlan.active(True)

scan_count = 1
print("Scanning for available Wi-Fi networks...")

try:
    while True:
        print(f"\n ===== Scan #{scan_count} =====")
        
        # 2. Perform an active 802.11 beacon scan
        # wlan.scan() returns a list of tuples:
        # (ssid, bssid, channel, rssi, authmode, hidden)
        networks = wlan.scan()

        print(f"\nDiscovered {len(networks)} networks:\n")
        print(f"{'SSID':<22} | {'MAC Address (BSSID)':<17} | {'Channel':<7} | {'RSSI (dBm)':<8}")
        print("-" * 62)

        # 3. Parse and display each network payload
        for net in networks:
            ssid_raw, bssid_raw, channel, rssi, authmode, hidden = net
            
            # Decode SSID bytes to string (handle hidden networks with blank SSIDs)
            ssid = ssid_raw.decode('utf-8', 'ignore') if ssid_raw else "<Hidden Network>"
            
            # Convert raw 6-byte BSSID into standard MAC hex string (e.g. AA:BB:CC:DD:EE:FF)
            mac_address = ":".join(f"{b:02x}" for b in bssid_raw)
            
            # Print formatted row to serial terminal
            print(f"{ssid:<22} | {mac_address:<17} | {channel:<7} | {rssi:<8}")
            
        scan_count += 1
        print("\n Next scan in 5 seconds...(CTRL + C to stop)")
        time.sleep(5)
        
except KeyboardInterrupt:
    print("\n Scanner stopped")
