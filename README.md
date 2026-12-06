<div align="center">

<img src="frontend/public/favicon.svg" width="72" height="72" alt="Inquira logo" />

# Inquira

**Ask your data anything. Get answers you can trust.**

Open-source AI analytics copilot. Ask questions in plain language and get **validated, read-only SQL**,
an instant chart, and a clear answer, streamed live from your own warehouse.

[![CI](https://github.com/UditKaushish/inquira/actions/workflows/ci.yml/badge.svg)](https://github.com/UditKaushish/inquira/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB)
![React + TypeScript](https://img.shields.io/badge/react-typescript-61DAFB)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

[Quick start](#quick-start) · [Features](#features) · [Guest demo](#guest-demo-mode) · [Architecture](docs/ARCHITECTURE.md) · [Security](SECURITY.md) · [API](docs/API.md)

</div>

---

<p align="center"><img src="docs/assets/workspace.png" alt="Inquira answering 'What was total revenue by month in 2017?' with a summary, a line chart, and the SQL tab" width="900" /></p>

> *"Which product categories drove the most revenue last quarter, and how is that trending?"*
>
> Inquira reads your schema, writes the SQL, checks it can't modify anything, runs it, and answers with
> the numbers in bold, a chart, and the exact query, so you can verify every claim.

## Why Inquira

Most text-to-SQL demos stop at "the model wrote some SQL". Inquira is built to sit in front of real data:

- **Safe by construction.** Every model-generated query is parsed into an AST and rejected unless it is a single
  read-only `SELECT` over known tables. Adapters additionally open read-only sessions. No `DROP`, no `COPY`,
  no `read_csv('/etc/passwd')`.
- **Shows its work.** Every answer comes with the SQL, the steps it took, its assumptions, and the raw rows.
- **Self-correcting.** If the database rejects a query, the real error goes back to the model to fix,
  within a bounded number of attempts.
- **Bring your own everything.** Any warehouse, any model, including fully local models via Ollama or vLLM,
  so no data has to leave your network.
- **Two minutes to first answer.** A guided onboarding flow and a bundled 100k-order demo dataset.

## Features

| | |
|---|---|
| **Natural language → SQL** | Dialect-aware generation for DuckDB, PostgreSQL, MySQL, Snowflake, SQLite |
| **Live streaming** | Watch each stage (schema → context → SQL → validate → run → summarise) over SSE |
| **Auto-charts** | Bar, line, pie and KPI tiles, with model suggestions validated against the real result |
| **Conversations** | Follow-ups like *"now only for 2018"* reuse earlier context |
| **Business knowledge** | Teach metric definitions and glossary terms once, and every answer respects them |
| **Multi-model** | Google Gemini, Anthropic Claude, OpenAI, or any OpenAI-compatible endpoint |
| **Team ready** | Admin/member roles, invites, audit log of every question and query, answer feedback |
| **Public demo** | Optional guest mode: visitors try the demo dataset with no account, under hard usage caps |
| **Secure defaults** | argon2id, httpOnly cookies, CSRF protection, rate limits, encrypted credentials at rest |
| **Scales out** | Stateless API, Postgres metadata, Redis rate limits, Docker images, CI |

## Quick start

### Option A: Docker (recommended)

```bash
git clone https://github.com/UditKaushish/inquira.git && cd inquira
cp .env.example .env
echo "INQUIRA_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')" >> .env
docker compose up -d --build
```

Open **http://localhost:8080** and follow the onboarding wizard:

1. Create your admin account
2. Pick **Demo dataset** (or connect your own warehouse)
3. Paste an API key ([Gemini has a free tier](https://aistudio.google.com/apikey)), or point at a local Ollama
4. Ask your first question

### Option B: Deploy free on Vercel

1. Fork this repo and import it at [vercel.com/new](https://vercel.com/new). `vercel.json` already defines the
   build, routes, and security headers.
2. In the project, open **Storage → Marketplace** and add **Neon** (Postgres, free tier). It sets `DATABASE_URL`.
   Optionally add **Upstash Redis** for rate limits shared across instances (sets `REDIS_URL`/`KV_URL`).
3. Add an environment variable `INQUIRA_SECRET_KEY` (generate with
   `python3 -c 'import secrets; print(secrets.token_urlsafe(48))'`).
4. Deploy, open your `*.vercel.app` URL, and complete onboarding. Tables are created automatically.

### Option C: Local development

Requires Python 3.11+ (with [uv](https://docs.astral.sh/uv/)) and Node 20+.

```bash
# API → http://127.0.0.1:8000  (docs at /api/docs)
cd backend
uv venv && uv pip install -e ".[dev]"
.venv/bin/uvicorn inquira.main:app --reload

# Web → http://localhost:5173  (in a second terminal)
cd frontend
npm install && npm run dev
```

No database server needed: metadata lives in SQLite under `./var` and the demo warehouse is built into DuckDB
automatically.

## Connect your data

| Source | Install extra | Notes |
|---|---|---|
| Demo (Olist e-commerce) | – | 100k real anonymised orders, 6 tables, built locally in ~2s |
| DuckDB | – | Opened with `read_only=True`, external file access disabled |
| PostgreSQL / Supabase / Neon / Redshift | – (included) | `default_transaction_read_only=on`, statement timeout |
| MySQL / MariaDB / PlanetScale | `inquira[mysql]` | `START TRANSACTION READ ONLY`, `max_execution_time` |
| Snowflake | `inquira[snowflake]` | Statement timeout + query tag. Use a SELECT-only role |
| SQLite | – | Opened with `mode=ro` |

The Docker image includes all drivers. **Always connect with a read-only database user.** Inquira enforces
read-only access in three layers, and your database permissions should be the fourth.

## Models

| Provider | Default model | Notes |
|---|---|---|
| Google Gemini | `gemini-3.6-flash` | Fast, inexpensive, free tier. New accounts can't use Gemini 2.5 |
| Anthropic | `claude-sonnet-5-5` | Strong reasoning on complex schemas |
| OpenAI | `gpt-4.1-mini` | |
| OpenAI-compatible | `llama3.1:8b` | Ollama, vLLM, LM Studio, Groq, Together, OpenRouter… |

The model picker only lists models **your key can actually call**: each candidate gets a tiny test request, so
restricted, retired, or zero-quota models are hidden. Configure models in the UI, or via `INQUIRA_LLM_PROVIDER` / `INQUIRA_LLM_MODEL` / `INQUIRA_LLM_API_KEY` for GitOps.

## Guest demo mode

Off by default. Set `INQUIRA_GUEST_MODE=true` and visitors can try Inquira on the bundled demo dataset without
an account, which is handy for a public demo linked from a portfolio or landing page.

- The sign-in page gets a **Try the demo** button, and the link `https://<your-host>/demo` starts a guest
  session and opens the workspace directly, so another site can link straight in.
- It is only offered when setup is complete (an admin and a model exist) **and the active datasource is the
  bundled demo**. Point the workspace at any other datasource and guest access stops at once, including
  sessions that are already open. A guest can never query your own data.
- Every guest is a separate short-lived account. Guests can ask questions and read their own history, nothing
  else: settings, the datasource, the model and its key, knowledge, members and the audit log all answer `403`,
  enforced by the API.
- Guest questions appear in the audit log, marked **Guest**, for as long as the guest's data exists.
- A guest session ends after 24 hours and its conversations are deleted (when the next guest arrives, at startup,
  or on demand with `python -m inquira purge-guests`; no background worker is needed).

> **Guest questions spend your model budget.** Anyone who can reach the URL can ask. One question costs up to
> four model calls (the SQL, up to two repairs, the summary). The limits below cap the damage at 200 guest
> questions a day by default, but they are not a spend limit at your provider: set one there too, and prefer an
> inexpensive model while guest mode is on.

| Variable | Default | |
|---|---|---|
| `INQUIRA_GUEST_MODE` | `false` | Turn guest demo mode on |
| `INQUIRA_GUEST_QUESTION_LIMIT` | `10` | Questions per guest session |
| `INQUIRA_GUEST_DAILY_QUESTION_LIMIT` | `200` | Guest questions per day (UTC), all guests together. After that guests see "try again tomorrow" |
| `INQUIRA_GUEST_IP_DAILY_QUESTION_LIMIT` | `30` | Guest questions per day from one client address, however many sessions it starts |
| `INQUIRA_GUEST_SESSION_RATE_LIMIT` | `5/hour` | New guest sessions per client address |
| `INQUIRA_GUEST_DAILY_SESSION_LIMIT` | `1000` | New guest sessions per day, all visitors together |
| `INQUIRA_GUEST_SESSION_TTL_HOURS` | `24` | Lifetime of a guest session and its data |
| `INQUIRA_GUEST_MAX_RESULT_ROWS` | `100` | Row cap per guest query (members keep `INQUIRA_MAX_RESULT_ROWS`) |
| `INQUIRA_GUEST_MAX_RESULT_BYTES` | `100000` | Larger guest results are refused instead of being stored and summarised |

The per-session, per-address and per-day counts live in the database, so they hold across replicas and
serverless instances. `INQUIRA_GUEST_SESSION_RATE_LIMIT` uses the normal rate limiter, which is per process
unless `INQUIRA_REDIS_URL` is set. Limits per client address need the real address: that is automatic on Vercel
and in the Docker image; behind your own proxy set `INQUIRA_TRUST_PROXY_HEADERS=true`. IPv6 clients are counted by
their /64 network. The usual `/ask` rate limits apply to guests as well.

**On Vercel:** add `INQUIRA_GUEST_MODE=true` (and any limits you want to change) under *Settings → Environment
Variables*, then redeploy. The schema migration runs automatically when the new deployment starts, like every
Inquira migration. Link to `https://<your-app>.vercel.app/demo`. To switch it off, remove the variable and redeploy.

## How it works

```
question ─► schema (cached) ─► relevant tables + knowledge (BM25) ─► LLM writes SQL
                                                                         │
            answer + chart ◄─ LLM summarises ◄─ run (read-only) ◄─ AST guard
                                                     ▲                 │
                                                     └── self-repair ◄─┘ on error
```

Read the full design in **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**, and how this project was rebuilt from
an earlier prototype in **[docs/REVERSE_ENGINEERING.md](docs/REVERSE_ENGINEERING.md)**.

## Configuration

All settings are environment variables prefixed with `INQUIRA_`. See [`.env.example`](.env.example).
The important ones:

| Variable | Default | |
|---|---|---|
| `INQUIRA_SECRET_KEY` | auto in dev | **Required in production.** Signs sessions, encrypts stored credentials |
| `INQUIRA_PREVIOUS_SECRET_KEYS` | – | Old keys (comma-separated) still accepted while rotating; then run `python -m inquira rotate-secrets` |
| `INQUIRA_DATABASE_URL` | SQLite in `./var` | Use Postgres in production (`DATABASE_URL` is also accepted) |
| `INQUIRA_REDIS_URL` | – | Shared rate limits across replicas |
| `INQUIRA_MAX_RESULT_ROWS` | `500` | Row cap per query |
| `INQUIRA_QUERY_TIMEOUT_SECONDS` | `30` | Statement timeout |
| `INQUIRA_QUESTION_DEADLINE_SECONDS` | `90` | End-to-end budget per question (all AI calls + query) |
| `INQUIRA_TRUST_PROXY_HEADERS` | `false` | Honour `X-Real-IP`/`X-Forwarded-For`; enable only behind a proxy that overwrites them |
| `INQUIRA_GUEST_MODE` | `false` | Let visitors try the bundled demo without an account. See [Guest demo mode](#guest-demo-mode) |

## Project layout

```
backend/    FastAPI service: API, NL→SQL engine, warehouse adapters, tests
frontend/   React + TypeScript + Tailwind single-page app
data/       Bundled demo dataset as Parquet (Olist, CC BY-NC-SA 4.0)
api/        Vercel serverless entry point
docs/       Architecture, data model, API contract, reverse-engineering report
```

## Contributing

Contributions are very welcome, from new warehouse adapters and model providers to UI polish, docs, and
translations. Start with [CONTRIBUTING.md](CONTRIBUTING.md). Good first issues: a BigQuery adapter, a
ClickHouse adapter, an evaluation harness for SQL accuracy.

## Security

Please report vulnerabilities privately. See [SECURITY.md](SECURITY.md).

## License

[Apache License 2.0](LICENSE). The bundled demo data is the
[Olist Brazilian E-Commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce),
licensed CC BY-NC-SA 4.0 by Olist.
