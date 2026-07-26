"""
generate_data.py — Synthetic data generator for LogiTrack S.A.S. (Scenario D)

INTENTIONAL ANOMALIES (documented for pipeline detection):
  ANOMALY-1  DUPLICATE_ENVIOS     : ~50 TMS_ENVIOS rows share an existing id_envio
                                     (exact duplicates of real rows).
  ANOMALY-2  DATE_INCONSISTENCY   : ~30 TMS_ENVIOS rows where fec_entrega_real
                                     is earlier than fec_recepcion.
  ANOMALY-3  OUT_OF_RANGE_WEIGHT  : ~20 TMS_ENVIOS rows with peso_kg <= 0 or > 500.
"""

import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from faker import Faker
from tqdm import tqdm

# ─── Config ───────────────────────────────────────────────────────────────────

CONFIG_PATH = Path(__file__).parent / "config.yaml"

with open(CONFIG_PATH) as f:
    CFG = yaml.safe_load(f)

SEED: int = CFG["seed"]
DATE_START = pd.Timestamp(CFG["date_range"]["start"])
DATE_END   = pd.Timestamp(CFG["date_range"]["end"])
VOL        = CFG["volumes"]
NULL_RATE  = CFG["null_rate"]
OUTPUT_DIR = Path(CFG["output"]["path"])
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

rng  = np.random.default_rng(SEED)
fake = Faker("es_CO")
Faker.seed(SEED)

# ─── Colombian cities used by LogiTrack ───────────────────────────────────────

CITIES = {
    "BOG": {"name": "Bogotá",         "lat":  4.7110, "lon": -74.0721},
    "MED": {"name": "Medellín",        "lat":  6.2442, "lon": -75.5812},
    "CAL": {"name": "Cali",            "lat":  3.4516, "lon": -76.5319},
    "BAQ": {"name": "Barranquilla",    "lat": 10.9685, "lon": -74.7813},
    "BUC": {"name": "Bucaramanga",     "lat":  7.1198, "lon": -73.1227},
    "PEI": {"name": "Pereira",         "lat":  4.8133, "lon": -75.6961},
    "MAN": {"name": "Manizales",       "lat":  5.0703, "lon": -75.5138},
    "CTG": {"name": "Cartagena",       "lat": 10.3910, "lon": -75.4794},
    "SMR": {"name": "Santa Marta",     "lat": 11.2408, "lon": -74.1990},
    "CUC": {"name": "Cúcuta",          "lat":  7.8939, "lon": -72.5078},
}
CITY_CODES = list(CITIES.keys())

# ─── Helpers ──────────────────────────────────────────────────────────────────

def apply_nulls(series: pd.Series, rate: float = NULL_RATE) -> pd.Series:
    """Randomly set ~rate fraction of values to NaN."""
    mask = rng.random(len(series)) < rate
    result = series.copy().astype(object)
    result[mask] = None
    return result


def hash_doc(doc: str) -> str:
    return hashlib.sha256(doc.encode()).hexdigest()


def random_dates(n: int, start: pd.Timestamp, end: pd.Timestamp,
                 weights: np.ndarray | None = None) -> pd.DatetimeIndex:
    total_days = (end - start).days
    day_offsets = rng.choice(total_days, size=n, p=weights)
    return pd.DatetimeIndex([start + pd.Timedelta(days=int(d)) for d in day_offsets])


def seasonal_weights(start: pd.Timestamp, end: pd.Timestamp) -> np.ndarray:
    """Higher weights in Nov–Dec (peak) and slightly in Jan."""
    total_days = (end - start).days
    w = np.ones(total_days)
    for i in range(total_days):
        month = (start + pd.Timedelta(days=i)).month
        if month in (11, 12):
            w[i] = 2.5
        elif month == 1:
            w[i] = 1.3
    return w / w.sum()


# ─── Table generators ─────────────────────────────────────────────────────────

