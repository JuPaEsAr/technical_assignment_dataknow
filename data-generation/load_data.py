"""
load_data.py — Load generated CSV files into PostgreSQL (raw schema).

Uses COPY FROM STDIN via psycopg2 for high-throughput bulk loading.
Runs init_db.sql to create the schema/tables before loading.
"""

import io
import os
import time
from pathlib import Path

import pandas as pd
import psycopg2
import yaml

CONFIG_PATH = Path(__file__).parent / "config.yaml"
with open(CONFIG_PATH) as f:
    CFG = yaml.safe_load(f)

DB_CFG   = CFG["database"]
CSV_DIR  = Path(CFG["output"]["path"]) / "csv"
DDL_PATH = Path(__file__).parent / "init_db.sql"

TABLES = [
    "ope_conductores",
    "cli_remitentes",
    "geo_zonas",
    "tms_envios",
    "gps_rutas",
    "cal_destinatarios",
    "dir_novedades",
]


def get_conn():
    return psycopg2.connect(
        host=os.environ.get("DB_HOST", DB_CFG["host"]),
        port=int(os.environ.get("DB_PORT", DB_CFG["port"])),
        dbname=os.environ.get("DB_NAME", DB_CFG["name"]),
        user=os.environ.get("DB_USER", DB_CFG["user"]),
        password=os.environ.get("POSTGRES_PASSWORD", ""),
    )


def init_schema(conn):
    with open(DDL_PATH) as f:
        ddl = f.read()
    with conn.cursor() as cur:
        cur.execute(ddl)
    conn.commit()
    print("  Schema initialized.")


def copy_table(conn, table: str, csv_path: Path):
    t0 = time.time()
    df = pd.read_csv(csv_path, low_memory=False)
    n  = len(df)

    buf = io.StringIO()
    df.to_csv(buf, index=False, header=True)
    buf.seek(0)

    with conn.cursor() as cur:
        cur.execute(f"TRUNCATE raw.{table} CASCADE")
        cur.copy_expert(
            f"COPY raw.{table} FROM STDIN WITH CSV HEADER NULL ''",
            buf,
        )
    conn.commit()
    elapsed = time.time() - t0
    print(f"  Loaded {table:25s}: {n:>10,} rows  ({elapsed:.1f}s)")
    return n


def verify_counts(conn):
    print("\n  Row counts (SELECT COUNT(*)):")
    with conn.cursor() as cur:
        for table in TABLES:
            cur.execute(f"SELECT COUNT(*) FROM raw.{table}")
            count = cur.fetchone()[0]
            print(f"    raw.{table:25s}: {count:>10,}")


def main():
    print("=" * 60)
    print("LogiTrack Data Loader — PostgreSQL")
    print("=" * 60)

    conn = get_conn()
    print("  Connected to PostgreSQL.")

    init_schema(conn)

    total = 0
    for table in TABLES:
        csv_path = CSV_DIR / f"{table}.csv"
        if not csv_path.exists():
            print(f"  WARNING: {csv_path} not found, skipping.")
            continue
        total += copy_table(conn, table, csv_path)

    verify_counts(conn)
    conn.close()

    print(f"\nTotal rows loaded: {total:,}")
    print("=" * 60)


if __name__ == "__main__":
    main()
