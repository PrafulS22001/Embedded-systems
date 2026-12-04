from machine import Pin, UART
import uasyncio as asyncio
import ujson
import config

esp_uart = UART(
    config.UART_ID,
    baudrate=config.UART_BAUD,
    tx=Pin(config.UART_TX),
    rx=Pin(config.UART_RX),
    rxbuf=config.UART_RXBUF,
)

sniffed_aps = {}      # bssid -> {"ssid": str, "channel": int, "rssi": int}
sniffed_clients = {}  # src_mac -> {"probes": list, "rssi": int}


def handle_esp32_packet(pkt):
    ftype = pkt.get("frame_type", "")
    src = pkt.get("src_mac", "")
    bssid = pkt.get("bssid", "")
    ssid = pkt.get("ssid", "")
    channel = pkt.get("channel", 0)
    rssi = pkt.get("rssi", -100)

    if ftype in ("BEACON", "PROBE_RESP") and bssid:
        if bssid not in sniffed_aps and len(sniffed_aps) >= config.MAX_SNIFFED_APS:
            sniffed_aps.pop(next(iter(sniffed_aps)))
        prev_ssid = sniffed_aps.get(bssid, {}).get("ssid", "")
        sniffed_aps[bssid] = {
            "ssid": ssid if ssid else (prev_ssid or "<Hidden Network>"),
            "channel": channel,
            "rssi": rssi,
        }

    elif ftype == "PROBE_REQ" and src:
        if src not in sniffed_clients and len(sniffed_clients) >= config.MAX_CLIENTS:
            sniffed_clients.pop(next(iter(sniffed_clients)))
        entry = sniffed_clients.get(src, {"probes": [], "rssi": rssi})
        if ssid and ssid not in entry["probes"] and len(entry["probes"]) < 5:
            entry["probes"].append(ssid)
        entry["rssi"] = rssi
        sniffed_clients[src] = entry


async def listen_esp32():
    rx_buffer = bytearray()
    while True:
        if esp_uart.any():
            chunk = esp_uart.read()
            if chunk:
                rx_buffer.extend(chunk)
                while b"\n" in rx_buffer:
                    line, _, remainder = rx_buffer.partition(b"\n")
                    rx_buffer = bytearray(remainder)
                    try:
                        text = line.decode("utf-8").strip()
                        if text.startswith("{") and text.endswith("}"):
                            handle_esp32_packet(ujson.loads(text))
                    except (ValueError, UnicodeError):
                        pass
        await asyncio.sleep_ms(10)


def get_counts():
    return len(sniffed_aps), len(sniffed_clients)


def export_lists():
    esp_ap_list = [
        {"mac": bssid, "ssid": info["ssid"], "channel": info["channel"], "rssi": info["rssi"]}
        for bssid, info in sniffed_aps.items()
    ]
    client_list = [
        {"mac": mac, "probed_ssids": info["probes"], "rssi": info["rssi"]}
        for mac, info in sniffed_clients.items()
    ]
    return esp_ap_list, client_list


def clear_buffers():
    sniffed_clients.clear()
    sniffed_aps.clear()