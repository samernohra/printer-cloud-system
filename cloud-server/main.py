"""
COMPLETE PRINTER CLOUD SERVER - FOR BEGINNERS
Run this on Google Cloud for FREE
"""
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
import json
import os
import uuid
import hashlib
from contextlib import asynccontextmanager
import logging

from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

# ==================== SETUP LOGGING ====================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ==================== FAKE DATABASE (REPLACE WITH FIRESTORE LATER) ====================
# This is a simple file-based database for beginners
class SimpleDB:
    def __init__(self):
        self.data_dir = "data"
        os.makedirs(self.data_dir, exist_ok=True)
    
    def save(self, collection: str, key: str, data: dict):
        """Save data to JSON file"""
        file_path = os.path.join(self.data_dir, f"{collection}.json")
        
        # Load existing data
        if os.path.exists(file_path):
            with open(file_path, 'r') as f:
                all_data = json.load(f)
        else:
            all_data = {}
        
        # Update data
        all_data[key] = data
        
        # Save back
        with open(file_path, 'w') as f:
            json.dump(all_data, f, indent=2)
    
    def get(self, collection: str, key: str = None) -> dict:
        """Get data from JSON file"""
        file_path = os.path.join(self.data_dir, f"{collection}.json")
        
        if not os.path.exists(file_path):
            return {} if key is None else None
        
        with open(file_path, 'r') as f:
            all_data = json.load(f)
        
        if key is None:
            return all_data
        return all_data.get(key)
    
    def get_all(self, collection: str) -> List[dict]:
        """Get all items in a collection"""
        data = self.get(collection)
        return list(data.values()) if data else []
    
    def delete(self, collection: str, key: str):
        """Delete item from collection"""
        file_path = os.path.join(self.data_dir, f"{collection}.json")
        
        if os.path.exists(file_path):
            with open(file_path, 'r') as f:
                all_data = json.load(f)
            
            if key in all_data:
                del all_data[key]
                
                with open(file_path, 'w') as f:
                    json.dump(all_data, f, indent=2)
                return True
        return False

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")


# Initialize database
db = SimpleDB()

# ==================== DATA MODELS ====================
class PrinterData(BaseModel):
    bot_id: str
    site_id: str
    ip: str
    brand: str
    model: str
    serial: str
    total_pages: int
    bw_pages: int
    color_pages: int
    toner_black: Optional[int] = 100
    toner_cyan: Optional[int] = 100
    toner_magenta: Optional[int] = 100
    toner_yellow: Optional[int] = 100
    status: str = "online"
    last_seen: Optional[str] = None

class BotRegistration(BaseModel):
    site_name: str
    customer_name: str
    location: str
    contact_email: Optional[str] = None

class UserLogin(BaseModel):
    username: str
    password: str

# ==================== AUTHENTICATION ====================
def generate_token() -> str:
    """Generate a random API token"""
    return str(uuid.uuid4()) + "-" + hashlib.md5(str(datetime.now()).encode()).hexdigest()[:8]

def verify_token(token: str) -> bool:
    """Verify if token exists in database"""
    token_data = db.get("tokens", token)
    if not token_data:
        return False
    
    # Check if token expired (30 days)
    created_at = datetime.fromisoformat(token_data["created_at"])
    if datetime.now() - created_at > timedelta(days=30):
        db.delete("tokens", token)
        return False
    
    return True

def create_user(username: str, password: str, is_admin: bool = True):
    """Create a new user (for dashboard login)"""
    user_id = str(uuid.uuid4())
    salt = os.urandom(16).hex()
    hashed_password = hashlib.sha256((password + salt).encode()).hexdigest()
    
    user_data = {
        "user_id": user_id,
        "username": username,
        "hashed_password": hashed_password,
        "salt": salt,
        "is_admin": is_admin,
        "created_at": datetime.now().isoformat()
    }
    
    db.save("users", username, user_data)
    return user_id

def verify_user(username: str, password: str) -> bool:
    """Verify user credentials"""
    user_data = db.get("users", username)
    if not user_data:
        return False
    
    # Hash provided password with stored salt
    test_hash = hashlib.sha256((password + user_data["salt"]).encode()).hexdigest()
    return test_hash == user_data["hashed_password"]


