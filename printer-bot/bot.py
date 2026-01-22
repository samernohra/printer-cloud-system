"""
UNIVERSAL PRINTER MONITORING BOT
Automatically discovers ALL printers on network and uploads to cloud
Works with ANY printer brand (Konica, Sharp, Canon, HP, Xerox, Ricoh, etc.)
"""
import configparser
import json
import time
import sys
import os
import socket
import threading
import subprocess
import platform
import re
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from pysnmp.hlapi import *
import logging

# ==================== SETUP LOGGING ====================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('printer_bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ==================== UNIVERSAL OID DATABASE ====================
# These are STANDARD OIDs that work with MOST printers
UNIVERSAL_OIDS = {
    # System Information
    "sysName": "1.3.6.1.2.1.1.5.0",            # Printer Name
    "sysDescr": "1.3.6.1.2.1.1.1.0",           # Description/Model
    "sysLocation": "1.3.6.1.2.1.1.6.0",        # Location
    "sysContact": "1.3.6.1.2.1.1.4.0",         # Contact
    
    # Printer MIB (RFC 3805)
    "prtGeneralSerialNumber": "1.3.6.1.2.1.43.5.1.1.17.1",      # Serial Number
    "prtGeneralCounter": "1.3.6.1.2.1.43.10.2.1.4.1.1",        # Total Pages
    
    # Toner Levels (Standard)
    "tonerBlackLevel": "1.3.6.1.2.1.43.11.1.1.9.1.1",          # Black Toner %
    "tonerCyanLevel": "1.3.6.1.2.1.43.11.1.1.9.1.2",           # Cyan Toner %
    "tonerMagentaLevel": "1.3.6.1.2.1.43.11.1.1.9.1.3",        # Magenta Toner %
    "tonerYellowLevel": "1.3.6.1.2.1.43.11.1.1.9.1.4",         # Yellow Toner %
    
    # Supply Names
    "supplyBlackName": "1.3.6.1.2.1.43.11.1.1.6.1.1",          # Black Supply Name
    "supplyCyanName": "1.3.6.1.2.1.43.11.1.1.6.1.2",           # Cyan Supply Name
    "supplyMagentaName": "1.3.6.1.2.1.43.11.1.1.6.1.3",        # Magenta Supply Name
    "supplyYellowName": "1.3.6.1.2.1.43.11.1.1.6.1.4",         # Yellow Supply Name
    
    # Drum Levels
    "drumBlackLevel": "1.3.6.1.2.1.43.11.1.1.9.1.5",           # Black Drum %
    "drumCyanLevel": "1.3.6.1.2.1.43.11.1.1.9.1.6",            # Cyan Drum %
    "drumMagentaLevel": "1.3.6.1.2.1.43.11.1.1.9.1.7",         # Magenta Drum %
    "drumYellowLevel": "1.3.6.1.2.1.43.11.1.1.9.1.8",          # Yellow Drum %
    
    # Waste Toner
    "wasteTonerLevel": "1.3.6.1.2.1.43.11.1.1.9.1.9",          # Waste Toner %
    
    # Printer Status
    "prtConsoleDisplayBuffer": "1.3.6.1.2.1.43.16.5.1.2.1.1",  # Display Message
}

# ==================== BRAND-SPECIFIC OIDs (from your discovery) ====================
BRAND_OIDS = {
    # Konica Minolta Specific
    "KONICA": {
        "bw_counter": [
            "1.3.6.1.4.1.18334.1.1.1.5.7.2.2.1.5.1.2",  # Print Counter Black
            "1.3.6.1.4.1.18334.1.1.1.5.7.2.2.1.5.1.1",  # Copy Counter Black
        ],
        "color_counter": [
            "1.3.6.1.4.1.18334.1.1.1.5.7.2.2.1.5.2.2",  # Print Counter Full Color
            "1.3.6.1.4.1.18334.1.1.1.5.7.2.2.1.5.2.1",  # Copy Counter Full Color
        ]
    },
    
    # Sharp Specific
    "SHARP": {
        "bw_counter": [
            "1.3.6.1.4.1.2385.1.1.19.2.1.3.5.4.61",  # Black & White Counter
        ],
        "color_counter": [
            "1.3.6.1.4.1.2385.1.1.19.2.1.3.5.4.63",  # Full Color Counter
        ]
    },
    
    # Canon Specific
    "CANON": {
        "bw_counter": [
            "1.3.6.1.4.1.1602.1.11.1.3.1.4.102",  # Counter 102 (usually B/W)
            "1.3.6.1.4.1.1602.1.11.1.3.1.4.109",  # Counter 109
        ],
        "color_counter": [
            "1.3.6.1.4.1.1602.1.11.1.3.1.4.112",  # Counter 112 (usually Color)
            "1.3.6.1.4.1.1602.1.11.1.3.1.4.124",  # Counter 124
        ],
        "serial_number": "1.3.6.1.4.1.1602.1.2.1.4.0"
    }
}

