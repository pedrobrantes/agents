---
name: dbt
description: General dbt-core analytics engineering workflow aligned with dbt-labs/dbt-agent-skills for layered SQL modeling, testing, incremental builds, and local dbt-postgres, dbt-bigquery, or dbt-duckdb execution.
---

# dbt (Data Build Tool) Analytics Engineering

Structured workflow for `dbt-core` projects aligned with `dbt-labs/dbt-agent-skills` practices: modular DAG modeling, automated data and unit tests, clean warehouse separation, and reproducible CLI runs.

> **BigQuery Specialization Note:** When optimizing BigQuery-specific SQL, partitioning/clustering, or `dbt-bigquery` project settings, also load the bundled `dbt-bigquery` plugin skill.

## Layered Modeling Architecture

```mermaid
flowchart LR
    SRC["sources (raw warehouse / Parquet)"] --> STG["staging (stg_* views: rename, cast, light clean)"]
    STG --> INT["intermediate (int_* ephemeral/tables: joins, business keys)"]
    INT --> MARTS["marts (fct_*, dim_*: consumer-ready tables + contracts)"]
```

- **Staging (`stg_<source>__<entity>`):** 1:1 with source tables via `{{ source(...) }}`; perform type casting, column renaming, and timestamp normalization only—no joins or aggregations.
- **Intermediate (`int_*`):** Reusable domain logic and joins via `{{ ref(...) }}`, kept private from BI consumers.
- **Marts (`fct_*`, `dim_*`):** Clean grain, documented YAML schemas, `contract: { enforced: true }` on critical outputs, and primary-key tests (`not_null`, `unique`).

## Local Runtimes & Verification

- **Declarative Nix CLI (`dbt-postgres`, `dbt-bigquery`):** `dbt` is installed via Home Manager (`dbt --version`).
- **Local DuckDB Adapter (`dbt-duck`):** Alias for `uvx --with dbt-duckdb dbt` when iterating locally against Parquet/DuckDB without cloud warehouse spend.
- **Always validate DAG and SQL before claiming completion:**
  1. `dbt parse` or `dbt compile` to catch Jinja/ref/YAML errors cheaply.
  2. `dbt build --select +<model>` (prefer `--empty` during structural checks when supported).
  3. Add **unit tests** (v1.8+) for non-trivial SQL expressions and **data tests** for schema invariants.

## Incremental & Safety Rules

- Every incremental model MUST wrap lookback/watermark predicates inside `{% if is_incremental() %}` with deterministic `unique_key` handling.
- Never hardcode raw database/schema names in SQL; always use `{{ source(...) }}` and `{{ ref(...) }}`.
- Keep warehouse credentials in `profiles.yml` using `env_var(...)`, never committed to git.

## Live Documentation Protocol

1. Query `context7` MCP (`dbt-core`) and check `https://docs.getdbt.com/` or `dbt-labs/dbt-agent-skills` on GitHub for current YAML specs (`unit_tests`, `data_tests`, `semantic_models`).
2. Run `dbt --version` and `dbt <subcommand> --help` to match flags to the installed core and adapter versions.
