# AileadBooking SaaS

AileadBooking is a free, multi-client, AI-powered lead booking SaaS platform. It features multi-language support, automated follow-ups, analytics, escalation alerts, web chat, Google Calendar sync, admin panel, CRM integration, and a modern UI.

## Features

- Multi-language support (googletrans)
- Automated follow-ups
- Analytics dashboard
- Escalation alerts (Telegram)
- Web chat widget
- Google Calendar sync
- Admin panel (filter, export, notes)
- HubSpot CRM integration
- Multi-client/white-label support
- User authentication, registration, password reset
- Modern, responsive UI (Tailwind CSS)
- User registration, login, password reset
- Role-based access control (admin, agent, client)
- Multi-client data isolation
- Profile editing
- Audit logging (actions tracked in audit.log)
- Rate limiting and session expiration
- Dashboard with stats and leads

## Quick Start

1. **Clone the repo:**
   ```sh
   git clone https://github.com/MastaTrill/AileadBooking.git
   cd AileadBooking
   ```
2. **Install dependencies:**
   ```sh
   pip install -r requirements.txt
   playwright install
   ```
3. **Configure environment:**
   - Copy `.env.example` to `.env` and fill in your API keys.
4. **Run the app:**
   ```sh
   uvicorn main:app --reload
   ```
5. **Access the dashboard:**
   - Visit [http://localhost:8000/dashboard](http://localhost:8000/dashboard)

## Docker

To run with Docker:

```sh
docker build -t aileadbooking .
docker run -p 8000:8000 --env-file .env aileadbooking
```

## Deployment

- Configure your `.env` with production keys.
- Use a production server (e.g., Gunicorn + Uvicorn worker) for scaling.
- Set up HTTPS and a production database for real deployments.

## License

MIT
playwright codegen --save-storage=auth.json https://messages.google.com/web

```

Scan the QR code, then move the generated `auth.json` to your project folder on the server.

## Files

- `main.py` — FastAPI server, dashboard, (Twilio endpoint is optional)
- `watcher.py` — Google Messages automation bot (free SMS)
- `alerts.py` — Telegram alert integration
- `deploy.sh` — Full deployment script
- `requirements.txt` — Python dependencies
- `templates/dashboard.html` — Jinja2 dashboard template
- `invoice_template.md` — Client agreement/invoice template

## Security

- Protect your dashboard with Cloudflare Access or similar (free tier available)
- Never share your `.env` or `auth.json` files
- Rate limiting: 10 requests per minute per IP
- Session timeout: 30 minutes
- Passwords hashed with bcrypt
- Input validation for username and password

## Testing

- Run all tests:

    .venv\Scripts\python.exe -m pytest test_main.py --maxfail=3 --disable-warnings -v

## Deployment

- Dockerfile included for containerization
- Prepare for production with CI/CD and cloud hosting

## UI

- Modern dashboard template in templates/dashboard.html

## Next Steps

- Expand business logic, add more endpoints
- Integrate CI/CD for automated testing and deployment
- Enhance documentation as features grow
```
