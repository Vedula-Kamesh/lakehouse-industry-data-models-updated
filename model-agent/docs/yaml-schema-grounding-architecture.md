# YAML Schema Grounding & 3NF Improvements — Architecture & Changes

This document summarizes the changes made to `model-agent/agent/dbx_vibe_modelling_agent.ipynb` to ground seed data model generation in a client's **YAML schema** (Swagger 2.0 / OpenAPI 3.x / custom YAML) using a **local Python parser**, without exposing raw YAML examples, internal URLs, or live Bronze data to external LLM APIs.

---

## 1. Previous Architecture vs. Current Architecture

### Previous Architecture (Before)
```text
[Databricks Notebook Widgets]
  business_name + business_description + business_domains + model_vibes
        │
        ▼
[Vibe Distributor (LLM)] ──► summarizes/distributes vibes to workers
        │
        ▼
[Step 1–4 Generators (LLM)] ──► invents generic industry domains, tables, and attributes
        │
        ▼
[Step 4.6 Normalization Check] ──► links orphaned *_id FKs + cross-table ownership
        │
        ▼
[Static Analysis & VOV 3NF]
  - Only flagged denormalized natural keys when an FK already existed
  - VOV normalize_to_3nf hardcoded FK attr_type='STRING' (mismatching BIGINT PKs)
```

**Limitations of the previous flow:**
- `new base model` had no way to ingest a client's existing Swagger/OpenAPI or seed YAML specification, so it free-invented generic industry tables.
- Raw YAML files (often 1,300–4,000+ lines) contain internal hosts, sample URLs, and `example:` payloads that should not be sent directly to external LLM APIs.
- Wide denormalized tables with repeating groups (`phone_1`, `phone_2`) or embedded foreign-entity clusters (`customer_name`, `customer_email`) without an existing FK were not caught deterministically.

---

### Current Architecture (After)
```text
[Databricks Notebook Widgets]
  #1 Priority: business_domains + model_vibes + convention widgets
  #2 Priority: 11a. yaml_path (Swagger 2.0 / OpenAPI 3.x / custom .yml/.yaml)
        │
        ▼
[Local Python YAML Parser — Zero LLM Calls]  (Cell 86: _load_yaml_source_of_truth)
  1. Parses Swagger 2.0 'definitions', OpenAPI 3.x 'components.schemas', or custom YAML
  2. Strips API boilerplate: paths, security, host, examples/URLs, error & push envelopes
  3. Deterministically pre-tags 3NF hints:
     - [SHARED_3NF]       definitions referenced >=2x
     - [1:N_CHILD]        array of $ref or inline struct
     - [FK_REF / M:N_FK]  reference-shaped objects ({type, id, ref/href, version})
     - [EMBEDDED_STRUCT]  inline nested objects
  4. Applies YAML conventions only where widgets are blank or at default values
  5. Fails fast if yaml_path yields 0 entities/domains
        │
        ▼
[Sanitized Structural Blueprint]  (_build_yaml_grounding_prompt)
  - 100% of parsed domain entities (no truncation, 0 raw examples/URLs)
  - Injected verbatim via get_distributed_vibes_for_prompt AFTER #1 widget vibes
    (so LLM vibe summarization can never drop schema references)
        │
        ▼
[Step 1–4 Generators + Step 4.6 Normalization]
  - Generates domains, tables, attributes, and FKs grounded in the YAML blueprint
  - Explicitly references source YAML entities
        │
        ▼
[Enhanced Deterministic 3NF Static Analysis + SelfFixer + VOV]
  - sa-3nf-deterministic-gate: detects 1NF repeating groups & 3NF transitive clusters
    and requeues both into the SelfFixer _fixable closed loop
  - n3-fk-type-match: VOV normalize_to_3nf creates matching PK/FK types (table_id_type)
```

---

## 2. Priority Order (Conflict Resolution)

| Priority | Source | Rule |
|---|---|---|
| **#1 (Highest)** | Explicit Widgets (`06. Business Domains`, `08. Model Vibes`, `12–23. Conventions`) | Always wins on any conflict. |
| **#2** | `11a. yaml_path` (Parsed YAML Blueprint) | Authoritative source of truth for entities, relationships, 3NF hints, and default conventions. |
| **#3** | LLM Domain Knowledge | Used only to normalize, name, and complete attributes/FKs within the user + YAML scope. |

---

## 3. All Tools, Components & Code Changes

### Modified & Added Files
- `model-agent/agent/dbx_vibe_modelling_agent.ipynb` — core Databricks notebook agent.
- `model-agent/tests/unit-tests/test_v537_yaml_bronze_grounding.py` — behavioral unit test suite (5 tests).
- `model-agent/docs/yaml-schema-grounding-architecture.md` — this architecture document.

### Tools & Functions Added / Updated

| Component / Tool | Location | Purpose |
|---|---|---|
| `yaml_path` widget (`11a`) | Cell 86 & Cell 210 | Optional notebook widget accepting `/Volumes/...`, `/Workspace/...`, `dbfs:/...`, or local `.yml`/`.yaml` paths (supports `${business}` substitution). |
| `_parse_openapi_definitions` | Cell 86 | Local Python parser for Swagger 2.0 (`definitions`) and OpenAPI 3.x (`components.schemas`). Strips `paths`, `host`, `securityDefinitions`, `example:` payloads, and transport envelopes (`Errors`, `PatchOperation`, `Meta`, `Events`, `Dictionaries`, `*Push`, `*ApiResponse`). |
| `_load_yaml_source_of_truth` | Cell 86 | Unified entry point using `PyYAML` (`yaml.safe_load`) for OpenAPI/Swagger and custom `entities`/`tables` YAML. |
| `_build_yaml_grounding_prompt` | Cell 86 | Builds the compact, sanitized, 3NF-pre-tagged blueprint with 100% entity coverage. |
| `_apply_yaml_convention_overrides` | Cell 86 | Applies YAML conventions only when a convention widget is blank or still at its default value. |
| `get_distributed_vibes_for_prompt` | Line ~74047 | Preserves #1 widget vibes first and appends `yaml_grounding` verbatim underneath so every worker (`DOMAINS_WORKER`, `PRODUCTS_WORKER`, `ATTRIBUTES_WORKER`, `NORMALIZATION_CHECK`, `FK_RESOLUTION`, `ARCHITECT_REVIEW`) receives it. |
| `sa-3nf-deterministic-gate` | `run_metamodel_static_analysis` + `_fixable` whitelist | Deterministic 1NF (`repeating_group_1nf`) and 3NF (`transitive_3nf_violation`) static analysis gates wired into SelfFixer. |
| `n3-fk-type-match` | VOV `normalize_to_3nf` | Fixes hardcoded `attr_type='STRING'` bug so extracted PK and FK columns both use `table_id_type` (e.g., `BIGINT`). |

---

## 4. Verification Results

- **Unit & Behavioral Tests (`test_v537_yaml_bronze_grounding.py`):** 5/5 passed (widget registration, Swagger 2.0 parsing & sanitization, custom YAML & convention precedence, live execution of `sa-3nf-deterministic-gate` on denormalized + clean fixtures, and live execution of `normalize_to_3nf` with mocked `AIAgent`).
- **Real Swagger 2.0 Benchmarks (local parser):**
  - `RA V1.1.0.yaml`: `1,315` raw lines → `43/43` entities (`7,814` chars, 100% coverage, `0` URLs/examples leaked).
  - `DCSPassengerUnifiedOutputV2.yaml`: `4,043` raw lines → `77/77` entities (`15,466` chars, 100% coverage, `0` URLs/examples leaked).
