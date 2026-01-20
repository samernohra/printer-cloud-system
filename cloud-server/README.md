# Printer Cloud Server - Production Deployment Guide

Complete printer monitoring system with cloud dashboard and network bot.

## 🚀 Quick Start (Local Development)

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Create `.env` file:**
   ```bash
   ADMIN_USERNAME=your_admin_username
   ADMIN_PASSWORD=your_secure_password
   ```

3. **Run server:**
   ```bash
   python main.py
   ```

4. **Access dashboard:**
   - Open http://localhost:8000/dashboard
   - Login with your admin credentials

## 📦 Deployment to Free Cloud Hosting

### Option 1: Render.com (Recommended for Beginners)

**Step 1: Prepare Your Code**
- Make sure all files are committed to Git
- Create a GitHub repository (see below)

**Step 2: Deploy on Render**
1. Go to https://render.com and sign up (free)
2. Click "New +" → "Web Service"
3. Connect your GitHub repository
4. Configure:
   - **Name:** printer-cloud-server
   - **Environment:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Add Environment Variables:
   - `ADMIN_USERNAME` = your admin username
   - `ADMIN_PASSWORD` = your secure password
6. Click "Create Web Service"
7. Wait 2-3 minutes for deployment
8. Your URL will be: `https://printer-cloud-server.onrender.com`

**Step 3: Update Bot Configuration**
Edit `printer-bot/config.ini`:
```ini
[CLOUD]
cloud_url = https://printer-cloud-server.onrender.com
```

### Option 2: Railway.app

1. Go to https://railway.app and sign up
2. Click "New Project" → "Deploy from GitHub repo"
3. Select your repository
4. Railway auto-detects Python
5. Add Environment Variables:
   - `ADMIN_USERNAME`
   - `ADMIN_PASSWORD`
6. Deploy automatically starts
7. Get your public URL from Railway dashboard

### Option 3: Google Cloud Run (Free Tier)

1. Install Google Cloud SDK
2. Create project: `gcloud projects create printer-cloud`
3. Build container: `gcloud builds submit --tag gcr.io/printer-cloud/server`
4. Deploy: `gcloud run deploy --image gcr.io/printer-cloud/server --platform managed`
5. Set environment variables in Cloud Console

## 🔒 Security Checklist

- ✅ Admin credentials from environment variables (not hardcoded)
- ✅ Session-based authentication for dashboard
- ✅ Token-based authentication for bot uploads
- ⚠️ **TODO:** Add HTTPS (automatic on Render/Railway)
- ⚠️ **TODO:** Add rate limiting for production
- ⚠️ **TODO:** Replace file-based DB with PostgreSQL for scale

## 📁 Project Structure

```
cloud-server/
├── main.py              # FastAPI server
├── requirements.txt     # Python dependencies
├── Procfile            # For Render/Railway
├── runtime.txt         # Python version
├── data/               # JSON database (auto-created)
│   ├── printers.json
│   ├── bots.json
│   ├── users.json
│   └── ...
└── .env                # Environment variables (NOT in git)

printer-bot/
├── bot.py              # SNMP monitoring bot
├── config.ini          # Bot configuration
└── requirements.txt    # Bot dependencies
```

## 🔧 API Endpoints

- `GET /` - Welcome page
- `GET /dashboard` - Web dashboard (login required)
- `POST /api/register` - Register new bot
- `POST /api/upload` - Upload printer data (requires Bearer token)
- `GET /api/printers` - Get all printers (requires session token)
- `GET /api/alerts` - Get printer alerts
- `GET /health` - Health check

## 📝 Environment Variables

Create a `.env` file in `cloud-server/` directory:

```env
ADMIN_USERNAME=your_admin_username
ADMIN_PASSWORD=your_secure_password_here
```

**IMPORTANT:** Never commit `.env` to Git! It's already in `.gitignore`.

## 🐛 Troubleshooting

**Dashboard shows "Unauthorized":**
- Make sure you logged in and have a valid session token
- Check browser console for errors

**Bot can't upload data:**
- Verify `cloud_url` in bot's `config.ini` is correct
- Check bot has valid `api_token` (register bot first)
- Ensure server is accessible from bot's network

**Server won't start:**
- Check Python version: `python --version` (need 3.8+)
- Install dependencies: `pip install -r requirements.txt`
- Check port 8000 is not in use

## 📞 Support

For issues or questions, check:
1. Server logs (console output)
2. Bot logs (`printer_bot.log`)
3. Browser console (F12) for frontend errors

## 🎯 Next Steps for Production

1. **Database:** Replace JSON files with PostgreSQL
2. **HTTPS:** Already handled by hosting platform
3. **Monitoring:** Add health checks and alerts
4. **Backup:** Set up automated backups of data directory
5. **Scaling:** Use Redis for session storage
6. **Rate Limiting:** Add API rate limits

---

**Made for beginners, ready for production!** 🚀
