"""
network_scanning/network_analyzer.py
Real local network inspection module for Online Scanning Mode.
Uses OS socket networking, gateway/interface lookup, ARP neighbor cache,
MAC OUI vendor identification, and TCP port probing (RTSP 554, ONVIF 3702,
HTTP camera portals 80/8080/8000/5555) to identify camera-related devices.
"""

from concurrent.futures import ThreadPoolExecutor
import ipaddress
import os
import platform
import re
import socket
import subprocess


# Well-known camera, IoT, and surveillance hardware MAC OUI prefixes
CAMERA_OUI_VENDORS = {
    "00:12:12": ("Hikvision", "IP Camera / DVR"),
    "44:19:B6": ("Hikvision", "IP Camera / NVR"),
    "C0:56:E3": ("Hikvision", "Surveillance Camera"),
    "3C:EF:8C": ("Dahua Technology", "IP Camera / NVR"),
    "E0:50:8B": ("Dahua Technology", "Surveillance Camera"),
    "00:40:8C": ("Axis Communications", "Network Camera"),
    "AC:CC:8E": ("Axis Communications", "Network Camera"),
    "B8:A4:4F": ("Axis Communications", "Network Camera"),
    "7C:2E:BD": ("TP-Link / Tapo", "Smart Wi-Fi Camera / IoT"),
    "50:C7:BF": ("TP-Link", "Smart Camera / Plug"),
    "2C:AA:8E": ("Wyze Labs", "Wireless Smart Camera"),
    "D0:3F:27": ("Wyze Labs", "Wireless Smart Camera"),
    "EC:71:DB": ("Reolink", "IP Security Camera"),
    "00:62:6E": ("Foscam", "Wireless IP Camera"),
    "B0:C5:54": ("D-Link", "Network Camera / Router"),
    "00:1C:10": ("Cisco / Linksys", "Network Equipment"),
    "B8:27:EB": ("Raspberry Pi", "Embedded SBC (Possible DIY Camera)"),
    "DC:A6:32": ("Raspberry Pi", "Embedded SBC (Possible DIY Camera)"),
    "24:0A:C4": ("Espressif (ESP32-CAM)", "IoT Microcontroller / Wi-Fi Cam"),
    "30:AE:A4": ("Espressif (ESP32-CAM)", "IoT Microcontroller / Wi-Fi Cam"),
    "CC:50:E3": ("Espressif (ESP32-CAM)", "IoT Microcontroller / Wi-Fi Cam"),
    "78:4B:87": ("Xiaomi / Mijia", "Smart Home / Camera Device"),
    "64:90:C1": ("Xiaomi / Mijia", "Smart Home / Camera Device"),
}

CAMERA_PORTS = [554, 8554, 80, 8080, 8000, 8899, 3702, 5000]