def verify_session_token(token: str) -> bool:
    """Verify dashboard session token"""
    session_data = db.get("sessions", token)
    if not session_data:
        return False

    try:
        expires_at = datetime.fromisoformat(session_data["expires_at"])
    except Exception:
        # If data is corrupted, remove it
        db.delete("sessions", token)
        return False

    if datetime.now() > expires_at:
        db.delete("sessions", token)
        return False

    return True

# ==================== APP LIFECYCLE ====================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    # Startup
    print("=" * 60)
    print("PRINTER CLOUD SERVER STARTING...")
    print("=" * 60)

    # Create default admin user if not exists
    if not db.get("users", ADMIN_USERNAME):
        create_user(ADMIN_USERNAME, ADMIN_PASSWORD)
        print(f"Created default admin user: {ADMIN_USERNAME} / (password from environment)")
    
    yield  # App runs here
    
    # Shutdown
    print("Server shutting down...")

# ==================== CREATE FASTAPI APP ====================
app = FastAPI(
    title="Printer Cloud Manager",
    description="Complete printer monitoring system - Beginner Version",
    version="1.0.0",
    lifespan=lifespan
)

# Allow web pages to access our API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, change to your domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== ROOT ENDPOINT ====================
@app.get("/")
async def root():
    """Welcome page"""
    return {
        "message": "Welcome to Printer Cloud Manager",
        "version": "1.0.0",
        "endpoints": {
            "register": "/api/register (POST)",
            "upload": "/api/upload (POST)",
            "dashboard": "/dashboard (GET)",
            "api_docs": "/docs (GET)"
        }
    }

# ==================== REGISTER NEW BOT ====================
@app.post("/api/register")
async def register_bot(registration: BotRegistration):
    """
    Register a new bot installation
    Returns: bot_id, site_id, and API token
    """
    # Generate IDs
    bot_id = str(uuid.uuid4())
    site_id = str(uuid.uuid4())
    api_token = generate_token()
    
    # Save bot info
    bot_data = {
        "bot_id": bot_id,
        "site_id": site_id,
        **registration.dict(),
        "created_at": datetime.now().isoformat(),
        "last_seen": datetime.now().isoformat(),
        "is_active": True
    }
    db.save("bots", bot_id, bot_data)
    
    # Save token
    token_data = {
        "bot_id": bot_id,
        "site_id": site_id,
        "type": "bot",
        "created_at": datetime.now().isoformat()
    }
    db.save("tokens", api_token, token_data)
    
    logger.info(f"New bot registered: {bot_id} for {registration.customer_name}")
    
    return {
        "success": True,
        "message": "Bot registered successfully",
        "bot_id": bot_id,
        "site_id": site_id,
        "api_token": api_token,
        "instructions": "Use this token in your bot's config"
    }

# ==================== UPLOAD PRINTER DATA ====================
@app.post("/api/upload")
async def upload_printer_data(
    data: PrinterData,
    authorization: Optional[str] = Header(None)
):
    """
    Upload printer readings from bot
    Requires: Authorization header with Bearer token
    """
    # Check authorization
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization")
    
    token = authorization[7:]  # Remove "Bearer " prefix
    if not verify_token(token):
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    
    # Add timestamp if not provided
    if not data.last_seen:
        data.last_seen = datetime.now().isoformat()
    
    # Convert to dictionary
    printer_dict = data.dict()
    
    # Generate printer ID
    printer_id = f"{data.site_id}_{data.serial}"
    
    # Save printer data
    db.save("printers", printer_id, printer_dict)
    
    # Update bot last seen
    token_data = db.get("tokens", token)
    if token_data:
        bot_id = token_data["bot_id"]
        bot_data = db.get("bots", bot_id)
        if bot_data:
            bot_data["last_seen"] = datetime.now().isoformat()
            db.save("bots", bot_id, bot_data)
    
    # Save to history for charts
    history_id = f"{printer_id}_{int(datetime.now().timestamp())}"
    history_data = {
        "printer_id": printer_id,
        "timestamp": datetime.now().isoformat(),
        "total_pages": data.total_pages,
        "bw_pages": data.bw_pages,
        "color_pages": data.color_pages,
        "toner_levels": {
            "black": data.toner_black,
            "cyan": data.toner_cyan,
            "magenta": data.toner_magenta,
            "yellow": data.toner_yellow
        }
    }
    db.save("history", history_id, history_data)
    
    logger.info(f"Data uploaded for printer: {data.model} at {data.ip}")
    
    return {
        "success": True,
        "message": "Data received successfully",
        "printer_id": printer_id,
        "timestamp": data.last_seen
    }

