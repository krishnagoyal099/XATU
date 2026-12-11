# XATU

**Evidence-backed organizational knowledge risk intelligence built on a persistent Relate property graph.**

XATU connects people, projects, clients, systems, operational processes, architectural decisions, and source documents inside a real embedded [Relate](https://github.com/topics/relate) graph database—surfacing single-point-of-failure knowledge risks, undocumented critical processes, and dependency blast radiuses before someone leaves.

> **Judges:** the repo ships with a pre-seeded Relate store at `data/relate_store/` —
> start the backend and the demo workspace is already populated. If the store fails
> to open on your platform, rebuild it in ~10 seconds:
> `python scripts/reset_demo.py --yes && python scripts/seed_demo.py`

---

## Use case

Growing engineering and operations teams accumulate critical knowledge in people's heads, scattered runbooks, and Slack/meeting notes. When a key engineer is unavailable or leaves, teams discover too late that:

- Only **one person** knows how a `CRITICAL` production system or process works, with no verified backup.
- A **critical operational process** (`Production Deployment`, `Database Backup`) has **zero linked source documentation**.
- A **project** has only one owner or relies on an **unsupported decision** lacking document evidence.

### What connects to what

XATU models an organization as an evidence-backed property graph so every risk finding, dependency answer, and visual neighborhood traces back to real source documents:

```text
PERSON ──[:OWNS]──────────▶ PROJECT ──[:SERVES]────▶ CLIENT
  │                           │   └─[:USES]────────▶ PROCESS ──[:DOCUMENTED_IN]──▶ DOCUMENT
  ├──[:KNOWS]───▶ SYSTEM ◀────┴──[:DEPENDS_ON]          ▲                                │
  ├──[:KNOWS]───────────────────────────────────────────┘                                │
  ├──[:BACKED_UP_BY]──▶ PERSON                                                           ▼
  └──[:DECIDED]──▶ DECISION ──[:AFFECTS]──▶ PROJECT                                    CHUNK
                                                                                         │
KNOWLEDGE_RISK ──[:AFFECTS]──▶ (PERSON | PROJECT | SYSTEM | PROCESS | DECISION)          │
                                                                                         ▼
                                            (PERSON | PROJECT | SYSTEM | PROCESS | DECISION)
                                                     ▲──[:SUPPORTS]──────────────────────┘
```

Every `OWNS`, `KNOWS`, `DEPENDS_ON`, `USES`, `SERVES`, `DECIDED`, `AFFECTS`, `DOCUMENTED_IN`, and `BACKED_UP_BY` edge stores source evidence metadata (`document_id`, `document_name`, `chunk_id`, `text`, `confidence`), alongside `DOCUMENT -[:CONTAINS]-> CHUNK -[:SUPPORTS]-> Entity` traceability.

---

## How it uses Relate

- **Mode:** `directory` (`relate.connect("data/relate_store")`)
- **Why this mode:**
  - **True persistence across restarts:** Relate's directory store persists nodes, relationships, Parquet partitions, schema metadata, and WAL logs directly to disk (`data/relate_store/`). Closing and reopening the app—or inspecting the store from another process—preserves the entire graph.
  - **Inspectable in the repository:** Unlike `:memory:` (which vanishes on exit), a directory store lets judges clone the repo, inspect the persistent graph files directly, query it read-only via CLI, and launch the UI on pre-populated data immediately.
  - **Real embedded graph engine, zero substitutes:** XATU uses `relate-db==1.6.0` as its primary and only database—no SQLite, no NetworkX, no remote Neo4j server, and no in-memory dictionary fallback. All Cypher reads and multi-statement writes execute through a dedicated connection-owning worker thread (`backend/app/database/relate_adapter.py`) with `autocommit = False`, explicit `commit()`, and automatic `rollback()` on statement failure.
- **What the graph models:**
  - **10 Node Labels:** `PERSON`, `PROJECT`, `CLIENT`, `SYSTEM`, `PROCESS`, `DECISION`, `VENDOR`, `DOCUMENT`, `CHUNK`, `KNOWLEDGE_RISK`
  - **11 Strictly Enforced Relationship Types:** `OWNS`, `KNOWS`, `DEPENDS_ON`, `USES`, `SERVES`, `DECIDED`, `AFFECTS`, `DOCUMENTED_IN`, `CONTAINS`, `SUPPORTS`, `BACKED_UP_BY` (enforced by `backend/app/database/schema.py`)
  - **5 Deterministic Risk Detectors (Cypher over Relate, no LLM required):**
    1. `SINGLE_PERSON_KNOWLEDGE` — Critical/high systems or processes known by only 1 person with no `BACKED_UP_BY` link
    2. `SINGLE_OWNER_PROJECT` — Active projects owned by a single person
    3. `UNDOCUMENTED_PROCESS` — Processes with zero `DOCUMENTED_IN` relationships
    4. `CRITICAL_SYSTEM_NO_BACKUP` — `CRITICAL` systems with only 1 knowledge holder and no backup
    5. `UNSUPPORTED_DECISION` — Decisions with no `SUPPORTS` chunk evidence

---

## Setup and run

### Prerequisites

- **Python 3.11+** (verified on Python 3.13.1 with `relate-db==1.6.0`)
- **Node.js 18+** and **npm** (for the React + Vite frontend)

### 1. Clone and install backend

```bash
git clone https://github.com/krishnagoyal099/XATU.git
cd XATU
python -m venv .venv
```

Activate the virtual environment:

- **Windows PowerShell:** `.venv\Scripts\Activate.ps1`
- **macOS / Linux:** `source .venv/bin/activate`

Install Python dependencies and create `backend/.env`:

```bash
python -m pip install -r backend/requirements.txt
```

- **Windows PowerShell:** `if (-not (Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }`
- **macOS / Linux:** `test -f backend/.env || cp backend/.env.example backend/.env`

> No LLM API key is required. XATU runs deterministic Cypher risk detection, entity resolution, and template Q&A out of the box. Optionally set `LLM_API_KEY` / `LLM_MODEL` / `LLM_BASE_URL` in `backend/.env` to enable OpenAI-compatible answer synthesis and extraction.

### 2. Install frontend

```bash
cd frontend
npm install
cd ..
```

### 3. Inspect the persistent Relate store (optional, no server required)

Before even starting the web app, inspect the persisted graph directly from disk using read-only Relate access:

```bash
python scripts/inspect_store.py
```

If you want to reset and re-seed the fictional **Northstar Software Solutions** demo dataset (42 nodes, 52 relationships, 5 Markdown documents, 12 detected risks) at any time:

```bash
python scripts/seed_demo.py --force
```

### 4. Run the application

Open two terminals from the repository root:

**Terminal 1 — FastAPI backend (port `8000`):**

```bash
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

> Run a single backend worker against `data/relate_store/` (Relate directory stores hold a single writer lock).

**Terminal 2 — React + Vite frontend (port `5173`):**

```bash
cd frontend
npm run dev
```

### 5. Reach the first result

1. Open **http://localhost:5173** in your browser.
2. On **Overview**, view live node/relationship totals, risk severity breakdown, and top knowledge concentration holders (e.g., Rahul Sharma, Arjun Verma). (If the store is empty, click **Seed demo data** on Overview or Settings.)
3. Open **Graph** to explore the interactive React Flow graph, filter by node label (`PERSON`, `SYSTEM`, `PROCESS`, `KNOWLEDGE_RISK`, etc.), and click any node to inspect its 1-hop neighborhood and evidence.
4. Open **Risks** to inspect the 12 deterministic knowledge risks (including `CRITICAL` single-person knowledge on *Payment Reconciliation* and *Deployment Pipeline*, and undocumented *Production Deployment*).
5. Open **Ask XATU** and ask:
   - `"What knowledge would we lose if Rahul left?"`
   - `"Which critical processes are undocumented?"`
   - `"Which systems have only one knowledge holder?"`
   - `"Show me all connections for Payment Migration"`
6. Open **Documents** to inspect the 5 ingested Markdown source files or upload new `.md`, `.txt`, `.pdf`, `.docx`, `.csv`, or `.json` files.
7. **Live remediation check (optional):** Call `POST http://127.0.0.1:8000/api/demo/add-backup-evidence` (or via Swagger UI at **http://localhost:8000/docs**) to ingest `payment_reconciliation_backup.md`, link `Karan Patel` as a verified backup for `Rahul Sharma`, and watch the *Payment Reconciliation* `CRITICAL` risk resolve automatically in Relate.

---

## Where the data lives

| Path | Purpose |
|---|---|
| [`data/relate_store/`](data/relate_store/) | **Persistent Relate directory store** (`manifest.json`, `nodes/*.parquet`, `relationships/*.parquet`, `wal/`, `.relate/schema/`). |
| [`data/sample_documents/`](data/sample_documents/) | Canonical Markdown source documents for the Northstar Software Solutions demo workspace. |
| [`data/uploads/`](data/uploads/) | Stored document files linked to `DOCUMENT` nodes in Relate. |

Inspect the store from Python without starting the API server:

```bash
python scripts/inspect_store.py
```

Or directly with `relate`:

```python
import relate

conn = relate.connect("data/relate_store", read_only=True)
print(conn.execute("MATCH (n) RETURN labels(n) AS label, count(n) AS count").fetchall())
print(conn.execute("MATCH ()-[r]->() RETURN type(r) AS rel, count(r) AS count").fetchall())
conn.close()
```

---

## Architecture

```text
React + Vite Frontend (http://localhost:5173)
        │  REST (/api/*)
        ▼
FastAPI Backend (http://localhost:8000)
  ├── /api/health      Real Relate Cypher node-count check
  ├── /api/dashboard   Summary counts, risk severity buckets, concentration ranking
  ├── /api/graph       Node/edge projection, search, 1-hop neighborhood
  ├── /api/risks       Deterministic Cypher risk detection + status lifecycle
  ├── /api/ask         Entity resolution -> intent classification -> Cypher plan + evidence
  ├── /api/documents   Multi-format upload, chunking, mention linking, evidence storage
  └── /api/demo        Seed, reset, and live backup-evidence demo step
        │
        ▼
RelateAdapter (backend/app/database/relate_adapter.py)
  └── Single dedicated worker thread, parameterized Cypher, explicit commit/rollback
        │
        ▼
Persistent Relate Directory Store (data/relate_store/)
```

---

## Tests & verification

Run the Relate transaction and cross-process persistence smoke check:

```bash
python scripts/verify_relate.py
```

Run the full backend integration and unit test suite:

```bash
python -m pytest backend/tests -v
```

Verify the frontend TypeScript check and production build:

```bash
cd frontend
npm run build
```
