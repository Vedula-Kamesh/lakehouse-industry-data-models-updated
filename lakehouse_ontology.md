# Lakehouse Industry Data Models — Project Ontology

> Concise map for agents and contributors. Prefer this over re-scanning the tree.
> Canonical repo: [databricks-industry-solutions/lakehouse-industry-data-models](https://github.com/databricks-industry-solutions/lakehouse-industry-data-models)

## What this is

**Vibe Data Modeling** — a Databricks-native system that turns a plain-English business description into a governed Silver-layer data model (schemas, FKs, metric views, tags, RDFS ontology, DBML) and deploys it to Unity Catalog. The **agent is the product**; `data-models/` is a demonstration gallery (~40+ industries × ECM/MVM).

| Priority | Component | Role |
|---:|---|---|
| 1 | `model-agent/` | LLM ensemble agent: vibe → validated, versioned `model.json` + UC deploy |
| 2 | `model-app/` | Databricks App (React + FastAPI) control plane for the full modeling lifecycle |
| 3 | `model-genie-skills/` | Genie Code skills: form a generated model onto **real** data (assess→build→validate→document) |
| 4a | `model-viewer/` | Interactive ER graph viewer (Databricks App / GitHub Pages) |
| 4b | `model-installer/` | Notebook to install any `model.json` into UC (+ optional sample data) |
| 5 | `data-models/` | Published industry models (agent output), not the product |

## Tech stack

| Layer | Stack |
|---|---|
| Platform | Databricks (Serverless), Unity Catalog, Databricks Apps, Databricks Asset Bundles |
| Agent | Python notebook (`dbx_vibe_modelling_agent.ipynb`), multi-model LLM ensemble, PySpark/Delta-compatible; **Serverless-only** (no cache/persist/SparkContext) |
| Model App | Python 3.11+, FastAPI, SQLModel/Postgres (Lakebase), React 19, TypeScript, TanStack Router/Query, Vite, Tailwind, Bun + apx |
| Viewer | Node/Express static app + `docs/index.html` (GitHub Pages) |
| Installer | Databricks notebook + Python sample engine (`faker`, referential integrity) |
| Genie skills | Markdown `SKILL.md` packs + `conventions.yml`; MERGE notebooks or Lakeflow Declarative Pipelines |
| Tooling | Databricks CLI, `uv`, Bun, pytest, vitest, GitHub Actions (Pages) |

## Folder structure

```
├── model-agent/                 # Core agent
│   ├── agent/dbx_vibe_modelling_agent.ipynb   # MAIN ENTRY
│   ├── runner/vibe_runner.ipynb
│   ├── tests/{unit-tests,vibe_tester.ipynb,smoke}/
│   ├── rules/                   # Enforceable modeling rules (CSV)
│   ├── scripts/                 # Notebook layout helpers
│   └── CLAUDE.md                # Agent guardrails (read when editing agent)
├── model-app/                   # Model Foundry Databricks App
│   ├── src/app/                 # apx project (backend + ui + vendored agent/assessment)
│   ├── install/install.sh       # Workspace installer
│   ├── tests/test_app/          # Backend tests (no Spark required)
│   ├── docs/conventions.md      # App coding conventions
│   └── databricks.yml
├── model-genie-skills/
│   ├── skills/{domain-model-assessment,etl-development-framework,
│   │            domain-model-validation,domain-documentation,
│   │            autonomous-validation,domain-sync}/
│   ├── templates/conventions.yml (+ conventions-variants/)
│   ├── examples/{field_service,sales_order_mvm,setup}/
│   └── CLAUDE.md
├── model-viewer/
│   ├── model_viewer_app_installer.ipynb
│   └── model-viewer-app/{server.js,public/}
├── model-installer/
│   ├── data-model-installer.ipynb
│   └── tools/{sample_engine.py,tests/,…}
├── data-models/<industry>/vN/{ecm|mvm}/
│   ├── model.json               # Single source of truth
│   ├── schemas/ metrics/ ontology/ docs/ diagram/ vibes/
│   └── readme.md
├── docs/                        # GitHub Pages gallery (index.html, manifest.json)
├── tools/                       # build_manifest.py, sync_viewer.py
├── databricks.yml               # Bundle stub (solution-accelerator template)
├── requirements.txt             # Points at Databricks CLI
└── README.md
```

**Model flavours:** `ecm/` = Expanded Coverage Model (full); `mvm/` = Minimum Viable Model (~40% subset, preferred starting point).

## Key entry points

| Goal | Start here |
|---|---|
| Generate / vibe a model (notebook) | `model-agent/agent/dbx_vibe_modelling_agent.ipynb` |
| Both ECM+MVM in one job | `model-agent/runner/vibe_runner.ipynb` |
| UI lifecycle (describe→vibe→deploy) | `model-app/` → `bash install/install.sh …` (see `INSTALL.md`) |
| Install one `model.json` to UC | `model-installer/data-model-installer.ipynb` |
| Visualize a model | `model-viewer/model_viewer_app_installer.ipynb` or [gallery](https://databricks-industry-solutions.github.io/lakehouse-industry-data-models/) |
| Form model onto real data | `model-genie-skills/` → copy skills to `.assistant/skills/`; config = `templates/conventions.yml` |
| Machine index of gallery models | `data-models/models-info.csv` |
| Agent rules / quality gates | `model-agent/rules/`, `model-agent/CLAUDE.md` |

**Logical model shape (nested):** `model.json` → `model.domains[]` → `products[]` → `attributes[]` (`foreign_key_to`, tags, types). Top-level includes `agent_version`, `model_requirements`, `metric_views`.

**Agent volume layout:** `/Volumes/{catalog}/_metamodel/vol_root/business/{biz}/v{N}/{scope}/` + `_metamodel` schema tables (`business`, `domain`, `product`, `attribute`).

## Build / test / ops commands

### model-app (PR bar — no workspace required)

```bash
# From model-app/
uv sync --project src/app
cd src/app && bun install

# Backend
uv run --project src/app --with pytest --with pytest-asyncio --with httpx --with pyyaml pytest tests/test_app

# Frontend (from src/app)
npx tsc --noEmit
npx vitest run
# or: apx dev check
```

Install to workspace: `bash install/install.sh --profile <p> --app-name vibe-modeling --project vibe-modeling --catalog vibe_modeling --warehouse-id <id>`.

### model-agent

```bash
# From model-agent/
python3 -m pytest tests/unit-tests/ -v
# Live E2E: import tests/vibe_tester.ipynb + runner on Serverless; see tests/readme.md
```

Versioning: single-digit semver segments only (`0.7.9` → `0.8.0`, never `0.7.10`). Deploy as versioned notebook `dbx_vibe_modelling_agent_v<NN>`.

### model-installer

```bash
# From model-installer/ (local, FakeSpark harness — no cluster)
python -m pytest tools/tests/ -v
```

### model-viewer / gallery CI

```bash
python3 tools/sync_viewer.py --check          # docs/index.html ↔ App public copy
python3 tools/build_manifest.py --check docs/manifest.json
# In model-viewer/model-viewer-app: npm start
```

GitHub Actions: `.github/workflows/pages.yml` (drift-guard + Pages deploy).

### model-genie-skills

No unit-test suite in-repo; release via `scripts/release.sh` (Conventional Commits → SemVer). Demo loop: `examples/field_service/` + `docs/developer/tutorial.md`.

## Core coding conventions

### Cross-cutting

1. **User vibes are supreme** — explicit widget / `model_vibes` / business description outranks heuristics, scores, and LLM opinions.
2. **Industry-agnostic** — never hardcode industry/customer/catalog names; read from vibe, widgets, or metastore.
3. **Search-first / DRY** — extend existing helpers; parallel parsers/validators/sample engines are bugs.
4. **Root-cause fixes** — no symptom patches; every agent fix needs a behavioral test + `[alias FIRED]` log sentinel.
5. **Databricks Serverless** — no RDD cache/persist/SparkContext; avoid `/tmp` PermissionError patterns.
6. **`model.json` is SSOT** for a published model; DDL/metrics/ontology/docs are derived artifacts.
7. **Deploy overwrites** physical objects for a business’s schemas; migration DDL is out of band.
8. **Handoff via documents** (genie skills): assess → `etl_detailed_spec.md` → build → `validation_summary.md` — not chat history.

### model-agent specifics

- Guardrails: `model-agent/CLAUDE.md` (mandatory when editing the agent).
- Scratch branches: commit freely; **`main` is success-gated** by live run + vibe adherence (≥90%).
- Structural invariants: 0 FK cycles, 0 bidirectional FKs, 0 dangling FKs; divisions ∈ `{operations, business, corporate}`.
- Soft-accept (`Max retries exhausted, proceeding`) ≠ applied.

### model-app specifics

- Conventions: `model-app/docs/conventions.md` + `CONTRIBUTING.md`.
- Reuse `backend/core/` helpers (identity, catalogs, time, errors, features).
- Optional features: install flag + `AppConfig.*_enabled=False` + gated routes (404 when off).
- Vendored notebooks under `src/app/vendored/`; never `/Workspace/Shared`.
- Regenerate `ui/lib/api.ts` and `ui/types/routeTree.gen.ts` via apx — never hand-edit.
- Model services only via UC AI Gateway (not legacy serving-endpoints).

### model-genie-skills specifics

- Config knobs in `conventions.yml`: `output_model` ∈ `{normalized, dimensional, hybrid}` × `etl_type` ∈ `{merge_notebook, sdp_pipeline}`.
- Vibe model catalog is **read-only**; builds land in separate silver/gold catalogs.
- Inter-skill paths are **sibling-relative** (no `skills/` prefix) so flat `.assistant/skills/` installs work.
- Conventional Commits (`feat:`, `fix:`, `docs:`, `feat!:`).

### data-models / tools

- Do not hand-edit generated gallery artifacts unless regenerating from the agent.
- Keep `docs/index.html` and `model-viewer/.../public/` in sync (`tools/sync_viewer.py`).

## Glossary (quick)

| Term | Meaning |
|---|---|
| Vibe | Natural-language instruction that produces a new model version |
| VOV | Vibe modeling of version (iterate on existing version → N+1) |
| ECM / MVM | Expanded vs minimum model scope |
| Dry Run | Build artifacts without UC deploy |
| Domain / Product / Attribute | Schema / table / column in the logical model |
| Metamodel | `_metamodel` registry of what the agent produced |
| Genie skills | Phase-gated assess→build→validate→document toolchain |

## Deeper docs (when needed)

- Root overview: `README.md`
- Agent: `model-agent/readme.md`, `model-agent/CLAUDE.md`, `model-agent/tests/readme.md`
- App: `model-app/README.md`, `model-app/INSTALL.md`, `model-app/docs/conventions.md`
- Skills: `model-genie-skills/README.md`, `model-genie-skills/docs/developer/index.md`
