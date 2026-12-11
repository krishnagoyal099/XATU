# KnowBefore

Organizational knowledge risk intelligence.

KnowBefore is being built to connect organizational knowledge, reveal hidden
dependencies, and identify evidence-backed knowledge concentration risks.

## Current implementation status

This repository currently implements Phase 2: the backend foundation.

Implemented:

- FastAPI application with OpenAPI documentation.
- Pydantic environment configuration.
- Explicit relate-db 1.6.0 integration.
- Persistent directory-based graph storage.
- Parameterized Cypher execution.
- Explicit write transactions and rollback on statement failure.
- Clean startup and shutdown.
- Database-backed health reporting.
- Restricted local CORS.
- Real integration tests, including cross-process persistence.

Not implemented yet:

- Organizational graph schema and normalization.
- Document ingestion and evidence management.
- LLM extraction and question answering.
- Knowledge risk detection.
- Demo seeding.
- React frontend.

The workspace is therefore empty in this phase. No demo data is seeded.

## Current architecture

```text
HTTP client
    |
    v
FastAPI
    |
    v
Relate adapter
    |
    v
Dedicated connection-owning worker thread
    |
    v
Persistent Relate directory
```

Relate is the database, not a cache or optional fallback.
There is no SQLite, NetworkX, remote Neo4j server, or dictionary substitute.

## Requirements

- Python 3.11 or newer.
- A platform-compatible installation of relate-db 1.6.0.

The Phase 1 environment reported by the developer used Windows and
Python 3.13.1.

## Relate integration

Distribution: `relate-db==1.6.0`

Import: `relate`

Initialization: `relate.connect(database_path)`

Query API: `connection.execute(cypher, parameters)`

Results: DB-API cursor, consumed using `fetchall()`.

Transactions:

- `connection.autocommit = False`
- `connection.commit()`
- `connection.rollback()`

Shutdown: `connection.close()`

### Storage mode

The observed Relate storage mode is directory-based.

Default store location:

```text
data/relate_store/
```

The location is configurable through `RELATE_STORE_PATH`.

The implementation does not infer storage format from a filename extension.
It does not delete or recreate an existing store during startup.

All connection operations run on a single dedicated worker thread.
Run one backend process per workspace store.

The Phase 1 report demonstrated close/reopen persistence.
The automated Phase 2 tests additionally verify rollback and persistence
across independent Python processes.

### Graph model

No application graph schema is installed in Phase 2.

Integration tests create isolated PERSON and SYSTEM nodes connected by a
KNOWS relationship. These are test fixtures, not workspace demo data.

## Installation

From the project root:

```bash
python -m venv .venv
```

Activate on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Activate on macOS/Linux:

```bash
source .venv/bin/activate
```

Install:

```bash
python -m pip install -r backend/requirements.txt
```

Copy `backend/.env.example` to `backend/.env`.
Do not overwrite an existing configuration unintentionally.

Windows PowerShell:

```powershell
if (-not (Test-Path backend/.env)) {
    Copy-Item backend/.env.example backend/.env
}
```

macOS/Linux:

```bash
test -f backend/.env || cp backend/.env.example backend/.env
```

## Environment configuration

| Variable | Default | Purpose |
|---|---|---|
| RELATE_STORE_PATH | data/relate_store | Persistent graph directory |
| UPLOAD_DIR | data/uploads | Reserved original-document storage |
| WORKSPACE_NAME | KnowBefore Workspace | Workspace configuration |
| LOG_LEVEL | INFO | Backend logging level |
| CORS_ORIGINS | ["http://localhost:5173"] | Explicit local frontend origins |

Relative storage paths resolve against the repository root, regardless of
the current working directory.

No API key or other required secret is needed in this phase.

## Run

```bash
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

API documentation:

http://localhost:8000/docs

Health:

http://localhost:8000/api/health

Do not run multiple Uvicorn workers against the same store.

## Implemented API

### GET /api/health

Executes a real Cypher node-count query through the Relate adapter.

Healthy response, HTTP 200:

```json
{
  "status": "ok",
  "database": "connected",
  "version": "0.2.0"
}
```

Failed runtime connectivity check, HTTP 503:

```json
{
  "status": "error",
  "database": "unavailable",
  "version": "0.2.0"
}
```

If the database cannot initialize, application startup fails with an
actionable backend error. No substitute database is started.

## Tests

From the project root:

```bash
python -m pytest backend/tests -v
```

Real integration tests only:

```bash
python -m pytest backend/tests -m integration -v
```

Relate transaction/persistence smoke verification:

```bash
python scripts/verify_relate.py
```

Tests use isolated temporary stores, not the configured workspace.

The simulated missing-package test is marked `unit`; it is not evidence of
database integration.

## Security and operational notes

- The development server binds to 127.0.0.1.
- CORS allows only explicitly configured local origins.
- CORS is not authentication; this is an authentication-free local MVP.
- There is no public endpoint for arbitrary Cypher.
- Parameter values are passed separately from backend-owned query text.
- Runtime files, graph stores, and environment secrets are git-ignored.
- Commit failures are errors, never successful persistence reports.
- The database directory must not be nested inside the uploads directory,
  or vice versa.

## Known limitations

- One backend process and one serialized database worker per workspace.
- No graph-value JSON serialization yet; current queries project scalars.
- No document API, frontend, risk engine, LLM integration, or demo seed yet.
- Tests verify orderly shutdown/restart, not power-loss durability.
- An in-flight native operation cannot currently be forcibly cancelled.
- Relate is pinned; remaining dependency ranges should be locked after
  verification in the target development environment.