# ==================== CONFIGURATION ====================
class Config:
    def __init__(self):
        self.config = configparser.ConfigParser()
        
        # Default configuration
        self.config['DEFAULT'] = {
            'cloud_url': 'http://localhost:8000',
            'api_token': '',
            'bot_id': '',
            'site_id': '',
            'scan_interval': '300',  # 5 minutes
            'scan_mode': 'balanced',
            'network_range': '192.168.1.0/24',
            'snmp_community': 'public',
            'snmp_communities': 'public,private',
            'snmp_timeout': '2',
            'snmp_retries': '1',
            'snmp_versions': '2c,1',
            'snmp_discovery_timeout': '0.8',
            'snmp_discovery_retries': '0',
            'probe_ports': '9100,515,631',
            'probe_timeout_ms': '200',
            'ping_timeout_ms': '300',
            'max_threads': '50',
            'auto_register': 'true'
        }
        
        # Try to load existing config
        if os.path.exists('config.ini'):
            self.config.read('config.ini')
            logger.info("Configuration loaded from config.ini")
        else:
            logger.info("No config.ini found, using defaults")
    
    def get(self, section, key):
        try:
            return self.config.get(section, key)
        except:
            return self.config.get('DEFAULT', key)
    
    def set(self, section, key, value):
        if not self.config.has_section(section):
            self.config.add_section(section)
        self.config.set(section, key, value)
    
    def save(self):
        with open('config.ini', 'w') as f:
            self.config.write(f)
        logger.info("Configuration saved to config.ini")

config = Config()

# ==================== CONFIG HELPERS ====================
def parse_csv(value):
    return [item.strip() for item in value.split(',') if item.strip()]

def network_range_from_ip(ip):
    if not ip:
        return None
    ip_parts = ip.split('.')
    if len(ip_parts) != 4:
        return None
    return '.'.join(ip_parts[:3]) + '.0/24'

def get_local_ip():
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        local_ip = sock.getsockname()[0]
        sock.close()
        return local_ip
    except Exception as e:
        logger.debug(f"Could not auto-detect local IP: {e}")
        return None

def detect_network_range():
    local_ip = get_local_ip()
    return network_range_from_ip(local_ip)

def get_all_network_ranges():
    networks = []
    local_ip = get_local_ip()
    if local_ip:
        network_range = network_range_from_ip(local_ip)
        if network_range:
            networks.append(network_range)

    try:
        if platform.system() == "Windows":
            result = subprocess.run(['ipconfig'], capture_output=True, text=True, timeout=5)
            matches = re.findall(r'IPv4 Address[.\s]*:\s*(\d+\.\d+\.\d+\.\d+)', result.stdout)
            for ip in matches:
                if ip.startswith('127.') or ip.startswith('169.254.'):
                    continue
                network_range = network_range_from_ip(ip)
                if network_range and network_range not in networks:
                    networks.append(network_range)
        else:
            result = None
            try:
                result = subprocess.run(['ip', '-4', 'addr'], capture_output=True, text=True, timeout=5)
                matches = re.findall(r'inet (\d+\.\d+\.\d+\.\d+)', result.stdout)
            except Exception:
                matches = []
            if not matches:
                try:
                    result = subprocess.run(['ifconfig'], capture_output=True, text=True, timeout=5)
                    matches = re.findall(r'inet (\d+\.\d+\.\d+\.\d+)', result.stdout)
                except Exception:
                    matches = []
            for ip in matches:
                if ip.startswith('127.') or ip.startswith('169.254.'):
                    continue
                network_range = network_range_from_ip(ip)
                if network_range and network_range not in networks:
                    networks.append(network_range)
    except Exception as e:
        logger.debug(f"Could not detect additional networks: {e}")

    return networks

def get_networks_to_scan():
    configured_range = config.get('NETWORK', 'network_range')
    networks = get_all_network_ranges()

    if configured_range and configured_range not in networks:
        if not networks or configured_range.strip() not in ['192.168.1.0/24', '']:
            networks.insert(0, configured_range)

    if not networks:
        detected = detect_network_range()
        if detected:
            networks = [detected]
        elif configured_range:
            networks = [configured_range]

    seen = set()
    ordered = []
    for net in networks:
        if net and net not in seen:
            seen.add(net)
            ordered.append(net)
    return ordered

