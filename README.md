# DocOrganizer

AI document automation API built with Django, Django REST Framework and Celery.

Upload documents or connect an email inbox. DocOrganizer files emails into auto-created folders
(by sender, domain or subject), reads documents with AI, sorts them into **Sections**
(Invoices, Contracts, Resumes…) and extracts their data.

This is an **API-only backend** (REST + JWT) — build any frontend on top of it.

## Features

- **Auth** — email/password with email verification, Google Sign-In, password reset, JWT tokens
- **Documents** — upload files; AI classifies them, extracts structured data and sorts them into sections
- **Sections** — browse documents by category and export a section as CSV
- **AI jobs & automations** — run custom AI instructions on a document, save them as reusable automations, download results as Word (.docx)
- **Email inbox** — connect a mailbox over IMAP (read-only) or import `.eml` files; attachments are processed automatically
- **Background processing** — Celery workers with Redis; mailboxes sync every 15 minutes

## Tech stack

Python · Django · Django REST Framework · SimpleJWT · Celery · Redis · PostgreSQL 16 · Anthropic Claude API · Docker

## Getting started

Copy your settings into `.env`, then:

```bash
docker compose up --build
docker compose exec web python manage.py createsuperuser
```

| Service | URL |
|---|---|
| API docs (Swagger) | http://localhost:8002/api/v1/docs/ |
| API docs (ReDoc) | http://localhost:8002/api/v1/redoc/ |
| Admin | http://localhost:8002/admin/ |
| pgAdmin | http://localhost:2200 |

Run tests:

```bash
docker compose exec web python manage.py test apps
```

## Project structure

```
docorganizer/
├── docorganizer/     settings, urls, celery, wsgi/asgi
├── api/              REST API (/api/v1/) — urls/, views/, serializers/ (one file per feature), permissions.py
├── apps/
│   ├── common/       shared base model
│   ├── accounts/     users, profiles/plans, email sending, Google login
│   ├── documents/    folders, documents, automations, jobs, AI services
│   └── inbox/        mailbox, emails, IMAP sync
├── Dockerfile
├── docker-compose.yml
└── entrypoint.sh
```

## API overview

All endpoints are under `/api/v1/` and require `Authorization: Bearer <access>` unless public.
See Swagger for full details.

| Area | Endpoints |
|---|---|
| Auth | `auth/register/`, `auth/login/`, `auth/google/`, `auth/token/refresh/`, `auth/logout/`, `auth/verify-email/`, `auth/password/…`, `auth/me/`, `auth/plans/` |
| Documents | `documents/`, `documents/{id}/`, `documents/{id}/download/`, `documents/{id}/reprocess/`, `documents/{id}/jobs/` |
| Jobs | `jobs/`, `jobs/{id}/`, `jobs/{id}/download/` |
| Automations | `automations/`, `automations/{id}/` |
| Sections | `sections/`, `sections/{category}/`, `sections/{category}/csv/` |
| Folders | `folders/`, `folders/{id}/` |
| Mailbox | `mailbox/`, `mailbox/sync/` |
| Emails | `emails/`, `emails/{id}/`, `emails/{id}/raw/`, `emails/import/` |
| Health | `health/` |