# ==================== GET PRINTERS FOR DASHBOARD ====================
@app.get("/api/printers")
async def get_printers(
    site_id: Optional[str] = None,
    authorization: Optional[str] = Header(None)
):
    """Get all printers (requires dashboard login session)"""
    # Expect "Authorization: Bearer <session_token>"
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization")

    session_token = authorization[7:]
    if not verify_session_token(session_token):
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    
    all_printers = db.get_all("printers")
    
    if site_id:
        filtered = [p for p in all_printers if p.get("site_id") == site_id]
        return {"printers": filtered, "count": len(filtered)}
    
    return {"printers": all_printers, "count": len(all_printers)}

# ==================== GET SITE STATISTICS ====================
@app.get("/api/stats/{site_id}")
async def get_site_stats(site_id: str):
    """Get statistics for a specific site"""
    all_printers = db.get_all("printers")
    site_printers = [p for p in all_printers if p.get("site_id") == site_id]
    
    if not site_printers:
        return {
            "site_id": site_id,
            "total_printers": 0,
            "total_pages": 0,
            "low_toner_count": 0,
            "status_summary": {"online": 0, "offline": 0, "warning": 0}
        }
    
    # Calculate statistics
    total_pages = sum(p.get("total_pages", 0) for p in site_printers)
    
    low_toner_count = 0
    status_count = {"online": 0, "offline": 0, "warning": 0}
    
    for printer in site_printers:
        # Check toner levels
        if printer.get("toner_black", 100) < 15:
            low_toner_count += 1
        
        # Count statuses
        status = printer.get("status", "offline").lower()
        if status in status_count:
            status_count[status] += 1
        else:
            status_count["warning"] += 1
    
    return {
        "site_id": site_id,
        "total_printers": len(site_printers),
        "total_pages": total_pages,
        "low_toner_count": low_toner_count,
        "status_summary": status_count,
        "last_updated": datetime.now().isoformat()
    }

# ==================== USER LOGIN ====================
@app.post("/api/login")
async def login(user_data: UserLogin):
    """User login for dashboard"""
    if verify_user(user_data.username, user_data.password):
        # Generate session token
        session_token = generate_token()
        
        # Save session
        session_data = {
            "username": user_data.username,
            "created_at": datetime.now().isoformat(),
            "expires_at": (datetime.now() + timedelta(hours=24)).isoformat()
        }
        db.save("sessions", session_token, session_data)
        
        return {
            "success": True,
            "message": "Login successful",
            "session_token": session_token,
            "username": user_data.username,
            "expires_in": "24 hours"
        }
    
    raise HTTPException(status_code=401, detail="Invalid username or password")