def get_scan_mode():
    mode = (config.get('SCAN', 'scan_mode') or 'balanced').strip().lower()
    if mode not in ['fast', 'balanced', 'exhaustive']:
        return 'balanced'
    return mode

def get_snmp_versions():
    raw = config.get('SNMP', 'snmp_versions')
    models = []
    for item in parse_csv(raw or ''):
        if item.lower() in ['2c', 'v2c', '2']:
            models.append(1)
        elif item.lower() in ['1', 'v1']:
            models.append(0)
    if not models:
        models = [1, 0]
    return models

def get_snmp_communities():
    raw = config.get('SNMP', 'snmp_communities')
    communities = parse_csv(raw or '')
    default = config.get('SNMP', 'snmp_community')
    if default and default not in communities:
        communities.insert(0, default)
    if not communities:
        communities = ['public']
    return list(dict.fromkeys([c for c in communities if c]))

def get_probe_ports():
    raw = config.get('SCAN', 'probe_ports')
    ports = []
    for item in parse_csv(raw or ''):
        try:
            port = int(item)
        except ValueError:
            continue
        if 1 <= port <= 65535:
            ports.append(port)
    return ports

def normalize_snmp_value(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    lower_text = text.lower()
    if lower_text.startswith('no such') or lower_text in ['nosuchobject', 'nosuchinstance']:
        return None
    return text

def ping_host(ip, timeout_ms):
    try:
        timeout_ms = int(timeout_ms)
    except (TypeError, ValueError):
        timeout_ms = 300
    if timeout_ms <= 0:
        return False
    system = platform.system()
    try:
        if system == "Windows":
            command = ["ping", "-n", "1", "-w", str(timeout_ms), ip]
        else:
            timeout_s = max(1, int(round(timeout_ms / 1000.0)))
            command = ["ping", "-c", "1", "-W", str(timeout_s), ip]
        result = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return result.returncode == 0
    except Exception as e:
        logger.debug(f"Ping failed for {ip}: {e}")
        return False

def probe_ports_open(ip, ports, timeout_ms):
    try:
        timeout_s = float(timeout_ms) / 1000.0
    except (TypeError, ValueError):
        timeout_s = 0.2
    for port in ports:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout_s)
            if sock.connect_ex((ip, port)) == 0:
                sock.close()
                return True
            sock.close()
        except Exception:
            continue
    return False

def host_is_candidate(ip):
    ports = get_probe_ports()
    probe_timeout_ms = config.get('SCAN', 'probe_timeout_ms')
    ping_timeout_ms = config.get('SCAN', 'ping_timeout_ms')
    if ports and probe_ports_open(ip, ports, probe_timeout_ms):
        return True
    return ping_host(ip, ping_timeout_ms)

# ==================== SNMP HELPER FUNCTIONS ====================
def snmp_get(ip, oid, community=None, timeout=2, retries=1, mp_model=None, return_model=False):
    """Get a single SNMP value from printer"""
    if community is None:
        community = config.get('SNMP', 'snmp_community')
    mp_models = [mp_model] if mp_model is not None else get_snmp_versions()

    for model in mp_models:
        try:
            iterator = getCmd(
                SnmpEngine(),
                CommunityData(community, mpModel=model),
                UdpTransportTarget((ip, 161), timeout=timeout, retries=retries),
                ContextData(),
                ObjectType(ObjectIdentity(oid))
            )

            errorIndication, errorStatus, errorIndex, varBinds = next(iterator)

            if errorIndication or errorStatus:
                continue
            for varBind in varBinds:
                value = normalize_snmp_value(varBind[1])
                if value is not None:
                    return (value, model) if return_model else value
        except Exception as e:
            logger.debug(f"SNMP exception on {ip} (v{model}): {e}")
            continue

    return (None, None) if return_model else None

def snmp_get_multi(ip, oids, community=None, timeout=2, retries=1, mp_model=None, return_model=False):
    """Get multiple SNMP values in a single request"""
    if community is None:
        community = config.get('SNMP', 'snmp_community')
    mp_models = [mp_model] if mp_model is not None else get_snmp_versions()

    for model in mp_models:
        results = {oid: None for oid in oids}
        try:
            iterator = getCmd(
                SnmpEngine(),
                CommunityData(community, mpModel=model),
                UdpTransportTarget((ip, 161), timeout=timeout, retries=retries),
                ContextData(),
                *[ObjectType(ObjectIdentity(oid)) for oid in oids]
            )

            errorIndication, errorStatus, errorIndex, varBinds = next(iterator)

            if errorIndication or errorStatus:
                continue
            for varBind in varBinds:
                oid_str = str(varBind[0])
                value = normalize_snmp_value(varBind[1])
                if oid_str in results:
                    results[oid_str] = value
            return (results, model) if return_model else results
        except Exception as e:
            logger.debug(f"SNMP exception on {ip} (v{model}): {e}")
            continue

    empty = {oid: None for oid in oids}
    return (empty, None) if return_model else empty

