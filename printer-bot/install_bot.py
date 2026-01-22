"""
INSTALLATION SCRIPT FOR PRINTER MONITORING BOT
Run this on your client's machine to set up everything automatically
"""
import os
import sys
import subprocess
import platform

def check_python():
    """Check Python version"""
    print("Checking Python version...")
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 7):
        print("ERROR: Python 3.7 or higher is required")
        print(f"Current version: {sys.version}")
        return False
    print(f"✓ Python {sys.version}")
    return True

def install_requirements():
    """Install required packages"""
    print("\nInstalling required packages...")
    
    requirements = [
        "requests==2.31.0",
        "pysnmp==4.4.12",
        "configparser==5.3.0"
    ]
    
    for package in requirements:
        print(f"Installing {package}...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])
            print(f"✓ Installed {package}")
        except subprocess.CalledProcessError:
            print(f"✗ Failed to install {package}")
            return False
    
    return True

def create_config():
    """Create configuration file"""
    print("\nCreating configuration...")
    
    config_content = """[DEFAULT]
cloud_url = YOUR_CLOUD_SERVER_URL_HERE
api_token = 
bot_id = 
site_id = 
scan_interval = 300
scan_mode = balanced
network_range = 192.168.1.0/24
snmp_community = public
snmp_communities = public,private
snmp_timeout = 2
snmp_retries = 1
snmp_versions = 2c,1
snmp_discovery_timeout = 0.8
snmp_discovery_retries = 0
probe_ports = 9100,515,631
probe_timeout_ms = 200
ping_timeout_ms = 300
max_threads = 50
auto_register = true

[CLOUD]
cloud_url = YOUR_CLOUD_SERVER_URL_HERE

[NETWORK]
network_range = 192.168.1.0/24

[SNMP]
snmp_community = public
snmp_communities = public,private
snmp_timeout = 2
snmp_retries = 1
snmp_versions = 2c,1
snmp_discovery_timeout = 0.8
snmp_discovery_retries = 0

[SCAN]
scan_interval = 300
scan_mode = balanced
probe_ports = 9100,515,631
probe_timeout_ms = 200
ping_timeout_ms = 300
max_threads = 50

[BOT]
bot_id = 
site_id = 
api_token = 
auto_register = true
"""
    
    with open('config.ini', 'w') as f:
        f.write(config_content)
    
    print("✓ Created config.ini")
    print("\nIMPORTANT: Edit config.ini to set your cloud server URL")
    return True

def create_service_files():
    """Create service files for auto-start"""
    system = platform.system()
    
    if system == "Windows":
        # Create Windows service
        service_content = """[Unit]
Description=Printer Monitoring Bot
After=network.target

[Service]
Type=simple
User=%USERNAME%
WorkingDirectory=%CD%
ExecStart=%CD%\\bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
"""
        
        with open('printer-bot.service', 'w') as f:
            f.write(service_content)
        
        print("✓ Created Windows service file")
        print("\nTo install as Windows Service:")
        print("1. Download NSSM: https://nssm.cc/download")
        print("2. Run: nssm install PrinterBot")
        print("3. Set path to bot.py")
        
    elif system == "Linux":
        # Create systemd service
        service_content = """[Unit]
Description=Printer Monitoring Bot
After=network.target

[Service]
Type=simple
User=%s
WorkingDirectory=%s
ExecStart=/usr/bin/python3 %s/bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
""" % (os.getenv('USER'), os.getcwd(), os.getcwd())
        
        with open('/etc/systemd/system/printer-bot.service', 'w') as f:
            f.write(service_content)
        
        print("✓ Created systemd service")
        print("\nTo enable auto-start:")
        print("  sudo systemctl daemon-reload")
        print("  sudo systemctl enable printer-bot")
        print("  sudo systemctl start printer-bot")
    
    return True

def main():
    print("\n" + "=" * 60)
    print("PRINTER MONITORING BOT - INSTALLATION")
    print("=" * 60)
    
    # Check Python
    if not check_python():
        return
    
    # Install requirements
    if not install_requirements():
        print("\nPlease install requirements manually:")
        print("  pip install requests pysnmp configparser")
        return
    
    # Create config
    create_config()
    
    # Create service files
    create_service_files()
    
    print("\n" + "=" * 60)
    print("INSTALLATION COMPLETE!")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Edit config.ini and set your cloud server URL")
    print("2. Test the bot: python bot.py test")
    print("3. Discover printers: python bot.py discover")
    print("4. Start monitoring: python bot.py")
    print("\nFor help: python bot.py help")
    
    # Ask to run setup wizard
    run_setup = input("\nRun setup wizard now? (yes/no): ").strip().lower()
    if run_setup in ['yes', 'y']:
        subprocess.run([sys.executable, 'bot.py', 'setup'])

if __name__ == "__main__":
    main()