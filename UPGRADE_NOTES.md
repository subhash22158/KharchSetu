# KharchSetu upgrade notes (branch `feature/kharchsetu-upgrade`)

**STATUS: UNTESTED.** The authoring environment could not install Django (PyPI blocked), so
nothing here has been run. Only Python/JS syntax and template-tag balance were checked.
Run these on your machine before merging:

```
git checkout feature/kharchsetu-upgrade
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate          # adds 2 columns + 1 column; no data is deleted
python manage.py test accounts dashboard budget
python manage.py runserver
```
Back up your MySQL database first (`mysqldump`). Migration `accounts/0004` only *adds* `user_code`
and `mobile_normalized` and back-fills them; legacy duplicate mobile numbers keep NULL
(first account wins) so the unique constraint cannot make the migration fail.

## Settings you must check (settings.py is not in the repo, so it could not be reviewed)
- `CSRF_TRUSTED_ORIGINS=https://your-domain` and `SESSION/CSRF_COOKIE_SECURE=True` when on HTTPS.
- `STATICFILES_DIRS` must include `BASE_DIR / "static"` (the logo already depends on this).
- `LOGIN_OTP_REQUIRED` (default True). Set False to log in with password only.
- Production needs a shared cache (Redis/DB cache) for login lockout to work across workers.
- Email: `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`. SMS: `TWILIO_*` (see README_DEPLOYMENT_HINGLISH.md).

## Changes and why
| File | Change |
|---|---|
| `static/css/kharchsetu.css`, `static/js/{app,slideshow,dashboard-charts}.js` | New design system, 32-image slideshow, charts |
| `static/bg/bg-01..32.webp` | Locally generated abstract finance backgrounds (344 KB total) |
| `dashboard/templates/base/app_base.html` | Shared layout, mobile menu (replaces per-page duplicated CSS) |
| `dashboard/views.py`, `dashboard.html` | Old template was truncated (no `</html>`). Rebuilt: 7 charts, 5 presets + custom range, budget usage, empty states |
| `accounts/models.py`, `migrations/0004` | `user_code` (unique ID), `mobile_normalized` (unique) |
| `accounts/utils.py` | Normalisation, image validation, OTP hashing, login lockout |
| `accounts/views.py`, `urls.py` | Login by username/ID/email/mobile; signup email-OTP step; OTP no longer printed to console; secure OTP generation; no silent email failure |
| `accounts/forms.py` | Unique email/mobile (normalised), image content validation, password checked against user attributes |
| `accounts/templates/accounts/{auth_base,login,Signup,verify_otp,change_password}.html` | Restyled |
| `budget/*` | Alert threshold field, over/warn alerts, 6-month history chart, restyled |
| `ledger/views.py` | Malformed `date_from/date_to` no longer cause HTTP 500 |

## Root causes found
1. Truncated `dashboard.html` -> broken page/charts; charts relied on a CDN and covered 2 of 7 required views.
2. `signup` rendered `accounts/signup.html` but the file is `Signup.html` -> crash on Linux hosts.
3. CSRF 403 (likely): old OTP page reloaded itself on expiry (`window.location.reload()`), re-POSTing a stale form;
   Django rotates the CSRF token on `login()`. Also double-submits. Fixed by removing the reload and adding single-submit protection.
   The environment-specific cause (trusted origins/cookie flags) could not be checked without `settings.py`.
4. Login OTP emails were sent with `fail_silently=True` in a background thread, and OTPs were printed to the console.
5. Profile edit allowed duplicate mobile numbers; photo check trusted the client's content-type.

## NOT done / BLOCKED
- Real photographs (30+ 4K): sandbox cannot download from the internet. Slideshow uses generated art; drop your own
  `bg-01.webp ... bg-NN.webp` into `static/bg/` and update `data-count` in the two base templates.
- Chart.js loads from jsDelivr (pinned 4.4.1). Vendor it locally (`npm pack chart.js`) for offline/strict-CSP use.
- Restyle of income, expense, ledger, profile, forgot-password pages (they still use their own old CSS).
- Forgot-password: still reveals whether an account exists; mobile verification at signup; verified email/mobile change flow.
- Branded PDF (logo, page numbers, charts) and PDF/ledger improvements: existing ledger PDF/Excel left as-is.
- Email OTP delivery, SMS OTP: BLOCKED (no SMTP/Twilio credentials). Responsive/browser/console testing: NOT done.

## Update: chart grouping
Income/expense charts can be grouped Daily/Weekly/Monthly/Yearly (`?group=`), plus an "All time" range and total/average/highest stats per chart. UNTESTED like the rest.

## Update: Graph report
`/dashboard/reports/` (nav: Reports): filter form (dates, type, payment mode, category, bins) -> 3 pie charts + transaction-size histogram, print and ledger-PDF link. Reads the `Ledger` table (same source as the PDF export). UNTESTED.