def snmp_get_bulk(ip, oids, community=None, timeout=2, retries=1, mp_model=None):
    """Get multiple SNMP values efficiently"""
    return snmp_get_multi(ip, oids, community, timeout, retries, mp_model=mp_model)

def discover_printer(ip):
    """Discover if device is a printer and get basic info"""
    scan_mode = get_scan_mode()
    is_candidate = True
    if scan_mode in ['fast', 'balanced']:
        is_candidate = host_is_candidate(ip)
        if not is_candidate and scan_mode == 'fast':
            return None

    # Use separate discovery timeout for faster scans
    try:
        discovery_timeout = float(config.get('SNMP', 'snmp_discovery_timeout'))
    except (TypeError, ValueError):
        discovery_timeout = float(config.get('SNMP', 'snmp_timeout'))
    try:
        discovery_retries = int(config.get('SNMP', 'snmp_discovery_retries'))
    except (TypeError, ValueError):
        discovery_retries = 0

    communities_to_try = get_snmp_communities()
    if scan_mode == 'balanced' and not is_candidate:
        communities_to_try = communities_to_try[:1]
        discovery_timeout = min(discovery_timeout, 0.5)

    sys_descr = None
    sys_name = None
    printer_mib = None
    working_community = None
    working_mp_model = None

    oids_to_try = [
        UNIVERSAL_OIDS["sysDescr"],
        UNIVERSAL_OIDS["sysName"],
        UNIVERSAL_OIDS["prtGeneralCounter"]
    ]

    for community in communities_to_try:
        values, mp_model = snmp_get_multi(
            ip,
            oids_to_try,
            community=community,
            timeout=discovery_timeout,
            retries=discovery_retries,
            return_model=True
        )
        sys_descr = values.get(UNIVERSAL_OIDS["sysDescr"])
        sys_name = values.get(UNIVERSAL_OIDS["sysName"])
        printer_mib = values.get(UNIVERSAL_OIDS["prtGeneralCounter"])
        if sys_descr or sys_name or printer_mib:
            working_community = community
            working_mp_model = mp_model
            break

    if not sys_descr and not sys_name and not printer_mib:
        return None

    if not working_community:
        working_community = config.get('SNMP', 'snmp_community')

    detected_brand = 'Unknown'
    if sys_descr:
        desc = sys_descr.upper()
        for brand in ['KONICA', 'SHARP', 'CANON', 'HP', 'XEROX', 'RICOH', 'BROTHER', 'KYOCERA', 'EPSON', 'LEXMARK', 'MINOLTA', 'OKI', 'PANASONIC', 'SAMSUNG', 'TOSHIBA', 'FUJI', 'MURATEC', 'DELL']:
            if brand in desc:
                detected_brand = brand
                break
    elif sys_name:
        name = sys_name.upper()
        for brand in ['KONICA', 'SHARP', 'CANON', 'HP', 'XEROX', 'RICOH', 'BROTHER', 'KYOCERA', 'EPSON', 'LEXMARK', 'MINOLTA']:
            if brand in name:
                detected_brand = brand
                break

    serial_oid = UNIVERSAL_OIDS["prtGeneralSerialNumber"]
    if detected_brand == "CANON" and "serial_number" in BRAND_OIDS.get("CANON", {}):
        serial_oid = BRAND_OIDS["CANON"]["serial_number"]

    printer_info = {
        'ip': ip,
        'sysName': sys_name or snmp_get(ip, UNIVERSAL_OIDS["sysName"], working_community, timeout=discovery_timeout, retries=discovery_retries, mp_model=working_mp_model),
        'sysDescr': sys_descr or snmp_get(ip, UNIVERSAL_OIDS["sysDescr"], working_community, timeout=discovery_timeout, retries=discovery_retries, mp_model=working_mp_model),
        'serial': snmp_get(ip, serial_oid, working_community, timeout=discovery_timeout, retries=discovery_retries, mp_model=working_mp_model),
        'total_pages': printer_mib or snmp_get(ip, UNIVERSAL_OIDS["prtGeneralCounter"], working_community, timeout=discovery_timeout, retries=discovery_retries, mp_model=working_mp_model),
        'status': 'online',
        'community': working_community,
        'snmp_mp_model': working_mp_model
    }

    if printer_info['sysDescr']:
        desc = printer_info['sysDescr'].upper()
        printer_info['brand'] = detected_brand
        printer_info['model'] = printer_info['sysDescr']
        if detected_brand == 'Unknown':
            for brand in ['KONICA', 'SHARP', 'CANON', 'HP', 'XEROX', 'RICOH', 'BROTHER', 'KYOCERA', 'EPSON', 'LEXMARK', 'MINOLTA', 'OKI', 'PANASONIC', 'SAMSUNG', 'TOSHIBA', 'FUJI', 'MURATEC', 'DELL']:
                if brand in desc:
                    printer_info['brand'] = brand
                    break
    elif printer_info['sysName']:
        name = printer_info['sysName'].upper()
        printer_info['brand'] = detected_brand
        printer_info['model'] = printer_info['sysName']
        if detected_brand == 'Unknown':
            for brand in ['KONICA', 'SHARP', 'CANON', 'HP', 'XEROX', 'RICOH', 'BROTHER', 'KYOCERA', 'EPSON', 'LEXMARK', 'MINOLTA']:
                if brand in name:
                    printer_info['brand'] = brand
                    break

    logger.info(f"✓ Discovered: {printer_info.get('brand', 'Unknown')} {printer_info.get('model', 'Printer')[:30]} at {ip} (community: {working_community})")
    return printer_info

