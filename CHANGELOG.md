# CHANGELOG

All notable changes to this project will be documented in this file.

## [Unreleased]

## [0.1.0] - 2026-07-25 — Juan Pablo EA

### Added — Phase 1: Synthetic Data Generation

- `data-generation/config.yaml`: centralised parameters (seed=42, date range, volumes per table, null rate, output formats)
- `data-generation/generate_data.py`: synthetic data generator for all 7 source tables of Scenario D (LogiTrack S.A.S.)
  - Realistic distributions: seasonal peaks in Nov–Dec (2.5×), morning delivery windows, failure rate 14.3%
  - Referential integrity enforced across all fact-dimension relationships
  - 5% controlled nulls on non-critical fields
  - 12-month historical coverage (2024-07-01 → 2025-07-01)
  - Three documented intentional anomalies for pipeline detection:
    - ANOMALY-1: 50 duplicate `id_envio` rows in `tms_envios`
    - ANOMALY-2: 30 rows where `fec_entrega_real` < `fec_recepcion`
    - ANOMALY-3: 20 rows with `peso_kg` ≤ 0 or > 500
  - Output formats: CSV, Parquet (all tables) + JSON (`cal_destinatarios`, `dir_novedades`)
- `data-generation/load_data.py`: bulk loader into PostgreSQL using `COPY FROM STDIN`
- `data-generation/init_db.sql`: DDL for `raw` schema with all 7 tables
- `data-generation/Dockerfile` + `data-generation/entrypoint.sh`: containerised runner
- `data-generation/requirements.txt`: Python dependencies
- `docker-compose.yml`: PostgreSQL 16 + data-generation service with health-check dependency
- `.env.example`: template for environment secrets (never committed)