def gen_ope_conductores(n: int) -> pd.DataFrame:
    print(f"  Generating OPE_CONDUCTORES ({n} rows)...")
    ids = [f"COND-{i:05d}" for i in range(1, n + 1)]

    # City distribution: larger cities get more drivers
    city_weights = np.array([0.30, 0.20, 0.15, 0.10, 0.06, 0.05, 0.04, 0.04, 0.03, 0.03])
    city_weights /= city_weights.sum()
    cities = rng.choice(CITY_CODES, size=n, p=city_weights)

    vehicle_types = ["Moto", "Bicicleta", "Van", "Camion"]
    vehicle_weights = np.array([0.50, 0.20, 0.20, 0.10])
    vehicles = rng.choice(vehicle_types, size=n, p=vehicle_weights)

    tip_doc_opts = ["CC", "CE", "PAS"]
    tip_doc = rng.choice(tip_doc_opts, size=n, p=[0.90, 0.08, 0.02])
    raw_docs = [fake.numerify("##########") for _ in range(n)]
    doc_hashes = [hash_doc(d) for d in raw_docs]

    join_date_start = pd.Timestamp("2016-01-01")
    join_dates = pd.date_range(join_date_start, DATE_END, periods=n + 2)[
        rng.choice(range(n + 2), size=n, replace=False)
    ]

    ratings = np.clip(rng.normal(3.8, 0.6, size=n), 1.0, 5.0).round(2)
    activo  = rng.random(n) > 0.05  # 95% active

    df = pd.DataFrame({
        "cond_id":               ids,
        "nomb_cond":             [fake.first_name() for _ in range(n)],
        "apell_cond":            [fake.last_name() for _ in range(n)],
        "tip_doc":               tip_doc,
        "num_doc_hash":          doc_hashes,
        "fec_ingreso":           pd.DatetimeIndex(join_dates).date,
        "id_ciudad_base":        cities,
        "tip_vehiculo":          vehicles,
        "cod_zona_asignada":     [f"ZONA-{rng.integers(1, 301):03d}" for _ in range(n)],
        "activo":                activo,
        "calific_promedio_acum": ratings,
    })
    df["cod_zona_asignada"] = apply_nulls(df["cod_zona_asignada"])
    return df


def gen_cli_remitentes(n: int) -> pd.DataFrame:
    print(f"  Generating CLI_REMITENTES ({n} rows)...")
    ids = [f"REM-{i:04d}" for i in range(1, n + 1)]

    types = ["Ecommerce", "Farmaceutico", "Retail", "Telecomunicaciones", "Otro"]
    type_weights = np.array([0.40, 0.20, 0.25, 0.10, 0.05])
    tipo_cliente = rng.choice(types, size=n, p=type_weights)

    # SLA: same-day = 8h, next-day = 24h, mostly 24h
    sla_opts = [8.0, 24.0, 48.0]
    sla_weights = np.array([0.30, 0.60, 0.10])
    sla = rng.choice(sla_opts, size=n, p=sla_weights)

    penalidad = np.clip(rng.normal(5.0, 1.5, size=n), 2.0, 8.0).round(2)
    cities    = rng.choice(CITY_CODES, size=n)
    activo    = rng.random(n) > 0.05

    return pd.DataFrame({
        "id_remitente":      ids,
        "razon_social":      [fake.company() for _ in range(n)],
        "tipo_cliente":      tipo_cliente,
        "ciudad_principal":  cities,
        "sla_entrega_horas": sla,
        "penalidad_porc":    penalidad,
        "activo":            activo,
    })