def get_printer_details(printer_info):
    """Get detailed information from discovered printer"""
    ip = printer_info['ip']
    brand = printer_info.get('brand', '').upper()
    community = printer_info.get('community')
    mp_model = printer_info.get('snmp_mp_model')
    try:
        snmp_timeout = float(config.get('SNMP', 'snmp_timeout'))
    except (TypeError, ValueError):
        snmp_timeout = 2
    try:
        snmp_retries = int(config.get('SNMP', 'snmp_retries'))
    except (TypeError, ValueError):
        snmp_retries = 1
    
    details = printer_info.copy()
    
    # Get toner levels
    toner_keys = ['tonerBlackLevel', 'tonerCyanLevel', 'tonerMagentaLevel', 'tonerYellowLevel']
    for key in toner_keys:
        oid = UNIVERSAL_OIDS.get(key)
        if oid:
            value = snmp_get(ip, oid, community=community, timeout=snmp_timeout, retries=snmp_retries, mp_model=mp_model)
            if value and value.isdigit():
                details[key.replace('Level', '')] = int(value)
    
    # Try to get B/W and Color counters
    details['bw_pages'] = 0
    details['color_pages'] = 0
    
    # Try brand-specific counters first
    if brand in BRAND_OIDS:
        for bw_oid in BRAND_OIDS[brand].get('bw_counter', []):
            value = snmp_get(ip, bw_oid, community=community, timeout=snmp_timeout, retries=snmp_retries, mp_model=mp_model)
            if value and value.isdigit():
                details['bw_pages'] = int(value)
                break
        
        for color_oid in BRAND_OIDS[brand].get('color_counter', []):
            value = snmp_get(ip, color_oid, community=community, timeout=snmp_timeout, retries=snmp_retries, mp_model=mp_model)
            if value and value.isdigit():
                details['color_pages'] = int(value)
                break
    
    # If brand-specific didn't work, try to estimate from total
    if details['bw_pages'] == 0 and details['color_pages'] == 0:
        total = details.get('total_pages')
        if total and total.isdigit():
            total_int = int(total)
            # Estimate: assume 70% B/W, 30% Color (common ratio)
            details['bw_pages'] = int(total_int * 0.7)
            details['color_pages'] = int(total_int * 0.3)
    
    # Get other supplies if available
    for key, oid in UNIVERSAL_OIDS.items():
        if 'Level' in key and key not in toner_keys:
            value = snmp_get(ip, oid, community=community, timeout=snmp_timeout, retries=snmp_retries, mp_model=mp_model)
            if value and value.isdigit():
                details[key] = int(value)
    
    # Add timestamp
    details['last_seen'] = datetime.now().isoformat()
    
    return details