# ==================== DASHBOARD WEB PAGE ====================
@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard_page():
    """Main dashboard HTML page"""
    html_content = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Printer Cloud Manager - Dashboard</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            :root {
                --primary-color: #4361ee;
                --secondary-color: #3a0ca3;
                --success-color: #4cc9f0;
                --warning-color: #f72585;
                --light-color: #f8f9fa;
                --dark-color: #212529;
            }
            
            body {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                background-color: #f5f7fb;
                color: var(--dark-color);
            }
            
            .navbar-brand {
                font-weight: 700;
                color: var(--primary-color) !important;
            }
            
            .stat-card {
                border-radius: 15px;
                border: none;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                transition: transform 0.3s;
            }
            
            .stat-card:hover {
                transform: translateY(-5px);
            }
            
            .printer-card {
                border-radius: 10px;
                border: 1px solid #e0e0e0;
                transition: all 0.3s;
                background: white;
            }
            
            .printer-card:hover {
                box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            }
            
            .toner-bar {
                height: 10px;
                border-radius: 5px;
                background-color: #e9ecef;
                overflow: hidden;
            }
            
            .toner-fill {
                height: 100%;
                border-radius: 5px;
            }
            
            .status-badge {
                padding: 4px 10px;
                border-radius: 20px;
                font-size: 12px;
                font-weight: 600;
            }
            
            .status-online {
                background-color: #d4edda;
                color: #155724;
            }
            
            .status-offline {
                background-color: #f8d7da;
                color: #721c24;
            }
            
            .status-warning {
                background-color: #fff3cd;
                color: #856404;
            }
            
            .login-container {
                max-width: 400px;
                margin: 100px auto;
                padding: 40px;
                background: white;
                border-radius: 20px;
                box-shadow: 0 10px 30px rgba(0,0,0,0.1);
            }
            
            .btn-primary {
                background-color: var(--primary-color);
                border-color: var(--primary-color);
                padding: 10px 25px;
                border-radius: 8px;
                font-weight: 600;
            }
            
            .btn-primary:hover {
                background-color: var(--secondary-color);
                border-color: var(--secondary-color);
            }
        </style>
    </head>
    <body>
        <!-- Login Screen (shown first) -->
        <div id="loginScreen">
            <div class="login-container">
                <div class="text-center mb-4">
                    <i class="fas fa-print fa-3x mb-3" style="color: var(--primary-color);"></i>
                    <h2>Printer Cloud Manager</h2>
                    <p class="text-muted">Sign in to access your printer dashboard</p>
                </div>
                
                <div class="mb-3">
                    <label for="username" class="form-label">Username</label>
                    <input type="text" class="form-control" id="username" placeholder="Enter username">
                </div>
                
                <div class="mb-4">
                    <label for="password" class="form-label">Password</label>
                    <input type="password" class="form-control" id="password" placeholder="Enter password">
                </div>
                
                <button class="btn btn-primary w-100 mb-3" onclick="login()">
                    <i class="fas fa-sign-in-alt me-2"></i>Sign In
                </button>
                
                <div id="loginError" class="alert alert-danger mt-3 d-none"></div>
            </div>
        </div>
        
        <!-- Main Dashboard (hidden until login) -->
        <div id="dashboardScreen" class="d-none">
            <!-- Navigation -->
            <nav class="navbar navbar-expand-lg navbar-light bg-white shadow-sm">
                <div class="container-fluid">
                    <a class="navbar-brand" href="#">
                        <i class="fas fa-print me-2"></i>Printer Cloud
                    </a>
                    
                    <div class="d-flex align-items-center">
                        <span class="me-3" id="welcomeUser"></span>
                        <button class="btn btn-outline-danger btn-sm" onclick="logout()">
                            <i class="fas fa-sign-out-alt"></i> Logout
                        </button>
                    </div>
                </div>
            </nav>
            
            <!-- Main Content -->
            <div class="container-fluid mt-4">
                <!-- Stats Cards -->
                <div class="row mb-4" id="statsCards">
                    <!-- Will be filled by JavaScript -->
                </div>
                
                <!-- Charts and Printer List -->
                <div class="row">
                    <!-- Left Column: Printer List -->
                    <div class="col-lg-8">
                        <div class="card stat-card">
                            <div class="card-header d-flex justify-content-between align-items-center">
                                <h5 class="mb-0"><i class="fas fa-list me-2"></i>Printers</h5>
                                <div>
                                    <button class="btn btn-sm btn-outline-primary me-2" onclick="refreshData()">
                                        <i class="fas fa-sync-alt"></i> Refresh
                                    </button>
                                    <span class="badge bg-primary" id="printerCount">0 Printers</span>
                                </div>
                            </div>
                            <div class="card-body">
                                <div class="table-responsive">
                                    <table class="table table-hover">
                                        <thead>
                                            <tr>
                                                <th>Model</th>
                                                <th>IP Address</th>
                                                <th>Serial</th>
                                                <th>B&W Pages</th>
                                                <th>Color Pages</th>
                                                <th>Total Pages</th>
                                                <th>Toner Levels</th>
                                                <th>Status</th>
                                                <th>Last Seen</th>
                                            </tr>
                                        </thead>
                                        <tbody id="printerTableBody">
                                            <!-- Will be filled by JavaScript -->
                                        </tbody>
                                    </table>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Right Column: Charts and Info -->
                    <div class="col-lg-4">
                        <!-- Toner Chart -->
                        <div class="card stat-card mb-4">
                            <div class="card-header">
                                <h5 class="mb-0"><i class="fas fa-chart-pie me-2"></i>Toner Levels</h5>
                            </div>
                            <div class="card-body">
                                <canvas id="tonerChart"></canvas>
                            </div>
                        </div>
                        
                        <!-- Quick Stats -->
                        <div class="card stat-card">
                            <div class="card-header">
                                <h5 class="mb-0"><i class="fas fa-info-circle me-2"></i>Quick Stats</h5>
                            </div>
                            <div class="card-body">
                                <div id="quickStats">
                                    <!-- Will be filled by JavaScript -->
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
                
                <!-- Sites List (for admin) -->
                <div class="row mt-4 d-none" id="sitesSection">
                    <div class="col-12">
                        <div class="card stat-card">
                            <div class="card-header">
                                <h5 class="mb-0"><i class="fas fa-building me-2"></i>Customer Sites</h5>
                            </div>
                            <div class="card-body">
                                <div class="row" id="sitesList">
                                    <!-- Will be filled by JavaScript -->
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        
        <!-- JavaScript -->
        <script>
            // Global variables
            let sessionToken = null;
            let currentUser = null;
            let allPrinters = [];
            let allSites = [];
            
            // ========== LOGIN FUNCTION ==========
            async function login() {
                const username = document.getElementById('username').value;
                const password = document.getElementById('password').value;
                
                try {
                    const response = await fetch('/api/login', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                        },
                        body: JSON.stringify({ username, password })
                    });
                    
                    const data = await response.json();
                    
                    if (data.success) {
                        sessionToken = data.session_token;
                        currentUser = data.username;
                        
                        // Show dashboard
                        document.getElementById('loginScreen').classList.add('d-none');
                        document.getElementById('dashboardScreen').classList.remove('d-none');
                        document.getElementById('welcomeUser').textContent = `Welcome, ${currentUser}!`;
                        
                        // Load dashboard data
                        loadDashboardData();
                        
                        // Start auto-refresh (every 30 seconds)
                        setInterval(loadDashboardData, 30000);
                    } else {
                        showLoginError('Invalid username or password');
                    }
                } catch (error) {
                    showLoginError('Login failed. Check server connection.');
                }
            }
            
            function showLoginError(message) {
                const errorDiv = document.getElementById('loginError');
                errorDiv.textContent = message;
                errorDiv.classList.remove('d-none');
            }
            
            // ========== LOGOUT FUNCTION ==========
            function logout() {
                sessionToken = null;
                currentUser = null;
                document.getElementById('dashboardScreen').classList.add('d-none');
                document.getElementById('loginScreen').classList.remove('d-none');
                document.getElementById('loginError').classList.add('d-none');
            }
            
            // ========== LOAD DASHBOARD DATA ==========
            async function loadDashboardData() {
                try {
                    // Load printers
                    const printersResponse = await fetch('/api/printers', {
                        headers: {
                            'Authorization': `Bearer ${sessionToken}`
                        }
                    });
                    
                    const printersData = await printersResponse.json();
                    allPrinters = printersData.printers || [];
                    
                    // Update UI
                    updatePrinterTable();
                    updateStatsCards();
                    updateTonerChart();
                    updateQuickStats();
                    
                } catch (error) {
                    console.error('Error loading dashboard data:', error);
                }
            }
            
            // ========== UPDATE PRINTER TABLE ==========
            function updatePrinterTable() {
                const tableBody = document.getElementById('printerTableBody');
                const printerCount = document.getElementById('printerCount');
                
                // Update count
                printerCount.textContent = `${allPrinters.length} Printers`;
                
                // Clear table
                tableBody.innerHTML = '';
                
                // Add rows
                allPrinters.forEach(printer => {
                    const row = document.createElement('tr');
                    
                    // Determine status badge
                    let statusClass = 'status-warning';
                    let statusText = 'Unknown';
                    
                    if (printer.status === 'online') {
                        statusClass = 'status-online';
                        statusText = 'Online';
                    } else if (printer.status === 'offline') {
                        statusClass = 'status-offline';
                        statusText = 'Offline';
                    }
                    
                    // Format last seen
                    let lastSeen = 'Never';
                    if (printer.last_seen) {
                        const date = new Date(printer.last_seen);
                        lastSeen = date.toLocaleString();
                    }
                    
                    // Create toner display for all colors
                    function getTonerBar(level, color) {
                        if (level === null || level === undefined) return '<small class="text-muted">N/A</small>';
                        let barColor = '#28a745'; // Green
                        if (level < 20) barColor = '#ffc107'; // Yellow
                        if (level < 10) barColor = '#dc3545'; // Red
                        return `
                            <div class="mb-1">
                                <small><strong>${color}:</strong></small>
                                <div class="toner-bar" style="height: 8px;">
                                    <div class="toner-fill" style="width: ${level}%; background-color: ${barColor};"></div>
                                </div>
                                <small>${level}%</small>
                            </div>
                        `;
                    }
                    
                    const tonerDisplay = `
                        ${getTonerBar(printer.toner_black, 'Black')}
                        ${getTonerBar(printer.toner_cyan, 'Cyan')}
                        ${getTonerBar(printer.toner_magenta, 'Magenta')}
                        ${getTonerBar(printer.toner_yellow, 'Yellow')}
                    `;
                    
                    row.innerHTML = `
                        <td><strong>${printer.model || 'Unknown'}</strong><br><small class="text-muted">${printer.brand || ''}</small></td>
                        <td><code>${printer.ip}</code></td>
                        <td><small>${printer.serial || 'N/A'}</small></td>
                        <td><strong>${(printer.bw_pages || 0).toLocaleString()}</strong></td>
                        <td><strong style="color: #4361ee;">${(printer.color_pages || 0).toLocaleString()}</strong></td>
                        <td>${(printer.total_pages || 0).toLocaleString()}</td>
                        <td style="min-width: 120px;">${tonerDisplay}</td>
                        <td><span class="status-badge ${statusClass}">${statusText}</span></td>
                        <td><small>${lastSeen}</small></td>
                    `;
                    
                    tableBody.appendChild(row);
                });
            }
            
            // ========== UPDATE STATS CARDS ==========
            function updateStatsCards() {
                const statsContainer = document.getElementById('statsCards');
                
                // Calculate stats
                const totalPrinters = allPrinters.length;
                const totalPages = allPrinters.reduce((sum, p) => sum + (p.total_pages || 0), 0);
                const bwPages = allPrinters.reduce((sum, p) => sum + (p.bw_pages || 0), 0);
                const colorPages = allPrinters.reduce((sum, p) => sum + (p.color_pages || 0), 0);
                const lowToner = allPrinters.filter(p => {
                    const black = p.toner_black || 100;
                    const cyan = p.toner_cyan || 100;
                    const magenta = p.toner_magenta || 100;
                    const yellow = p.toner_yellow || 100;
                    return black < 15 || cyan < 15 || magenta < 15 || yellow < 15;
                }).length;
                const onlinePrinters = allPrinters.filter(p => p.status === 'online').length;
                
                statsContainer.innerHTML = `
                    <div class="col-md-3">
                        <div class="card stat-card bg-primary text-white">
                            <div class="card-body">
                                <div class="d-flex justify-content-between">
                                    <div>
                                        <h6 class="card-subtitle mb-2">Total Printers</h6>
                                        <h2 class="card-title">${totalPrinters}</h2>
                                    </div>
                                    <i class="fas fa-print fa-3x opacity-50"></i>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div class="col-md-3">
                        <div class="card stat-card bg-dark text-white">
                            <div class="card-body">
                                <div class="d-flex justify-content-between">
                                    <div>
                                        <h6 class="card-subtitle mb-2">B&W Pages</h6>
                                        <h2 class="card-title">${bwPages.toLocaleString()}</h2>
                                    </div>
                                    <i class="fas fa-file-alt fa-3x opacity-50"></i>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div class="col-md-3">
                        <div class="card stat-card" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white;">
                            <div class="card-body">
                                <div class="d-flex justify-content-between">
                                    <div>
                                        <h6 class="card-subtitle mb-2">Color Pages</h6>
                                        <h2 class="card-title">${colorPages.toLocaleString()}</h2>
                                    </div>
                                    <i class="fas fa-palette fa-3x opacity-50"></i>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div class="col-md-3">
                        <div class="card stat-card bg-success text-white">
                            <div class="card-body">
                                <div class="d-flex justify-content-between">
                                    <div>
                                        <h6 class="card-subtitle mb-2">Total Pages</h6>
                                        <h2 class="card-title">${totalPages.toLocaleString()}</h2>
                                    </div>
                                    <i class="fas fa-copy fa-3x opacity-50"></i>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div class="col-md-3">
                        <div class="card stat-card bg-warning text-white">
                            <div class="card-body">
                                <div class="d-flex justify-content-between">
                                    <div>
                                        <h6 class="card-subtitle mb-2">Low Toner</h6>
                                        <h2 class="card-title">${lowToner}</h2>
                                    </div>
                                    <i class="fas fa-exclamation-triangle fa-3x opacity-50"></i>
                                </div>
                            </div>
                        </div>
                    </div>
                    
                    <div class="col-md-3">
                        <div class="card stat-card bg-info text-white">
                            <div class="card-body">
                                <div class="d-flex justify-content-between">
                                    <div>
                                        <h6 class="card-subtitle mb-2">Online Now</h6>
                                        <h2 class="card-title">${onlinePrinters}</h2>
                                    </div>
                                    <i class="fas fa-wifi fa-3x opacity-50"></i>
                                </div>
                            </div>
                        </div>
                    </div>
                `;
            }
            
            // ========== UPDATE TONER CHART ==========
            function updateTonerChart() {
                const ctx = document.getElementById('tonerChart').getContext('2d');
                
                // Group toner levels
                const levels = {
                    'Critical (<10%)': allPrinters.filter(p => (p.toner_black || 100) < 10).length,
                    'Low (10-25%)': allPrinters.filter(p => {
                        const level = p.toner_black || 100;
                        return level >= 10 && level <= 25;
                    }).length,
                    'Medium (26-50%)': allPrinters.filter(p => {
                        const level = p.toner_black || 100;
                        return level >= 26 && level <= 50;
                    }).length,
                    'Good (>50%)': allPrinters.filter(p => (p.toner_black || 100) > 50).length
                };
                
                // Destroy existing chart if it exists
                if (window.tonerChartInstance) {
                    window.tonerChartInstance.destroy();
                }
                
                // Create new chart
                window.tonerChartInstance = new Chart(ctx, {
                    type: 'doughnut',
                    data: {
                        labels: Object.keys(levels),
                        datasets: [{
                            data: Object.values(levels),
                            backgroundColor: [
                                '#dc3545', // Red for critical
                                '#ffc107', // Yellow for low
                                '#17a2b8', // Teal for medium
                                '#28a745'  // Green for good
                            ],
                            borderWidth: 1
                        }]
                    },
                    options: {
                        responsive: true,
                        plugins: {
                            legend: {
                                position: 'bottom',
                            },
                            title: {
                                display: true,
                                text: 'Toner Level Distribution'
                            }
                        }
                    }
                });
            }
            
            // ========== UPDATE QUICK STATS ==========
            function updateQuickStats() {
                const container = document.getElementById('quickStats');
                
                // Find most used printer
                let mostUsedPrinter = null;
                let maxPages = 0;
                
                allPrinters.forEach(printer => {
                    if (printer.total_pages > maxPages) {
                        maxPages = printer.total_pages;
                        mostUsedPrinter = printer;
                    }
                });
                
                // Count by brand
                const brandCount = {};
                allPrinters.forEach(printer => {
                    const brand = printer.brand || 'Unknown';
                    brandCount[brand] = (brandCount[brand] || 0) + 1;
                });
                
                container.innerHTML = `
                    <div class="mb-3">
                        <small class="text-muted">Most Used Printer</small>
                        <div class="d-flex justify-content-between">
                            <span>${mostUsedPrinter ? mostUsedPrinter.model : 'N/A'}</span>
                            <strong>${maxPages.toLocaleString()} pages</strong>
                        </div>
                    </div>
                    
                    <div class="mb-3">
                        <small class="text-muted">Brand Distribution</small>
                        ${Object.entries(brandCount).map(([brand, count]) => `
                            <div class="d-flex justify-content-between">
                                <span>${brand}</span>
                                <strong>${count}</strong>
                            </div>
                        `).join('')}
                    </div>
                    
                    <div class="mt-4 text-center">
                        <small class="text-muted">Last Updated</small>
                        <div>${new Date().toLocaleTimeString()}</div>
                    </div>
                `;
            }
            
            // ========== REFRESH FUNCTION ==========
            function refreshData() {
                loadDashboardData();
                showNotification('Data refreshed successfully', 'success');
            }
            
            function showNotification(message, type = 'info') {
                // Create notification element
                const notification = document.createElement('div');
                notification.className = `alert alert-${type} alert-dismissible fade show position-fixed`;
                notification.style.cssText = 'top: 20px; right: 20px; z-index: 9999;';
                notification.innerHTML = `
                    ${message}
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                `;
                
                document.body.appendChild(notification);
                
                // Auto-remove after 3 seconds
                setTimeout(() => {
                    notification.remove();
                }, 3000);
            }
            
            // Auto-login for testing (remove in production)
            window.onload = function() {
                // Uncomment to auto-login
                // setTimeout(() => {
                //     document.getElementById('username').value = 'admin';
                //     document.getElementById('password').value = 'admin123';
                //     login();
                // }, 1000);
            };
        </script>
        
        <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    </body>
    </html>
    """
    return html_content

# ==================== HEALTH CHECK ====================
@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "database": "operational",
        "version": "1.0.0"
    }

# ==================== RUN LOCALLY FOR TESTING ====================
    # ==================== BOT MANAGEMENT ENDPOINTS ====================
@app.get("/api/bots")
async def get_bots(authorization: Optional[str] = Header(None)):
    """Get all registered bots (admin only, requires dashboard login session)"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization")

    session_token = authorization[7:]
    if not verify_session_token(session_token):
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    
    all_bots = db.get_all("bots")
    return {"bots": all_bots, "count": len(all_bots)}

