# AI Job Hunting Workspace

A personal job-matching, application-preparation, and tracking workspace.
It collects jobs from sources you authorize, scores them against your
resume and preferences with an explainable deterministic model (optionally
enriched by an LLM), helps you prepare tailored application drafts, and
tracks your pipeline through interviews and follow-ups.

**Human-in-the-loop by design:** approving a job, approving an exact draft
version, completing the final checklist, and confirming submission are
separate, audited checkpoints. The app never submits an application for
you — you always review the final content and submit it yourself on the
employer's site.

## Features

- **Accounts & profile** — password auth (Argon2id) with rotating,
  revocable refresh tokens, login throttling, and a structured profile /
  job-preferences model (roles, skills, locations, work modes, salary,
  exclusions).
- **Resume workspace** — private, versioned PDF/DOCX uploads with local
  text extraction; files are never served as static assets.
- **Job collection** — public career pages (robots.txt-aware, bounded
  requests, SSRF-guarded) and job-alert emails via a read-only,
  user-authorized Gmail connection, with an owner-only review queue for
  unrecognized alert formats. Manual job import is always available.
- **Explainable matching** — a deterministic weighted score with a
  confidence value based on how much data was available (see below).
  Optional OpenAI analysis adds evidence-checked commentary; it can never
  override a hard preference mismatch or approve a job.
- **Application preparation** — versioned AI drafts (tailored resume,
  cover letter, recruiter message, suggested answers) that cite your
  resume/job context, with `[USER INPUT REQUIRED]` placeholders instead of
  invented answers, plus a mandatory approval checklist and audit trail.
- **Dashboard & tracking** — application pipeline, notes, interview and
  follow-up scheduling, and analytics computed from your own records
  (conversion rates are suppressed until the sample is meaningful).
- **Scheduled automation** — a separate worker process collects and
  re-matches on a six-hour schedule under a PostgreSQL advisory lock,
  with a transactional notification outbox (in-app, plus optional email
  with retries and quiet hours).

## Architecture

```mermaid
flowchart LR
  Browser[React + TypeScript dashboard] -->|REST /api/v1| API[FastAPI modular monolith]
  API --> DB[(PostgreSQL)]
  API --> Storage[Private resume storage]
  API --> Registry[Connector registry]
  Registry --> Pages[Public career pages]
  Registry --> Gmail[Gmail job alerts, read-only OAuth]
  API --> Matching[Deterministic matching]
  Matching -. optional, evidence-validated .-> OpenAI[OpenAI structured analysis]
  API --> Workflow[Review, drafts, approval, audit]
  Worker[Scheduled worker] --> DB
  Worker --> Registry
  Browser -->|manual submission| Employer[Employer application site]
```

Backend code is layered as `api → services → repositories → models`, with
Alembic migrations for every schema change. The worker runs separately
from the API; FastAPI startup never owns background schedules.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy (async), Alembic, Pydantic |
| Database | PostgreSQL 16 |
| Frontend | React, TypeScript, Vite, Vitest |
| AI (optional) | OpenAI structured outputs, disabled unless configured |
| Deployment | Docker Compose (dev + hardened production profile with Caddy TLS) |
| CI | GitHub Actions: Ruff + pytest (PostgreSQL service), ESLint + Vitest + build |

## Quickstart (Docker)

```bash
cp .env.example .env        # set a strong POSTGRES_PASSWORD and JWT_SECRET
docker compose up --build -d
docker compose exec backend python -m alembic upgrade head
```

Then open the UI at <http://localhost:5173>, the API health check at
<http://localhost:8000/api/v1/health>, and interactive API docs at
<http://localhost:8000/docs>. PostgreSQL is exposed on localhost:5433.
Migrations are applied explicitly; Compose does not run them for you.

For local (non-Docker) development, test instructions, and every
environment variable, see [docs/testing-guide.md](docs/testing-guide.md)
and `.env.example`. AI features stay off until `OPENAI_API_KEY` is set and
`MATCHING_AI_ENABLED=true`.

## Deploy the free demo (Render)

