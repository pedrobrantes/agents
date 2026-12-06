---
name: duckdb
description: Guide for using DuckDB as an in-process OLAP SQL engine over Parquet, JSON, NDJSON, and CSV files, plus Python/Arrow integration and local agent log analytics.
---

# DuckDB In-Process Analytics

DuckDB (`https://duckdb.org/`) is a zero-server, vectorized SQL OLAP database optimized for analyzing Parquet, JSON/NDJSON, CSV, and Arrow datasets directly inside CLI scripts or Python processes.

## High-Value Use Cases

- **Zero-ETL File Queries:** Query nested JSONL, Parquet, and CSV files directly with `read_json_auto`, `read_parquet`, and `read_csv` without pre-loading tables.
- **Agent Telemetry & Eval Analytics:** Aggregate `~/.agents/hooks` JSONL audit logs, latency percentiles, and benchmark outputs locally in milliseconds.
- **Local RAG & Lakehouse Prep:** Deduplicate, chunk metadata, convert raw CSV/JSON dumps into compressed Parquet, or expose analytical views to `dbt-duckdb`.
- **Zero-Copy Python / Arrow:** Stream query results straight to PyArrow (`conn.sql(...).arrow()`), Polars, or Pandas without serialization overhead.

## Core Invariants & Performance Hygiene

- **Constrain Memory Intentionally:** Set explicit `SET memory_limit = '4GB';` and `SET temp_directory = '/tmp/duckdb_swap';` when processing large datasets on 16GB/20GB RAM machines.
- **Prefer Parquet Over Repeated JSON Scans:** Convert recurring multi-megabyte JSON/CSV inputs into partitioned Parquet files (`COPY (...) TO '...' (FORMAT PARQUET)`).
- **Concurrency:** Only one process may hold a read-write handle to a `.duckdb` file; open read-only (`read_only=True` or `duckdb -readonly`) when inspecting shared databases.

## Workflow

1. Inspect local binary: `duckdb --version` (installed declaratively via Home Manager).
2. Prototype queries interactively against files (`duckdb -c "DESCRIBE SELECT * FROM 'data.parquet'"`).
3. Parameterize SQL queries via prepared statements (`conn.execute("...", [param])`) when embedding in Python tools or MCP servers; never format untrusted strings into SQL.

## Live Documentation Protocol

1. Query `context7` MCP (`duckdb`) or check `https://duckdb.org/llms.txt` for SQL functions, extensions (`httpfs`, `fts`, `vss`), and Python API methods.
2. Check installed CLI/Python version (`duckdb --version` / `uv pip show duckdb`) before relying on recently introduced SQL syntax.
