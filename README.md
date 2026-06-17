# AKHLAK — Sistem Penilaian PT Energi Nusantara

A simple employee 360° evaluation app built around the six BUMN **AKHLAK**
values (Amanah, Kompeten, Harmonis, Loyal, Adaptif, Kolaboratif).

- **Backend:** Flask (chosen over Django for simplicity + Vercel serverless)
- **Database:** Supabase Postgres (via the Supavisor pooler)
- **Frontend:** server-rendered Jinja templates + plain CSS (no build step)
- **PDF reports:** fpdf2 (pure Python, Vercel-friendly)

## Roles & menus

| Role | Menus |
|------|-------|
| **Karyawan** | Dashboard · Isi Penilaian · Hasil Penilaian · Profil |
| **CEO / Owner** | same as Karyawan |
| **HR / Admin** | Dashboard · Data Karyawan · Periode Penilaian · Monitoring · Gap Analysis · Laporan |

- **Isi Penilaian:** pick a colleague → 6-question AKHLAK survey across 2 pages
  (Likert 1–5), tied to the active period. Self-assessment is included.
- **Hasil Penilaian:** anonymous AKHLAK score + per-value breakdown + history per period.
- **Periode Penilaian:** CRUD, activate/deactivate (one active at a time),
  stats for active/incoming/completed/total.
- **Monitoring:** submission progress grouped by department, filter by
  department + period, "Kirim Pengingat".
- **Gap Analysis:** self vs. peer assessment per AKHLAK value + IDP recommendations.
- **Laporan:** PDF download — Individu, Divisi, Talent Mapping, IDP — filtered by period.

## Run locally

```bash
cd akhlak
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# .env already contains the Supabase DATABASE_URL
python seed.py --reset      # create tables + demo data
python wsgi.py              # http://127.0.0.1:5001
```

### Demo accounts (password = `password`)

| Username | Role |
|----------|------|
| `hr`   | HR / Admin |
| `budi` | Karyawan |
| `ceo`  | CEO / Owner |

(every seeded employee also has a login using their first name)

## Deploy to Vercel

1. Push this folder to a Git repo and import it in Vercel.
2. In **Project Settings → Environment Variables**, add the contents of `.env`
   (`DATABASE_URL`, `SECRET_KEY`, optionally `SUPABASE_URL`/`SUPABASE_KEY`).
   Keep using the **pooler** host (`...pooler.supabase.com:6543`) — the direct
   `db.<ref>.supabase.co` host is IPv6-only and won't work on serverless.
3. Static assets live in `static/` at the project root. `vercel.json` maps
   `/static/*` to that folder via `@vercel/static` (relative `dest`, no leading
   slash — see [this fix](https://stackoverflow.com/questions/79648210)). Deploy.
4. Run `python seed.py` once locally (it writes to the same Supabase DB) or
   create data through the UI.

## Project layout

```
akhlak/
├── api/index.py        # Vercel entrypoint (WSGI app)
├── wsgi.py             # local dev entrypoint
├── config.py           # loads .env, DB config
├── seed.py             # schema + demo data
├── vercel.json
├── requirements.txt
└── app/
    ├── __init__.py     # app factory, auth decorators
    ├── extensions.py   # SQLAlchemy instance
    ├── models.py       # Employee, User, Period, Evaluation, Score
    ├── akhlak.py       # the 6 AKHLAK questions + Likert scale
    ├── services.py     # score / gap / monitoring aggregation
    ├── reports.py      # PDF generation
    ├── auth.py         # login / logout
    ├── employee.py     # Karyawan + CEO routes
    ├── hr.py           # HR / Admin routes
    ├── templates/
static/
    ├── css/style.css
    └── favicon.svg
```
