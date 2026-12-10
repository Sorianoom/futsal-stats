# Futsal Stats

**A futsal team-management app built for real match days: live stats from the bench on an iPad,
offline-first, plus the team's discipline points, call-ups and an in-house fantasy league.**

**▶ [Try the live demo](https://sorianoom.github.io/futsal-stats/)** — a fictional team, no sign-up; changes are not saved.

I built it for my own futsal team (Spanish regional league), where the coaching staff uses it during
matches and the week's trainings. Everything is designed around one constraint: the assistant coach
has to log a substitution or a goal with one tap, in a sports hall with bad coverage, without
losing anything.

![Live match panel on an iPad: score, clock, players on court and bench](docs/screenshots/live-match.png)

## What it does

| Area | Features |
|---|---|
| **Live match** | Countdown clock that survives reloads, one-tap goals/assists/shots/steals/saves, rolling substitutions, red cards, undo as a stack, goal details on a court map. Works offline and syncs when the network comes back. |
| **Stats** | Minutes per player computed from stints, per-match and season tables, a 1–10 player rating, MVP. |
| **Discipline points** | The team's internal rulebook turned into code: weekly balance, light/serious infractions, automatic escalations and proposed sanctions that the head coach confirms. |
| **Call-ups** | Weekly ranking from the points, goalkeeper/field slots, starters to be decided. |
| **Trainings** | Sessions, attendance and lateness, which feed the points automatically. |
| **Fantasy league** | Players and coaches build squads from their real teammates; scores come from the match stats; market, bids and release clauses. |
| **Accounts** | Head coach, assistant coach, player and fantasy roles; single-use invitations, no open sign-up. |

<table>
  <tr>
    <td><img src="docs/screenshots/home.png" alt="Home"></td>
    <td><img src="docs/screenshots/match.png" alt="Match result and minutes played"></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/stats.png" alt="Season stats"></td>
    <td><img src="docs/screenshots/squad.png" alt="Squad"></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/callup.png" alt="Weekly call-up"></td>
    <td><img src="docs/screenshots/points.png" alt="Discipline points"></td>
  </tr>
</table>

*Screenshots use the fictional demo team from `backend/scripts/demo_data.py`, not real players.*

## Architecture

```mermaid
flowchart LR
  subgraph iPad["iPad (PWA, static Next.js export)"]
    UI[React 19 UI] --> Q[(IndexedDB outbox)]
    UI --> SW[Service worker]
    Q -- "POST /matches/{id}/sync<br/>idempotent batches" --> API
  end
  subgraph Vercel["Vercel (fra1)"]
    API[FastAPI · async SQLAlchemy]
  end
  API --> DB[(PostgreSQL · Neon)]
  SHARED[shared/fixtures JSON] -. same cases .-> UI
  SHARED -. same cases .-> API
```

Design decisions worth a look:

- **Event log, not mutable state.** Match events are append-only; undo is a compensating event
  (`voids_event_id`). IDs are UUIDv7 generated on the client, and `/sync` uses
  `ON CONFLICT DO NOTHING`, so retrying a batch after a timeout can never duplicate a goal.
- **The same rules in two languages.** Stint/minutes logic runs in TypeScript (offline, on the
  iPad) and in Python (authoritative, on the server). Both are tested against the same JSON
  fixtures in `shared/fixtures/`, so they cannot drift apart silently.
- **Resilient sync.** Network errors, 429 and 5xx retry every 5 s; validation errors every 45 s; a
  single rejected item is dropped with a warning instead of blocking the queue. Only a real
  two-device conflict asks the user to reload.
- **Security.** Short-lived JWT plus a rotating refresh token in an httpOnly cookie, with reuse
  detection and a grace window; login rate limiting stored in the database with HMAC-hashed keys
  (no IPs or emails in clear); strict CSP and security headers.
- **Domain first.** Pure functions in `backend/app/domain/` (stints, points, rating, fantasy) with
  no I/O, so the hard rules are tested without a database.

## Tech stack

**Frontend:** Next.js 16 (static export), React 19, TypeScript, Tailwind CSS v4, shadcn/ui,
IndexedDB, service worker, Vitest.
**Backend:** Python 3.13, FastAPI, SQLAlchemy (async), Alembic, Pydantic, pytest, ruff, mypy.
**Infra:** PostgreSQL (Neon), Vercel, GitHub Actions, Docker Compose for local development.

## Quality

- ~880 backend tests and ~1,160 frontend tests; CI runs ruff, mypy, pytest, ESLint, type-checking,
  Vitest and the production build on every push.
- Coverage target ≥ 80 % (≥ 95 % for the stint logic).
- 17 Alembic migrations, applied to the production database.

## Public demo

The [demo](https://sorianoom.github.io/futsal-stats/) is the real frontend built with `NEXT_PUBLIC_DEMO=1`
and served by GitHub Pages: instead of calling the API it replays responses recorded from a local
stack with the fictional team (`scripts/record_demo_snapshot.py`), shifting their dates to the current
week. Writes are not saved, except the live match, which lives on the device as it does offline.

## Run it locally with demo data

Requirements: Docker, [uv](https://docs.astral.sh/uv/), Node 24 with Corepack.

```bash
# 1. Database
docker compose up -d db

# 2. Backend (http://localhost:8000)
cd backend
export DATABASE_URL=postgresql+asyncpg://futsal:futsal@localhost:54329/futsal
export JWT_SECRET=$(python -c "import secrets; print(secrets.token_urlsafe(48))")
export COOKIE_SECURE=false
uv run alembic upgrade head
uv run python -m app.db.seed                                   # infraction catalog
uv run python -m app.cli create-user coach@example.com --role head_coach
uv run uvicorn app.main:app --port 8000 &
uv run python scripts/demo_data.py --email coach@example.com --password '<your password>'

# 3. Frontend (http://localhost:3000)
cd ../frontend
corepack enable && yarn install
NEXT_PUBLIC_API_URL=http://localhost:8000 yarn dev
```

The demo script creates a fictional squad, eight weeks of trainings, four played matches and a
few infractions through the real API, and leaves one match of today with the first half in play so
you can try the live panel. It refuses to run against anything that is not `localhost`.

## Project layout

```
backend/   FastAPI app: api/ (routes), domain/ (pure rules), db/ (repositories), migrations/
frontend/  Next.js app: live match, stats, points, call-ups, trainings, fantasy
shared/    JSON fixtures both test suites run against
docs/      Plan, decisions and the fantasy rules (in Spanish)
```

## Status

In production for my team since the 2026/27 season. Next: more match-day testing on a real iPad and
the fantasy league's second phase.

## Author

**Mario Soriano Morón** · AI Engineer · [LinkedIn](https://www.linkedin.com/in/mariosorianoom) ·
[GitHub](https://github.com/Sorianoom)

Built with an AI-assisted workflow (Claude Code), with every change reviewed and tested.

## License

[MIT](LICENSE)