def gen_geo_zonas(n: int) -> pd.DataFrame:
    print(f"  Generating GEO_ZONAS ({n} rows)...")
    ids = [f"ZONA-{i:03d}" for i in range(1, n + 1)]

    # ~30 zones per city
    cities = []
    for code in CITY_CODES:
        cities.extend([code] * 30)
    cities = cities[:n]

    tip_zona_opts = ["Residencial", "Comercial", "Industrial", "Periferica", "Centro"]
    tip_zona_weights = np.array([0.40, 0.25, 0.15, 0.12, 0.08])
    tip_zona = rng.choice(tip_zona_opts, size=n, p=tip_zona_weights)

    nivel_trafico = np.clip(rng.normal(3.0, 1.0, size=n), 1.0, 5.0).round(1)
    dist_bodega   = np.clip(rng.exponential(scale=15.0, size=n), 1.0, 80.0).round(2)

    lats, lons, barrios = [], [], []
    for c in cities:
        base_lat = CITIES[c]["lat"]
        base_lon = CITIES[c]["lon"]
        lats.append(round(base_lat + rng.uniform(-0.15, 0.15), 7))
        lons.append(round(base_lon + rng.uniform(-0.15, 0.15), 7))
        barrios.append(fake.street_name())

    df = pd.DataFrame({
        "id_zona":             ids,
        "nom_zona":            [f"Zona {i}" for i in ids],
        "id_ciudad":           cities,
        "barrio_referencia":   barrios,
        "latitud_centroide":   lats,
        "longitud_centroide":  lons,
        "nivel_trafico_prom":  nivel_trafico,
        "tip_zona":            tip_zona,
        "distancia_bodega_km": dist_bodega,
    })
    df["barrio_referencia"] = apply_nulls(df["barrio_referencia"])
    return df