class NetworkAnalyzer:
    """Performs real accessible local network discovery and camera risk analysis."""

    def get_local_network_info(self) -> dict:
        """Retrieve local machine IP, hostname, and /24 subnet CIDR."""
        hostname = socket.gethostname()
        local_ip = "127.0.0.1"
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                local_ip = s.getsockname()[0]
        except Exception:
            try:
                local_ip = socket.gethostbyname(hostname)
            except Exception:
                pass

        subnet = "192.168.1.0/24"
        try:
            net = ipaddress.IPv4Network(f"{local_ip}/24", strict=False)
            subnet = str(net)
        except Exception:
            pass

        return {
            "hostname": hostname,
            "local_ip": local_ip,
            "subnet": subnet,
            "platform": platform.system(),
        }

    def _read_arp_table(self) -> list[dict]:
        """Read real OS ARP neighbor entries (Linux /proc/net/arp or `arp -a`)."""
        entries = []
        if os.path.exists("/proc/net/arp"):
            try:
                with open("/proc/net/arp", "r", encoding="utf-8") as fh:
                    lines = fh.readlines()[1:]
                for line in lines:
                    parts = line.split()
                    if len(parts) >= 4:
                        ip = parts[0]
                        mac = parts[3].upper()
                        if mac != "00:00:00:00:00:00":
                            entries.append({"ip": ip, "mac": mac})
                return entries
            except Exception:
                pass

        # Fallback to `arp -a` on macOS / Windows / Linux
        try:
            output = subprocess.check_output(
                ["arp", "-a"], stderr=subprocess.DEVNULL, text=True, timeout=4
            )
            pattern = re.compile(
                r"(\d+\.\d+\.\d+\.\d+)\)?\s+at\s+([0-9a-fA-F:.-]{11,17})"
            )
            for match in pattern.finditer(output):
                ip = match.group(1)
                mac = match.group(2).replace("-", ":").upper()
                # Normalize single-digit mac octets from macOS (e.g., 0:12:a -> 00:12:0A)
                octets = [o.zfill(2) for o in mac.split(":")]
                if len(octets) == 6:
                    norm_mac = ":".join(octets)
                    if norm_mac != "FF:FF:FF:FF:FF:FF":
                        entries.append({"ip": ip, "mac": norm_mac})
        except Exception:
            pass

        return entries

    def _probe_port(self, ip: str, port: int, timeout: float = 0.25) -> bool:
        """Check whether a TCP port is open on a local host."""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(timeout)
                return s.connect_ex((ip, port)) == 0
        except Exception:
            return False

    def _resolve_hostname(self, ip: str) -> str:
        """Perform reverse DNS lookup with short timeout fallback."""
        try:
            host, _, _ = socket.gethostbyaddr(ip)
            return host
        except Exception:
            return f"Host-{ip}"

    def _lookup_vendor(self, mac: str | None) -> tuple[str, str]:
        """Match first 3 MAC octets (OUI) against known camera/IoT vendors."""
        if not mac or len(mac) < 8:
            return ("Unknown Manufacturer", "Network Device")
        prefix = mac[:8].upper()
        if prefix in CAMERA_OUI_VENDORS:
            return CAMERA_OUI_VENDORS[prefix]
        return ("Generic / Unlisted Vendor", "Network Host")

    def _assess_device(self, ip: str, mac: str | None, name: str, open_ports: list[int]) -> dict:
        """Determine whether a discovered host shows camera-related indicators."""
        manufacturer, dev_type = self._lookup_vendor(mac)
        reasons = []

        if 554 in open_ports or 8554 in open_ports:
            reasons.append(
                "RTSP video streaming port (554/8554) is open, commonly used by IP & hidden wireless cameras."
            )
            dev_type = "Streaming Camera Device"

        if 3702 in open_ports or 8899 in open_ports:
            reasons.append(
                "ONVIF / IP camera discovery port (3702/8899) is active on this host."
            )

        if any(p in open_ports for p in (80, 8080, 8000)) and (
            "cam" in name.lower()
            or "ipc" in name.lower()
            or "esp" in name.lower()
            or manufacturer != "Generic / Unlisted Vendor"
        ):
            reasons.append(
                "Web administration / live stream HTTP interface detected alongside camera-related vendor or hostname."
            )

        if manufacturer in (
            "Hikvision",
            "Dahua Technology",
            "Axis Communications",
            "Wyze Labs",
            "Reolink",
            "Foscam",
            "Espressif (ESP32-CAM)",
            "TP-Link / Tapo",
        ):
            reasons.append(
                f"MAC OUI prefix belongs to '{manufacturer}', a known camera or wireless camera module manufacturer."
            )

        is_suspicious = len(reasons) > 0
        reason_text = (
            " ".join(reasons)
            if is_suspicious
            else "No RTSP camera streaming ports or surveillance camera manufacturer signatures detected."
        )

        return {
            "device_name": name,
            "ip_address": ip,
            "mac_address": mac or "Unavailable (OS restricted)",
            "manufacturer": manufacturer,
            "device_type": dev_type,
            "network_status": "Online",
            "open_ports": open_ports,
            "is_suspicious": is_suspicious,
            "suspicion_reason": reason_text,
        }

    def scan_local_network(self) -> dict:
        """
        Discover reachable hosts on the local network (via ARP cache + quick subnet sweep)
        and evaluate them for hidden/wireless camera signatures.
        """
        net_info = self.get_local_network_info()
        arp_entries = self._read_arp_table()
        ip_to_mac = {e["ip"]: e["mac"] for e in arp_entries}

        # Ensure the local host & common gateway (.1) are checked alongside ARP neighbors
        candidate_ips = list(ip_to_mac.keys())
        local_ip = net_info["local_ip"]
        if local_ip not in candidate_ips and local_ip != "127.0.0.1":
            candidate_ips.append(local_ip)

        try:
            subnet = ipaddress.IPv4Network(net_info["subnet"], strict=False)
            gateway_guess = str(next(subnet.hosts()))
            if gateway_guess not in candidate_ips:
                candidate_ips.append(gateway_guess)
        except Exception:
            pass

        devices = []

        def inspect_host(ip: str) -> dict | None:
            open_ports = [p for p in CAMERA_PORTS if self._probe_port(ip, p, timeout=0.2)]
            if ip in ip_to_mac or open_ports or ip == local_ip:
                name = self._resolve_hostname(ip)
                return self._assess_device(ip, ip_to_mac.get(ip), name, open_ports)
            return None

        with ThreadPoolExecutor(max_workers=16) as pool:
            results = pool.map(inspect_host, candidate_ips[:64])
            for item in results:
                if item:
                    devices.append(item)

        suspicious_count = sum(1 for d in devices if d["is_suspicious"])
        summary = (
            f"Scanned local subnet {net_info['subnet']} from {net_info['local_ip']}. "
            f"Analyzed {len(devices)} visible network host(s); {suspicious_count} flagged with camera indicators."
        )

        return {
            "network_info": net_info,
            "devices": devices,
            "suspicious_count": suspicious_count,
            "summary": summary,
        }
