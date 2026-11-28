# KharchSetu

**Personal Finance Manager** — Plan • Track • Save • Grow

A Django personal finance application for tracking income, expenses and a combined ledger, with OTP-protected login, PDF/Excel reports and a responsive dashboard.

Developed by Subhash Kumar.

---

## Highlights

- OTP-verified login, signup, profile settings and password reset flows
- Income, expense, custom category and unified ledger management
- Dashboard totals calculated from the signed-in user's own records
- PDF and Excel report exports
- Cinematic, self-hosted background slideshows on the login page and dashboard
  (Ken Burns motion + cross-fade, WebP assets, reduced-motion support)
- Brand logo on login, dashboard header, footer, favicon and app icons

## Tech stack

- Python 3.12, Django 5.2
- SQLite for local development, MySQL for production
- HTML/CSS/JavaScript templates
- WhiteNoise for static file serving, Gunicorn for WSGI

## Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open <http://127.0.0.1:8000/login/>.

For local development the database defaults to SQLite (`db.sqlite3`), so MySQL is
not required to run the project.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | development key | **Set a long random value in production** |
| `DJANGO_DEBUG` | `1` | Set `0` in production |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1],testserver` | Comma-separated hosts |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | empty | e.g. `https://kharchsetu.example.com` |
| `DB_ENGINE` | `sqlite` | Set `mysql` to use MySQL |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | — | MySQL connection |
| `DJANGO_EMAIL_BACKEND` | console backend | Configure SMTP in production |
| `DJANGO_SECURE_SSL_REDIRECT` | `1` when `DEBUG=0` | HTTPS redirect |

Production checklist:

```bash
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=<long-random-value>
DJANGO_ALLOWED_HOSTS=kharchsetu.example.com
DB_ENGINE=mysql
gunicorn KharchSetu.wsgi:application
```

## Tests

```bash
python manage.py test
```

The suite covers login rendering and self-hosted backgrounds, signup and
password-reset routes, dashboard authentication, dashboard totals and
cross-user data isolation.

## Project layout

```
KharchSetu/       settings, URLs, WSGI/ASGI entry points
accounts/         authentication, OTP, profile, password reset
dashboard/        dashboard view and template
expenses/         expense records and custom categories
income/           income records
ledger/           combined ledger, PDF and Excel exports
static/image/     brand logo, app icons and background photography
```

## Background imagery

The login and dashboard slideshows use five self-hosted images in
`static/image/` (`bg-01-desk.webp` … `bg-05-mobile.webp`), each 1920×1080 WebP
between 45 KB and 235 KB. No external image CDN is required.

Motion respects the operating system's `prefers-reduced-motion` setting.