# ==================== NETWORK SCANNING ====================
def scan_network_range(network_range):
    """Scan network range for printers - OPTIMIZED with progress reporting"""
    printers = []
    
    # Parse network range
    if not network_range:
        logger.warning("No network range provided for scanning")
        return printers
    base_ip = network_range.split('/')[0].strip()
    ip_parts = base_ip.split('.')
    if len(ip_parts) != 4:
        logger.warning(f"Invalid network range: {network_range}")
        return printers
    if '/' in network_range and not network_range.endswith('/24'):
        logger.info(f"Note: scanning /24 segment of {network_range}")
    base_network = '.'.join(ip_parts[:3])
    
    # Get scan range from config or use full range
    max_threads = int(config.get('SCAN', 'max_threads'))
    scan_mode = get_scan_mode()
    
    logger.info(f"🔍 Scanning network: {base_network}.1-254 (mode: {scan_mode}, threads: {max_threads})")
    start_time = time.time()
    
    # Use threading for faster scanning
    with ThreadPoolExecutor(max_workers=max_threads) as executor:
        futures = {}
        
        # Scan range 1-254
        for last_octet in range(1, 255):
            ip = f"{base_network}.{last_octet}"
            futures[executor.submit(discover_printer, ip)] = ip
        
        # Collect results with progress reporting
        completed = 0
        for future in as_completed(futures):
            completed += 1
            result = future.result()
            if result:
                printers.append(result)
            
            # Progress update every 25 IPs
            if completed % 25 == 0:
                elapsed = time.time() - start_time
                rate = completed / elapsed if elapsed > 0 else 0
                remaining = (254 - completed) / rate if rate > 0 else 0
                logger.info(f"⏳ Progress: {completed}/254 IPs scanned ({len(printers)} printers found) | ETA: {remaining:.0f}s")
    
    elapsed = time.time() - start_time
    logger.info(f"✅ Scan complete: Found {len(printers)} printers in {elapsed:.1f} seconds")
    return printers