def gen_tms_envios(n: int, cond_ids, rem_ids, zona_ids) -> pd.DataFrame:
    print(f"  Generating TMS_ENVIOS ({n} rows) — this may take a minute...")

    sw = seasonal_weights(DATE_START, DATE_END)
    fec_rec = random_dates(n, DATE_START, DATE_END, weights=sw)

    # Reception hour: concentrated 6am–10am (morning intake)
    # Delivery attempt: concentrated 8am–6pm
    rec_hour_weights = np.zeros(24)
    rec_hour_weights[6:10] = 4.0   # peak intake
    rec_hour_weights[10:14] = 2.0
    rec_hour_weights[14:18] = 1.0
    rec_hour_weights /= rec_hour_weights.sum()
    rec_hours   = rng.choice(24, size=n, p=rec_hour_weights)
    rec_minutes = rng.integers(0, 60, size=n)

    tip_paquete_opts    = ["Documento", "Paquete_Pequeno", "Paquete_Grande", "Fragil", "Refrigerado"]
    tip_paquete_weights = np.array([0.15, 0.35, 0.30, 0.12, 0.08])
    tip_paquete = rng.choice(tip_paquete_opts, size=n, p=tip_paquete_weights)

    peso = np.clip(rng.lognormal(mean=1.5, sigma=0.8, size=n), 0.1, 150.0).round(2)

    # SLA: received before 10am → same day, else next business day
    same_day_mask       = rec_hours < 10
    days_to_deliver     = np.where(same_day_mask, 0, 1)
    fec_prog            = fec_rec + pd.to_timedelta(days_to_deliver, unit="D")

    # Outcome: 85.7% delivered, 14.3% failed
    estado_opts    = ["Entregado", "No_Entregado", "Devuelto_Remitente"]
    estado_weights = np.array([0.857, 0.108, 0.035])
    estado_final   = rng.choice(estado_opts, size=n, p=estado_weights)

    motivo_opts    = ["AUS", "DIR", "ACC", "REC", "OTR"]  # causas de fallo
    motivo_weights = np.array([0.41, 0.27, 0.18, 0.09, 0.05])
    motivo_fallo   = rng.choice(motivo_opts, size=n, p=motivo_weights)
    # Only failed envíos have a motivo
    motivo_fallo   = np.where(estado_final == "Entregado", None, motivo_fallo)

    # Delivery dates
    delay_days        = np.where(
        estado_final == "Entregado",
        rng.integers(0, 3, size=n),  # delivered 0–2 days after programmed
        None,
    )
    fec_entrega_real  = pd.array([
        (fec_prog[i] + pd.Timedelta(days=int(delay_days[i])))
        if delay_days[i] is not None else pd.NaT
        for i in range(n)
    ])

    # Intento 1: always exists
    att1_day   = rng.integers(0, 2, size=n)
    fec_int1   = fec_prog + pd.to_timedelta(att1_day, unit="D")
    att1_hour_weights        = np.zeros(24)
    att1_hour_weights[8:18]  = 1.0
    att1_hour_weights       /= att1_hour_weights.sum()
    att1_hours = rng.choice(24, size=n, p=att1_hour_weights)
    att1_mins  = rng.integers(0, 60, size=n)
    res1_opts  = ["Entregado", "Ausente", "Direccion_Incorrecta", "Rechazado"]
    res1       = np.where(
        estado_final == "Entregado",
        "Entregado",
        rng.choice(res1_opts[1:], size=n),
    )

    # Intento 2: only for non-delivered on first attempt
    has_int2      = estado_final != "Entregado"
    fec_int2      = np.where(has_int2, fec_int1 + pd.Timedelta(days=1), pd.NaT)
    att2_hours    = np.where(has_int2, rng.integers(8, 18, size=n), None)
    att2_mins     = np.where(has_int2, rng.integers(0, 60, size=n), None)
    res2          = np.where(has_int2, rng.choice(res1_opts[1:], size=n), None)

    vr_declarado = np.clip(rng.lognormal(mean=10.0, sigma=1.2, size=n), 5000, 5_000_000).round(2)

    ids       = [f"ENV-{i:08d}" for i in range(1, n + 1)]
    cond_col  = rng.choice(cond_ids, size=n)
    rem_col   = rng.choice(rem_ids, size=n)
    zona_col  = rng.choice(zona_ids, size=n)

    df = pd.DataFrame({
        "id_envio":               ids,
        "id_remitente":           rem_col,
        "cond_id":                cond_col,
        "id_zona_destino":        zona_col,
        "tip_paquete":            tip_paquete,
        "peso_kg":                peso,
        "fec_recepcion":          fec_rec.date,
        "hra_recepcion":          [f"{h:02d}:{m:02d}:00" for h, m in zip(rec_hours, rec_minutes)],
        "fec_entrega_programada": fec_prog.date,
        "fec_intento1":           pd.DatetimeIndex(fec_int1).date,
        "hra_intento1":           [f"{h:02d}:{m:02d}:00" for h, m in zip(att1_hours, att1_mins)],
        "resultado_intento1":     res1,
        "fec_intento2":           [d.date() if isinstance(d, pd.Timestamp) else None for d in fec_int2],
        "hra_intento2":           [f"{h:02d}:{m:02d}:00" if h is not None else None
                                   for h, m in zip(att2_hours, att2_mins)],
        "resultado_intento2":     res2,
        "fec_entrega_real":       [d.date() if isinstance(d, pd.Timestamp) and not pd.isnull(d) else None
                                   for d in fec_entrega_real],
        "estado_final":           estado_final,
        "motivo_fallo_cod":       motivo_fallo,
        "vr_declarado":           vr_declarado,
    })

    # Apply 5% nulls on non-critical fields
    df["peso_kg"] = apply_nulls(df["peso_kg"])

    # ── ANOMALY-1: ~50 duplicate rows (same id_envio) ──────────────────────
    dup_indices = rng.choice(n, size=50, replace=False)
    dup_rows    = df.iloc[dup_indices].copy()
    df          = pd.concat([df, dup_rows], ignore_index=True)
    print(f"    [ANOMALY-1] Injected {len(dup_rows)} duplicate id_envio rows.")

    # ── ANOMALY-2: ~30 rows where fec_entrega_real < fec_recepcion ─────────
    bad_date_idx = rng.choice(n, size=30, replace=False)
    for idx in bad_date_idx:
        rec = df.at[idx, "fec_recepcion"]
        if rec is not None:
            df.at[idx, "fec_entrega_real"] = (
                pd.Timestamp(rec) - pd.Timedelta(days=rng.integers(1, 10))
            ).date()
    print("    [ANOMALY-2] Injected 30 rows with fec_entrega_real < fec_recepcion.")

    # ── ANOMALY-3: ~20 rows with out-of-range peso_kg ──────────────────────
    bad_weight_idx = rng.choice(n, size=20, replace=False)
    bad_weights    = rng.choice([-5.0, 0.0, 750.0, 999.9], size=20)
    for idx, w in zip(bad_weight_idx, bad_weights):
        df.at[idx, "peso_kg"] = w
    print("    [ANOMALY-3] Injected 20 rows with out-of-range peso_kg.")

    return df


