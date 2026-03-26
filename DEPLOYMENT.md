# Deployment Guide

## Runtime Model

The current app is production-capable for a single-instance deployment with:

- FastAPI app server
- SQLite database on persistent disk
- database-backed sessions in the same SQLite file

Recommended next step:

- Keep SQLite for a small single VM or single container with mounted storage.
- Move to Postgres plus Redis before running multiple app instances, autoscaling, or high-traffic webhook workloads.

Why:

- SQLite is simple and works well on one instance.
- Postgres is the better long-term fit for shared writes, reporting, and safer concurrent access.
- Redis is the better fit for distributed sessions if you scale beyond one app instance.

## Production Environment Variables

Required for core AI and API behavior:

- `DATABASE_PATH`
- `GEMINI_API_KEY`
- `SMS_WEBHOOK_TOKEN`
- `SESSION_COOKIE_SECURE`
- `SESSION_COOKIE_SAMESITE`

Required for SMS sending and follow-ups:

- `TWILIO_ACCOUNT_SID`
- `TWILIO_AUTH_TOKEN`
- `TWILIO_NUMBER`

Required for CRM sync:

- `HUBSPOT_API_KEY`

Required for email notifications:

- `EMAIL_HOST`
- `EMAIL_PORT`
- `EMAIL_USER`
- `EMAIL_PASS`
- `EMAIL_FROM`
- `ADMIN_EMAIL`

Required for Telegram alerts:

- `TELEGRAM_ALERT_TOKEN`
- `TELEGRAM_ADMIN_ID`

Required for Google Calendar integration:

- `GOOGLE_CALENDAR_TOKEN_PATH`

Set this when frontend and backend are on different origins:

- `ALLOWED_ORIGINS`

Notes:

- `GOOGLE_CALENDAR_TOKEN_PATH` should point to a mounted `token.json` file already authorized for Calendar access.
- `DATABASE_PATH` should point to persistent storage, for example `/app/data/leads.db`.
- `SMS_WEBHOOK_TOKEN` should be a long random secret and validated by your SMS provider webhook config.
- `SESSION_COOKIE_SECURE=true` should be used in production behind HTTPS.
- `ALLOWED_ORIGINS` should be a comma-separated list of trusted frontend origins when CORS is needed.

## Single-Instance Production Checklist

1. Mount persistent storage for `DATABASE_PATH`.
2. Mount the Google Calendar `token.json` file and set `GOOGLE_CALENDAR_TOKEN_PATH`.
3. Set all secrets as environment variables in the host or container platform.
4. Serve the app behind HTTPS and a reverse proxy.
5. Restrict public exposure of admin routes.
6. Monitor `audit.log` and application logs.

## Scale-Up Recommendation

Move to Postgres and Redis when any of these become true:

- you want more than one app instance
- webhook traffic increases materially
- you need safer concurrent writes than SQLite can comfortably provide
- you want persistent session behavior across restarts and replicas

Suggested target architecture:

- Postgres for users, leads, notes, tags, appointments, follow-ups, and chat history
- Redis for session storage and short-lived queue/state workloads
- object storage or secret-managed volume for calendar credential files

## Frontend/API Integration

The dashboard now expects these API routes to be available:

- `GET /me`
- `GET /analytics/summary`
- `GET /leads`
- `POST /logout`

If you split frontend and backend onto different origins later, make sure you also:

- configure CORS
- use secure cookies
- keep session handling consistent across origins

## Local Docker Example

```sh
docker build -t aileadbooking:latest .
docker run -d \
  -p 8000:8000 \
  -e DATABASE_PATH=/app/data/leads.db \
  -e GEMINI_API_KEY=... \
  -e SMS_WEBHOOK_TOKEN=... \
  -e HUBSPOT_API_KEY=... \
  -e EMAIL_HOST=... \
  -e EMAIL_PORT=587 \
  -e EMAIL_USER=... \
  -e EMAIL_PASS=... \
  -e EMAIL_FROM=... \
  -e ADMIN_EMAIL=... \
  -e TELEGRAM_ALERT_TOKEN=... \
  -e TELEGRAM_ADMIN_ID=... \
  -e GOOGLE_CALENDAR_TOKEN_PATH=/app/secrets/token.json \
  -v aileadbooking-data:/app/data \
  -v %cd%/token.json:/app/secrets/token.json \
  aileadbooking:latest
```

## HTTPS Docker Deployment

For a public single-server deployment with automatic HTTPS, this repo now includes:

- `docker-compose.production.yml`
- `Caddyfile`

Prerequisites:

1. Point your domain DNS to the server running Docker.
2. Set `APP_DOMAIN` in the shell or environment before starting Compose.
3. Put your real Google Calendar OAuth token at `./secrets/token.json` if Calendar is enabled.
4. Fill the missing HubSpot and SMTP values in `.env`.

Example startup:

```sh
set APP_DOMAIN=app.example.com
docker compose -f docker-compose.production.yml up -d --build
```

What this does:

- runs the FastAPI app in one container
- mounts persistent storage for `/app/data/leads.db`
- mounts the `./secrets` folder read-only for Calendar access
- puts Caddy in front of the app for HTTPS on ports `80` and `443`

Notes:

- `SESSION_COOKIE_SECURE=true` and `SESSION_COOKIE_SAMESITE=none` are forced in the production Compose file for cross-origin HTTPS-safe cookies.
- If you do not have Calendar enabled yet, the app will still start; Calendar features will stay inactive until `./secrets/token.json` exists.
- If ports `80` or `443` are already in use, stop the conflicting service first.

## Integration Readiness Check

You can verify secrets and external integrations with:

```sh
.venv314\Scripts\python.exe scripts\check_integrations.py
```

This checks:

- Gemini connectivity
- HubSpot key presence
- SMTP credential completeness and login
- Google Calendar token availability