`render.yaml` is a [Render Blueprint](https://render.com/docs/blueprint-spec)
that creates the whole demo on free tiers: a PostgreSQL database
(`job-hunting-db`), the FastAPI backend as a Docker web service
(`job-hunting-api`, migrations run on boot), and the React frontend as a
static site (`job-hunting-web`), all in Render's Singapore region.

1. In the [Render Dashboard](https://dashboard.render.com), choose
   **New → Blueprint** and connect this repository.
2. Render reads `render.yaml`, shows the three resources, and creates them
   on the free plans. No secrets need typing: `DATABASE_URL` is wired from
   the database and `JWT_SECRET` is generated.
3. When the deploy finishes, open the frontend URL Render assigned and
   register an account. The API health check is at
   <https://job-hunting-api.onrender.com/api/v1/health>.

**Live demo:** <https://job-hunting-web-brvm.onrender.com> — register an
account to try it. It runs on Render's free tiers, so the caveats below
apply (first load after idle can take about a minute).

Free-tier caveats, honestly: the backend sleeps after ~15 minutes without
traffic and takes about a minute to wake; the free database expires 30 days
after creation; uploaded resumes live on ephemeral disk and disappear on
redeploy; and the scheduled worker, Gmail alerts, OpenAI enrichment, and
email notifications are not part of the demo. For a permanent deployment,
use `docker-compose.production.yml` on a small VPS instead (see
[docs/deployment-guide.md](docs/deployment-guide.md)).

## How matching works

Each job is scored on the criteria that have enough data, then normalized:

```
score = sum(criterion_score × weight) / sum(weights of available criteria)
```

Default weights: skills 40%, experience 20%, role 15%, location/work mode
15%, salary 10% (configurable via `MATCHING_WEIGHTS`). Confidence is the
share of total weight that had data, so a high score on thin data is
visibly less trustworthy. Required skills count double within the skills
criterion; missing salary/experience data is treated as unknown, never as
zero; a salary band above your preferred maximum is a plus, not a miss;
and remote jobs are not penalized for their listed location. Hard
preference conflicts (excluded company/role, incompatible location, work
mode, or employment type) are flagged as `MISMATCH` regardless of score.

## Security highlights

- Argon2id password hashing; refresh tokens stored only as SHA-256
  digests, rotated on use, and revoked by family on replay or logout.
- Login rate limiting keyed by a hashed client/email fingerprint (raw IP
  and email are not stored).
- All data access is authenticated and scoped to the owning user; resume
  files use private storage with opaque keys and ownership checks.
- Career-page fetching validates public destinations (including DNS
  resolution), respects robots.txt, and is request-bounded. No CAPTCHA
  bypass, portal passwords, cookies, or authenticated scraping anywhere.
- External job/email content is treated as untrusted prompt input; AI
  output is schema- and evidence-validated, and contact details are
  withheld from the provider.
- The production Compose profile runs non-root services, mounts secrets
  as files, keeps PostgreSQL off the host network, and terminates TLS at
  Caddy with defensive headers. Production settings reject development
  secrets and insecure CORS origins at startup.

## Honest limitations

- **Job portals are not directly connected.** LinkedIn, Naukri, Indeed,
  and similar portals have no authorized API/feed integration here;
  collection works through public career pages and Gmail job alerts, or
  manual import. The portal-connections screen says exactly this.
- **Gmail, OpenAI, and SMTP are implemented but not live-verified** — no
  provider credentials were available during development, so those paths
  are covered by mocked tests and stay fail-closed/disabled until
  configured and tested with a controlled account.
- **Not deployed.** The production profile is built and locally
  validated (including a localhost TLS handshake), but there is no public
  deployment or domain certificate yet. Browser tokens currently live in
  `sessionStorage`; an HttpOnly cookie/session design is planned before
  any public launch.
- Resume parsing is local heuristic extraction; scanned PDFs are marked
  `NEEDS_OCR` (no OCR yet).

See [docs/known-limitations.md](docs/known-limitations.md) and
[docs/security-review.md](docs/security-review.md) for the full list.

## Documentation

- [Architecture](docs/architecture.md) ·
  [Requirements](docs/requirements.md) ·
  [Database design](docs/database-design.md) ·
  [API specification](docs/api-specification.md)
- [Deployment guide](docs/deployment-guide.md) ·
  [Testing guide](docs/testing-guide.md) ·
  [Security review](docs/security-review.md) ·
  [Known limitations](docs/known-limitations.md) ·
  [Implementation plan](docs/implementation-plan.md)

## License

[MIT](LICENSE)
