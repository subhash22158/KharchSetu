# KharchSetu – setup, email/SMS and deployment notes

## Security
- This package intentionally excludes `.env`, database files, Git history and virtual environments.
- Never commit `.env`, SMTP app passwords, Twilio credentials, or production database credentials.
- Configure environment variables on the hosting provider's dashboard.

## Email (login OTP and forgot-password email OTP)
Set these environment variables on the host:
- `EMAIL_HOST_USER` = your sending Gmail address
- `EMAIL_HOST_PASSWORD` = Gmail App Password (not your normal Gmail password)
- `DEFAULT_FROM_EMAIL` = `KharchSetu <your-sending-address@example.com>` (optional)

The login and email password-reset OTP flows use Django SMTP. If email credentials are absent or wrong, messages will not arrive; check provider logs.

## SMS (forgot password by registered mobile)
This project supports Twilio SMS when configured. Set:
- `TWILIO_ACCOUNT_SID`
- `TWILIO_AUTH_TOKEN`
- `TWILIO_FROM_NUMBER` (a Twilio SMS-enabled number in E.164 format, e.g. `+1...`)

The destination number stored in the user's profile must be in E.164 format for international sending, e.g. `+91XXXXXXXXXX`. Indian SMS delivery may require an eligible sender, local compliance/DLT configuration, and an account that supports India. Do not advertise SMS OTP as live until you have tested real delivery. If these variables are missing, the app shows an error instead of pretending the OTP was sent.

## Run locally
1. Create a virtual environment and install `requirements.txt`.
2. Create your own `.env` with database settings and a strong `DJANGO_SECRET_KEY`.
3. Run `python manage.py migrate`.
4. Run `python manage.py collectstatic --noinput` for deployment.
5. For LAN testing only, run `python manage.py runserver 0.0.0.0:8000` and allow TCP 8000 only on a trusted Private network. Do not expose Django's development server to the public internet.

## Production deployment
A public URL requires a hosting account and a production database. Configure at minimum:
- `DJANGO_DEBUG=False`
- `DJANGO_SECRET_KEY` = long random secret
- `DJANGO_ALLOWED_HOSTS` = your actual domain(s), comma-separated
- `CSRF_TRUSTED_ORIGINS` = `https://your-domain.example` (scheme included)
- `MYSQLDATABASE`, `MYSQLUSER`, `MYSQLPASSWORD`, `MYSQLHOST`, `MYSQLPORT`
- email and SMS variables above if those services are enabled

Use a managed host that supports Django and MySQL, configure HTTPS, persistent media storage for profile photos, database backups, and run migrations during release. A private LAN IP is not a permanent public URL. Deployment cannot be published from this source package without the owner's hosting/domain account and secrets.