@app.get("/api/bots/{bot_id}/printers")
async def get_bot_printers(bot_id: str, authorization: Optional[str] = Header(None)):
    """Get all printers for a specific bot (requires dashboard login session)"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization")

    session_token = authorization[7:]
    if not verify_session_token(session_token):
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    
    all_printers = db.get_all("printers")
    bot_printers = [p for p in all_printers if p.get("bot_id") == bot_id]
    
    return {"bot_id": bot_id, "printers": bot_printers, "count": len(bot_printers)}

# ==================== PRINTER DETAILS ENDPOINT ====================
@app.get("/api/printer/{printer_id}")
async def get_printer_details(printer_id: str, authorization: Optional[str] = Header(None)):
    """Get detailed information for a specific printer (requires dashboard login session)"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization")

    session_token = authorization[7:]
    if not verify_session_token(session_token):
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    
    printer = db.get("printers", printer_id)
    if not printer:
        raise HTTPException(status_code=404, detail="Printer not found")
    
    # Get history for this printer
    all_history = db.get_all("history")
    printer_history = [h for h in all_history if h.get("printer_id") == printer_id]
    
    # Sort by timestamp (newest first)
    printer_history.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    
    return {
        "printer": printer,
        "history": printer_history[:100],  # Last 100 entries
        "stats": {
            "history_entries": len(printer_history),
            "days_monitored": len(set(h.get("timestamp", "")[:10] for h in printer_history)) if printer_history else 0
        }
    }