# ==================== CLOUD COMMUNICATION ====================
def register_bot():
    """Register this bot with cloud server"""
    cloud_url = config.get('CLOUD', 'cloud_url')
    
    # Check if already registered
    bot_id = config.get('BOT', 'bot_id')
    api_token = config.get('BOT', 'api_token')
    
    if bot_id and api_token:
        logger.info("Bot already registered")
        return True
    
    # Prepare registration data
    registration_data = {
        "site_name": socket.gethostname(),
        "customer_name": "Auto-Discovered Network",
        "location": "Unknown",
        "contact_email": None
    }
    
    try:
        response = requests.post(
            f"{cloud_url}/api/register",
            json=registration_data,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                # Save credentials
                config.set('BOT', 'bot_id', data['bot_id'])
                config.set('BOT', 'site_id', data['site_id'])
                config.set('BOT', 'api_token', data['api_token'])
                config.save()
                
                logger.info(f"Bot registered successfully: {data['bot_id']}")
                return True
        
        logger.error(f"Registration failed: {response.text}")
        return False
        
    except Exception as e:
        logger.error(f"Registration error: {e}")
        return False

def upload_printer_data(printer_data):
    """Upload printer data to cloud server"""
    cloud_url = config.get('CLOUD', 'cloud_url')
    api_token = config.get('BOT', 'api_token')
    bot_id = config.get('BOT', 'bot_id')
    site_id = config.get('BOT', 'site_id')
    
    if not api_token:
        logger.error("No API token. Register bot first.")
        return False
    
    # Prepare data for cloud API
    upload_data = {
        "bot_id": bot_id,
        "site_id": site_id,
        "ip": printer_data['ip'],
        "brand": printer_data.get('brand', 'Unknown'),
        "model": printer_data.get('model', 'Unknown Printer'),
        "serial": printer_data.get('serial', 'N/A'),
        "total_pages": int(printer_data.get('total_pages', 0) or 0),
        "bw_pages": printer_data.get('bw_pages', 0),
        "color_pages": printer_data.get('color_pages', 0),
        "toner_black": printer_data.get('tonerBlack', 100),
        "toner_cyan": printer_data.get('tonerCyan', 100),
        "toner_magenta": printer_data.get('tonerMagenta', 100),
        "toner_yellow": printer_data.get('tonerYellow', 100),
        "status": printer_data.get('status', 'online'),
        "last_seen": printer_data.get('last_seen', datetime.now().isoformat())
    }
    
    try:
        response = requests.post(
            f"{cloud_url}/api/upload",
            json=upload_data,
            headers={
                "Authorization": f"Bearer {api_token}",
                "Content-Type": "application/json"
            },
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                logger.info(f"Uploaded data for {printer_data['ip']}")
                return True
        
        logger.warning(f"Upload failed for {printer_data['ip']}: {response.text}")
        return False
        
    except Exception as e:
        logger.error(f"Upload error for {printer_data['ip']}: {e}")
        return False

def save_discovery_cache(printers):
    """Save discovered printers to cache file"""
    cache_data = {
        'last_discovery': datetime.now().isoformat(),
        'printers_found': len(printers),
        'printers': printers
    }
    
    with open('oid_cache.json', 'w') as f:
        json.dump(cache_data, f, indent=2, default=str)
    
    logger.info(f"Discovery cache saved: {len(printers)} printers")

def load_discovery_cache():
    """Load previously discovered printers from cache"""
    if os.path.exists('oid_cache.json'):
        try:
            with open('oid_cache.json', 'r') as f:
                cache_data = json.load(f)
            
            # Check if cache is recent (less than 24 hours old)
            last_discovery = datetime.fromisoformat(cache_data['last_discovery'])
            if (datetime.now() - last_discovery).total_seconds() < 86400:
                logger.info(f"Loaded {len(cache_data['printers'])} printers from cache")
                return cache_data['printers']
        except Exception as e:
            logger.warning(f"Could not load cache: {e}")
    
    return []

# ==================== MAIN BOT LOGIC ====================
def main_loop():
    """Main monitoring loop"""
    logger.info("=" * 60)
    logger.info("PRINTER MONITORING BOT STARTING")
    logger.info("=" * 60)
    
    # Register with cloud if needed
    if config.get('BOT', 'auto_register') == 'true':
        if not register_bot():
            logger.warning("Registration failed, will retry later")
    
    # Load cached printers or scan network
    printers = load_discovery_cache()
    
    scan_interval = int(config.get('SCAN', 'scan_interval'))
    
    while True:
        try:
            # If no cached printers, scan network
            if not printers:
                logger.info("Starting network scan...")
                networks = get_networks_to_scan()
                if networks:
                    logger.info(f"Networks to scan: {', '.join(networks)}")
                else:
                    logger.warning("No networks detected. Check network settings.")
                printers = []
                for network_range in networks:
                    printers.extend(scan_network_range(network_range))
                # Remove duplicates (same IP)
                seen_ips = set()
                unique_printers = []
                for p in printers:
                    if p['ip'] not in seen_ips:
                        seen_ips.add(p['ip'])
                        unique_printers.append(p)
                printers = unique_printers
                
                if printers:
                    save_discovery_cache(printers)
                else:
                    logger.warning("No printers found on network")
            
            # Monitor each printer
            logger.info(f"Monitoring {len(printers)} printers...")
            
            for printer in printers.copy():  # Use copy to allow modification
                try:
                    # Get updated details
                    details = get_printer_details(printer)
                    
                    # Upload to cloud
                    if config.get('BOT', 'api_token'):
                        upload_printer_data(details)
                    else:
                        logger.debug(f"Data for {printer['ip']}: {details}")
                    
                    # Update cache
                    printer.update(details)
                    
                except Exception as e:
                    logger.error(f"Error monitoring {printer.get('ip')}: {e}")
                    # Mark as offline
                    printer['status'] = 'offline'
            
            # Save updated cache
            save_discovery_cache(printers)
            
            logger.info(f"Monitoring cycle complete. Next scan in {scan_interval} seconds")
            logger.info("-" * 60)
            
            # Wait for next scan
            time.sleep(scan_interval)
            
            # Rescan network every 6 hours
            if int(time.time()) % (6 * 3600) < scan_interval:
                printers = []  # Force rescan
            
        except KeyboardInterrupt:
            logger.info("Bot stopped by user")
            break
        except Exception as e:
            logger.error(f"Main loop error: {e}")
            time.sleep(60)  # Wait before retry

# ==================== COMMAND LINE INTERFACE ====================
def interactive_setup():
    """Interactive setup wizard for first-time users"""
    print("\n" + "=" * 60)
    print("PRINTER MONITORING BOT - SETUP WIZARD")
    print("=" * 60)
    
    print("\nThis bot will automatically discover ALL printers on your network")
    print("and send data to your cloud server.\n")
    
    # Cloud server URL
    cloud_url = input(f"Cloud Server URL [{config.get('CLOUD', 'cloud_url')}]: ").strip()
    if cloud_url:
        config.set('CLOUD', 'cloud_url', cloud_url)
    
    # Network range
    network_range = input(f"Network to scan (e.g., 192.168.1.0/24) [{config.get('NETWORK', 'network_range')}]: ").strip()
    if network_range:
        config.set('NETWORK', 'network_range', network_range)
    
    # SNMP community
    snmp_community = input(f"SNMP Community (usually 'public') [{config.get('SNMP', 'snmp_community')}]: ").strip()
    if snmp_community:
        config.set('SNMP', 'snmp_community', snmp_community)
    
    # Scan interval
    scan_interval = input(f"Scan interval in seconds (300 = 5 min) [{config.get('SCAN', 'scan_interval')}]: ").strip()
    if scan_interval:
        config.set('SCAN', 'scan_interval', scan_interval)
    
    # Auto-register
    auto_register = input(f"Auto-register with cloud? (yes/no) [{'yes' if config.get('BOT', 'auto_register') == 'true' else 'no'}]: ").strip().lower()
    if auto_register:
        config.set('BOT', 'auto_register', 'true' if auto_register in ['yes', 'y', 'true'] else 'false')
    
    config.save()
    
    print("\n✓ Configuration saved to config.ini")
    print("\nStarting bot in 5 seconds...")
    print("Press Ctrl+C to stop at any time")
    time.sleep(5)

def test_discovery():
    """Test printer discovery on a single IP"""
    print("\n" + "=" * 60)
    print("TEST PRINTER DISCOVERY")
    print("=" * 60)
    
    test_ip = input("Enter printer IP to test: ").strip()
    
    if not test_ip:
        print("No IP entered")
        return
    
    print(f"\nTesting {test_ip}...")
    
    # Test SNMP connection
    printer = discover_printer(test_ip)
    
    if printer:
        print(f"\n✓ PRINTER FOUND:")
        print(f"  Brand/Model: {printer.get('sysDescr', 'Unknown')}")
        print(f"  Name: {printer.get('sysName', 'Unknown')}")
        print(f"  Serial: {printer.get('serial', 'N/A')}")
        print(f"  Total Pages: {printer.get('total_pages', 'N/A')}")
        print(f"  Status: {printer.get('status', 'unknown')}")
        
        # Get detailed info
        print("\nGetting detailed information...")
        details = get_printer_details(printer)
        
        print(f"\n📊 DETAILS:")
        print(f"  B/W Pages: {details.get('bw_pages', 0):,}")
        print(f"  Color Pages: {details.get('color_pages', 0):,}")
        
        # Toner levels
        toner_info = []
        for color in ['Black', 'Cyan', 'Magenta', 'Yellow']:
            key = f'toner{color}'
            if key in details:
                toner_info.append(f"{color}: {details[key]}%")
        
        if toner_info:
            print(f"  Toner: {', '.join(toner_info)}")
        
        # Save to OID discovery file
        with open('OID_discovered.txt', 'a') as f:
            f.write(f"\n{printer.get('sysDescr', 'Unknown')}\n")
            f.write(f"IP: {test_ip}\n")
            f.write(f"Serial: {printer.get('serial', 'N/A')}\n")
            f.write(f"Total Pages: {printer.get('total_pages', 'N/A')}\n")
            if 'bw_pages' in details:
                f.write(f"B/W Pages: {details['bw_pages']}\n")
            if 'color_pages' in details:
                f.write(f"Color Pages: {details['color_pages']}\n")
            f.write("-" * 40 + "\n")
        
        print(f"\n✓ Information saved to OID_discovered.txt")
        
    else:
        print(f"\n✗ No printer found at {test_ip}")
        print("\nTroubleshooting:")
        print("1. Check if printer is turned on")
        print("2. Verify network connectivity")
        print("3. Check SNMP settings on printer")
        print("4. Try different SNMP community string")

# ==================== MAIN ENTRY POINT ====================
if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("UNIVERSAL PRINTER MONITORING BOT")
    print("=" * 60)
    
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == "setup":
            interactive_setup()
            main_loop()
        elif command == "test":
            test_discovery()
        elif command == "discover":
            print("\nStarting network discovery...")
            networks = get_networks_to_scan()
            printers = []
            for network_range in networks:
                printers.extend(scan_network_range(network_range))
            # Remove duplicates (same IP)
            seen_ips = set()
            unique_printers = []
            for p in printers:
                if p['ip'] not in seen_ips:
                    seen_ips.add(p['ip'])
                    unique_printers.append(p)
            printers = unique_printers
            print(f"\nFound {len(printers)} printers")
            for p in printers:
                print(f"  - {p.get('ip')}: {p.get('sysDescr', 'Unknown')}")
        elif command == "register":
            register_bot()
        elif command == "help":
            print("\nAvailable commands:")
            print("  python bot.py              - Start monitoring")
            print("  python bot.py setup        - Interactive setup")
            print("  python bot.py test         - Test single printer")
            print("  python bot.py discover     - Discover all printers")
            print("  python bot.py register     - Register with cloud")
            print("  python bot.py help         - Show this help")
        else:
            print(f"Unknown command: {command}")
            print("Use: python bot.py [setup|test|discover|register|help]")
    else:
        # Check if first run
        if not os.path.exists('config.ini'):
            print("\nFirst time setup required!")
            interactive_setup()
        
        # Start main monitoring loop
        main_loop()