def gen_gps_rutas(n: int, cond_ids) -> pd.DataFrame:
    print(f"  Generating GPS_RUTAS ({n} rows)...")

    ids      = [f"RUT-{i:07d}" for i in range(1, n + 1)]
    sw       = seasonal_weights(DATE_START, DATE_END)
    fec_ruta = random_dates(n, DATE_START, DATE_END, weights=sw)

    hra_inicio_h = rng.integers(5, 9, size=n)  # 5am–8am start
    hra_inicio_m = rng.integers(0, 60, size=n)
    duration_h   = rng.integers(6, 10, size=n)  # 6–10h shift
    hra_fin_h    = (hra_inicio_h + duration_h) % 24
    hra_fin_m    = rng.integers(0, 60, size=n)

    km         = np.clip(rng.normal(80, 25, size=n), 5, 250).round(2)
    paradas_pl = rng.integers(10, 50, size=n)
    completion = np.clip(rng.normal(0.92, 0.08, size=n), 0.4, 1.0)
    paradas_re = np.round(paradas_pl * completion).astype(int)
    desviacion = np.clip(rng.exponential(3, size=n), 0, 40).round(2)
    combustible= np.clip(rng.normal(20, 5, size=n), 2, 60).round(2)

    df = pd.DataFrame({
        "id_ruta":            ids,
        "cond_id":            rng.choice(cond_ids, size=n),
        "fec_ruta":           fec_ruta.date,
        "hra_inicio":         [f"{h:02d}:{m:02d}:00" for h, m in zip(hra_inicio_h, hra_inicio_m)],
        "hra_fin":            [f"{h:02d}:{m:02d}:00" for h, m in zip(hra_fin_h, hra_fin_m)],
        "km_recorridos":      km,
        "num_paradas_plan":   paradas_pl,
        "num_paradas_real":   paradas_re,
        "desviacion_ruta_km": desviacion,
        "consumo_combustible":combustible,
    })
    df["hra_fin"]             = apply_nulls(df["hra_fin"])
    df["km_recorridos"]       = apply_nulls(df["km_recorridos"])
    df["consumo_combustible"] = apply_nulls(df["consumo_combustible"])
    return df


def gen_cal_destinatarios(n: int, envio_ids) -> pd.DataFrame:
    print(f"  Generating CAL_DESTINATARIOS ({n} rows)...")
    ids     = [f"CAL-{i:08d}" for i in range(1, n + 1)]
    sel_ids = rng.choice(envio_ids, size=n, replace=True)

    # Ratings skew positive: most deliveries end well
    rating_weights = np.array([0.05, 0.05, 0.10, 0.30, 0.50])
    ratings  = rng.choice([1, 2, 3, 4, 5], size=n, p=rating_weights)

    canal_opts     = ["App", "SMS", "WhatsApp", "Email"]
    canal_weights  = np.array([0.40, 0.25, 0.25, 0.10])
    canales        = rng.choice(canal_opts, size=n, p=canal_weights)

    comments = [fake.sentence(nb_words=8) if rng.random() > 0.5 else None for _ in range(n)]

    sw       = seasonal_weights(DATE_START, DATE_END)
    fec_cal  = random_dates(n, DATE_START, DATE_END, weights=sw)

    df = pd.DataFrame({
        "id_calificacion":  ids,
        "id_envio":         sel_ids,
        "fec_calificacion": fec_cal.date,
        "puntaje_1_5":      ratings,
        "comentario_texto": comments,
        "canal_calificacion": canales,
    })
    return df


