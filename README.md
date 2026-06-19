# Telegram Job Group Discovery & Auto Posting AI Agent

This repository contains a Python-based autonomous agent for managing Telegram job marketing and community outreach for JobMagica AI.

## What it does

- Discovers job-related Telegram groups using AI-powered keyword expansion
- Qualifies groups before joining
- Generates unique promotional content automatically
- Posts across Telegram groups with scheduling, retries, and rate-limit protection
- Logs activity to PostgreSQL and Google Sheets
- Generates daily summary reports
- Supports multiple Telegram accounts with session management

## Structure

- `agent/` - core modules
- `main.py` - orchestration and scheduler
- `.env.example` - environment variables
- `requirements.txt` - Python dependencies
- `Dockerfile` - container build instructions

## Setup

1. Copy `.env.example` to `.env` and fill in values.
2. Create a PostgreSQL database and update `DATABASE_URL`.
3. Create a Google service account and download credentials JSON.
4. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

```bash
python main.py
```

Start the dashboard:

```bash
python dashboard.py
```

## Docker

```bash
docker build -t telegram-job-agent .
docker run --env-file .env telegram-job-agent
```

## Notes

- Store Telegram session files in a secure directory defined by `TELEGRAM_SESSION_DIR`.
- Make sure Telegram API credentials are valid and allowed for your accounts.
- Customize keyword lists and content sources in `.env`.
- The first run will create database tables automatically.