# ==================== ALERTS ENDPOINT ====================
@app.get("/api/alerts")
async def get_alerts(authorization: Optional[str] = Header(None)):
    """Get all printers with low toner or issues (requires dashboard login session)"""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization")

    session_token = authorization[7:]
    if not verify_session_token(session_token):
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    
    all_printers = db.get_all("printers")
    
    alerts = []
    
    for printer in all_printers:
        issues = []
        
        # Check toner levels
        if printer.get("toner_black", 100) < 10:
            issues.append(f"Black toner critical: {printer.get('toner_black')}%")
        elif printer.get("toner_black", 100) < 20:
            issues.append(f"Black toner low: {printer.get('toner_black')}%")
        
        if printer.get("toner_cyan", 100) < 10:
            issues.append(f"Cyan toner critical: {printer.get('toner_cyan')}%")
        if printer.get("toner_magenta", 100) < 10:
            issues.append(f"Magenta toner critical: {printer.get('toner_magenta')}%")
        if printer.get("toner_yellow", 100) < 10:
            issues.append(f"Yellow toner critical: {printer.get('toner_yellow')}%")
        
        # Check offline status
        if printer.get("status") == "offline":
            last_seen = printer.get("last_seen", "")
            if last_seen:
                last_seen_dt = datetime.fromisoformat(last_seen)
                if (datetime.now() - last_seen_dt).total_seconds() > 3600:  # 1 hour
                    issues.append(f"Offline for more than 1 hour")
        
        if issues:
            alerts.append({
                "printer_id": f"{printer.get('site_id')}_{printer.get('serial')}",
                "model": printer.get("model"),
                "ip": printer.get("ip"),
                "issues": issues,
                "last_seen": printer.get("last_seen")
            })
    
    return {"alerts": alerts, "count": len(alerts)}


# ==================== RUN LOCALLY FOR TESTING ====================
if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*60)
    print("STARTING PRINTER CLOUD SERVER LOCALLY")
    print("="*60)
    print("Dashboard: http://localhost:8000/dashboard")
    print("API Docs:  http://localhost:8000/docs")
    print("Default admin username:", ADMIN_USERNAME)
    print("Password is taken from environment variable ADMIN_PASSWORD (or 'admin123' if not set)")
    print("="*60)

    uvicorn.run(app, host="0.0.0.0", port=8000)