def gen_dir_novedades(n: int, envio_ids) -> pd.DataFrame:
    print(f"  Generating DIR_NOVEDADES ({n} rows)...")
    ids     = [f"NOV-{i:08d}" for i in range(1, n + 1)]
    sel_ids = rng.choice(envio_ids, size=n, replace=True)

    tip_opts     = ["Retraso", "Dano_Paquete", "Direccion_Incorrecta",
                    "Cliente_Ausente", "Acceso_Denegado", "Otro"]
    tip_weights  = np.array([0.35, 0.10, 0.20, 0.20, 0.08, 0.07])
    tip_novedad  = rng.choice(tip_opts, size=n, p=tip_weights)

    agentes     = [f"AGT-{rng.integers(1, 51):03d}" for _ in range(n)]
    req_accion  = rng.random(n) > 0.4

    sw      = seasonal_weights(DATE_START, DATE_END)
    fec_nov = random_dates(n, DATE_START, DATE_END, weights=sw)

    descs = [fake.sentence(nb_words=10) if rng.random() > NULL_RATE else None for _ in range(n)]

    df = pd.DataFrame({
        "id_novedad":        ids,
        "id_envio":          sel_ids,
        "fec_novedad":       fec_nov.date,
        "tip_novedad":       tip_novedad,
        "desc_novedad":      descs,
        "id_agente_registro":agentes,
        "requiere_accion":   req_accion,
    })
    df["id_agente_registro"] = apply_nulls(df["id_agente_registro"])
    return df


# ─── Export helpers ───────────────────────────────────────────────────────────

def save_table(df: pd.DataFrame, name: str, formats: list[str]):
    for fmt in formats:
        path = OUTPUT_DIR / fmt
        path.mkdir(parents=True, exist_ok=True)
        if fmt == "csv":
            df.to_csv(path / f"{name}.csv", index=False)
        elif fmt == "parquet":
            df.to_parquet(path / f"{name}.parquet", index=False, engine="pyarrow")
        elif fmt == "json":
            df.to_json(path / f"{name}.json", orient="records", lines=True, date_format="iso")
    print(f"    Saved {name}: {len(df):,} rows → {formats}")


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("=" * 60)
    print("LogiTrack Data Generator — Scenario D")
    print(f"Seed: {SEED} | Period: {DATE_START.date()} → {DATE_END.date()}")
    print("=" * 60)

    formats = CFG["output"]["formats"]

    # 1. Dimensions
    conductores = gen_ope_conductores(VOL["ope_conductores"])
    save_table(conductores, "ope_conductores", formats)

    remitentes = gen_cli_remitentes(VOL["cli_remitentes"])
    save_table(remitentes, "cli_remitentes", formats)

    zonas = gen_geo_zonas(VOL["geo_zonas"])
    save_table(zonas, "geo_zonas", formats)

    # 2. Facts (need FK pools from above)
    cond_ids  = conductores["cond_id"].tolist()
    rem_ids   = remitentes["id_remitente"].tolist()
    zona_ids  = zonas["id_zona"].tolist()

    envios = gen_tms_envios(VOL["tms_envios"], cond_ids, rem_ids, zona_ids)
    # Large table: parquet + csv
    save_table(envios, "tms_envios", [f for f in formats if f in ("csv", "parquet")])

    rutas = gen_gps_rutas(VOL["gps_rutas"], cond_ids)
    save_table(rutas, "gps_rutas", [f for f in formats if f in ("csv", "parquet")])

    # These two also in JSON
    extra_fmts = list(set(formats) | {"json"})
    envio_ids  = envios["id_envio"].unique().tolist()

    calificaciones = gen_cal_destinatarios(VOL["cal_destinatarios"], envio_ids)
    save_table(calificaciones, "cal_destinatarios", extra_fmts)

    novedades = gen_dir_novedades(VOL["dir_novedades"], envio_ids)
    save_table(novedades, "dir_novedades", extra_fmts)

    print("\n" + "=" * 60)
    print("Data generation complete.")
    print(f"Output directory: {OUTPUT_DIR.resolve()}")
    print("=" * 60)


if __name__ == "__main__":
    main()
