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
            'network_range': '192.168.1.0/24',
            'snmp_community': 'public',
            'snmp_timeout': '2',
            'snmp_retries': '1',
            'max_threads': '20',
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

# ==================== SNMP HELPER FUNCTIONS ====================
def snmp_get(ip, oid, community=None, timeout=2, retries=1):
    """Get a single SNMP value from printer"""
    if community is None:
        community = config.get('SNMP', 'snmp_community')
    
    try:
        iterator = getCmd(
            SnmpEngine(),
            CommunityData(community, mpModel=1),
            UdpTransportTarget((ip, 161), timeout=timeout, retries=retries),
            ContextData(),
            ObjectType(ObjectIdentity(oid))
        )
        
        errorIndication, errorStatus, errorIndex, varBinds = next(iterator)
        
        if errorIndication:
            logger.debug(f"SNMP error on {ip}: {errorIndication}")
            return None
        elif errorStatus:
            logger.debug(f"SNMP error on {ip}: {errorStatus}")
            return None
        else:
            for varBind in varBinds:
                return str(varBind[1])
    except Exception as e:
        logger.debug(f"SNMP exception on {ip}: {e}")
        return None
    
    return None

def snmp_get_bulk(ip, oids, community=None, timeout=2, retries=1):
    """Get multiple SNMP values efficiently"""
    if community is None:
        community = config.get('SNMP', 'snmp_community')
    
    results = {}
    for oid in oids:
        results[oid] = snmp_get(ip, oid, community, timeout, retries)
    
    return results

def quick_port_check(ip, port=161, timeout=0.5):
    """Quick check if port is open (much faster than SNMP)"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        sock.connect((ip, port))
        sock.close()
        return True
    except:
        return False

def discover_printer(ip):
    """Discover if device is a printer and get basic info - OPTIMIZED with multiple community strings"""
    # Quick port check first (saves time on dead IPs)
    if not quick_port_check(ip):
        return None
    
    # Use shorter timeout for discovery (faster scanning)
    discovery_timeout = float(config.get('SNMP', 'snmp_timeout')) * 0.5  # Half timeout for discovery
    default_community = config.get('SNMP', 'snmp_community')
    
    # Try multiple community strings (some printers use different defaults)
    communities_to_try = [default_community, 'public', 'private', 'READ', 'read']
    # Remove duplicates while preserving order
    communities_to_try = list(dict.fromkeys(communities_to_try))
    
    sys_descr = None
    sys_name = None
    printer_mib = None
    working_community = None
    
    # Try each community string until we get a response
    for community in communities_to_try:
        # Try sysDescr first (most reliable, contains brand info)
        sys_descr = snmp_get(ip, UNIVERSAL_OIDS["sysDescr"], community, timeout=discovery_timeout, retries=0)
        if sys_descr:
            working_community = community
            break
        
        # Try sysName as fallback
        sys_name = snmp_get(ip, UNIVERSAL_OIDS["sysName"], community, timeout=discovery_timeout, retries=0)
        if sys_name:
            working_community = community
            break
        
        # Last try: printer MIB counter (some printers only respond to this)
        printer_mib = snmp_get(ip, UNIVERSAL_OIDS["prtGeneralCounter"], community, timeout=discovery_timeout, retries=0)
        if printer_mib:
            working_community = community
            break
    
    # If no response with any community, device is not a printer or SNMP is disabled
    if not sys_descr and not sys_name and not printer_mib:
        return None
    
    # Use the working community for all subsequent queries
    if not working_community:
        working_community = default_community
    
    # If we got here, device responds to SNMP - get all info
    printer_info = {
        'ip': ip,
        'sysName': sys_name or snmp_get(ip, UNIVERSAL_OIDS["sysName"], working_community, timeout=discovery_timeout, retries=0),
        'sysDescr': sys_descr or snmp_get(ip, UNIVERSAL_OIDS["sysDescr"], working_community, timeout=discovery_timeout, retries=0),
        'serial': snmp_get(ip, UNIVERSAL_OIDS["prtGeneralSerialNumber"], working_community, timeout=discovery_timeout, retries=0),
        'total_pages': printer_mib or snmp_get(ip, UNIVERSAL_OIDS["prtGeneralCounter"], working_community, timeout=discovery_timeout, retries=0),
        'status': 'online'
    }
    
    # Clean up values
    if printer_info['sysDescr']:
        # Extract brand and model from description
        desc = printer_info['sysDescr'].upper()
        printer_info['brand'] = 'Unknown'
        printer_info['model'] = printer_info['sysDescr']
        
        # Detect brand (expanded list)
        for brand in ['KONICA', 'SHARP', 'CANON', 'HP', 'XEROX', 'RICOH', 'BROTHER', 'KYOCERA', 'EPSON', 'LEXMARK', 'MINOLTA', 'OKI', 'PANASONIC', 'SAMSUNG', 'TOSHIBA', 'FUJI', 'MURATEC', 'DELL']:
            if brand in desc:
                printer_info['brand'] = brand
                break
    elif printer_info['sysName']:
        # If no description, try to get brand from sysName
        name = printer_info['sysName'].upper()
        printer_info['model'] = printer_info['sysName']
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
    
    details = printer_info.copy()
    
    # Get toner levels
    toner_keys = ['tonerBlackLevel', 'tonerCyanLevel', 'tonerMagentaLevel', 'tonerYellowLevel']
    for key in toner_keys:
        oid = UNIVERSAL_OIDS.get(key)
        if oid:
            value = snmp_get(ip, oid)
            if value and value.isdigit():
                details[key.replace('Level', '')] = int(value)
    
    # Try to get B/W and Color counters
    details['bw_pages'] = 0
    details['color_pages'] = 0
    
    # Try brand-specific counters first
    if brand in BRAND_OIDS:
        for bw_oid in BRAND_OIDS[brand].get('bw_counter', []):
            value = snmp_get(ip, bw_oid)
            if value and value.isdigit():
                details['bw_pages'] = int(value)
                break
        
        for color_oid in BRAND_OIDS[brand].get('color_counter', []):
            value = snmp_get(ip, color_oid)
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
            value = snmp_get(ip, oid)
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
    base_ip = network_range.split('/')[0]
    ip_parts = base_ip.split('.')
    base_network = '.'.join(ip_parts[:3])
    
    # Get scan range from config or use full range
    max_threads = int(config.get('SCAN', 'max_threads'))
    
    logger.info(f"🔍 Scanning network: {base_network}.1-254 (using {max_threads} threads)")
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
                network_range = config.get('NETWORK', 'network_range')
                printers = scan_network_range(network_range)
                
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
            network_range = config.get('NETWORK', 'network_range')
            printers = scan_network_range(network_range)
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