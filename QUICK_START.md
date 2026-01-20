# ⚡ Quick Start Checklist

Use this checklist to deploy your printer cloud system step by step.

## ✅ Pre-Deployment Checklist

- [ ] Created `.env` file in `cloud-server/` with admin credentials
- [ ] Tested locally - dashboard login works
- [ ] All data cleared (if starting fresh)
- [ ] Git repository initialized
- [ ] Code committed to Git

## 🚀 Deployment Steps

### Step 1: GitHub Setup
- [ ] Created GitHub account
- [ ] Created new repository: `printer-cloud-system`
- [ ] Pushed code to GitHub
- [ ] Verified files are on GitHub (no .env file!)

### Step 2: Render.com Setup
- [ ] Signed up at render.com
- [ ] Created new Web Service
- [ ] Connected GitHub repository
- [ ] Set Root Directory: `cloud-server` ⚠️
- [ ] Set Build Command: `pip install -r requirements.txt`
- [ ] Set Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- [ ] Added Environment Variable: `ADMIN_USERNAME`
- [ ] Added Environment Variable: `ADMIN_PASSWORD`
- [ ] Deployed successfully
- [ ] Got public URL: `https://your-app.onrender.com`

### Step 3: Testing
- [ ] Opened public URL in browser
- [ ] Dashboard loads (login page)
- [ ] Login works with admin credentials
- [ ] Dashboard shows empty (no printers yet)

### Step 4: Bot Configuration
- [ ] Updated `printer-bot/config.ini` with public URL
- [ ] Cleared old bot credentials (bot_id, site_id, api_token)
- [ ] Ran `python bot.py register` to register with live server
- [ ] Bot got new credentials

### Step 5: Full System Test
- [ ] Ran bot: `python bot.py`
- [ ] Bot discovered printers
- [ ] Bot uploaded data to live server
- [ ] Dashboard shows printers
- [ ] Stats update correctly

## 🎉 Success!

If all checkboxes are checked, your system is live and working!

---

**Need help?** See `DEPLOYMENT_GUIDE.md` for detailed instructions.
