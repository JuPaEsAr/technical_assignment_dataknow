# Fase 1 — Generación de Datos Sintéticos

Generación de un conjunto de datos sintético que simula la operación real de LogiTrack durante un año (julio 2024 – julio 2025), incluyendo anomalías intencionalmente inyectadas para validar la capa Silver del pipeline.

---

## Tablas generadas

| Tabla | Descripción | Filas |
|-------|-------------|------:|
| `ope_conductores` | Conductores activos de la flota | 500 |
| `cli_remitentes` | Clientes remitentes (empresas) | 200 |
| `geo_zonas` | Zonas geográficas de cobertura | 300 |
| `tms_envios` | Envíos (tabla de hechos principal) | 2 000 000 |
| `gps_rutas` | Puntos GPS por envío | 100 000 |
| `cal_destinatarios` | Destinatarios finales | 300 000 |
| `dir_novedades` | Novedades e incidencias por envío | 150 000 |
| | **Total** | **2 550 050** |

---

## Anomalías inyectadas

El dataset incluye tres anomalías controladas que la capa Silver del pipeline debe detectar y marcar con columnas `flag_*`:

| ID | Descripción | Campo | Acción en Silver |
|----|-------------|-------|-----------------|
| **ANOMALY-1** | ~50 filas duplicadas en `tms_envios` | `id_envio` | Deduplicación con Window function (`rowNumber`) |
| **ANOMALY-2** | `fec_entrega_real < fec_recepcion` (~1 %) | Fechas | `flag_date_inversion = true` |
| **ANOMALY-3** | `peso_kg ≤ 0` o `peso_kg > 500` (~1 %) | `peso_kg` | `flag_weight_anomaly = true` |

---

## Archivos

```
data-generation/
├── generate_data.py    # Generación de datos con Faker (seed=42, reproducible)
├── load_data.py        # Carga a PostgreSQL por lotes (batch insert)
├── init_db.sql         # DDL: schema raw + 7 tablas + índices
├── config.yaml         # Parámetros: volúmenes, rango de fechas, formatos de salida
├── entrypoint.sh       # Script Docker: genera → espera PG → carga
├── Dockerfile          # python:3.11-slim + psycopg2 + dependencias
├── requirements.txt
└── output/
    ├── csv/            # Una archivo CSV por tabla
    └── parquet/        # Un archivo Parquet por tabla (Snappy)
```

---

## Configuración (`config.yaml`)

```yaml
seed: 42                      # Reproducibilidad garantizada

date_range:
  start: "2024-07-01"
  end:   "2025-07-01"

volumes:
  ope_conductores:   500
  cli_remitentes:    200
  geo_zonas:         300
  tms_envios:    2000000
  gps_rutas:      100000
  cal_destinatarios: 300000
  dir_novedades:  150000

null_rate: 0.05               # 5 % de nulos en campos opcionales

output:
  formats: [csv, parquet]     # JSON adicional para cal_destinatarios y dir_novedades
```

---

## Cómo ejecutar

### Con Docker Compose (recomendado)

```bash
# Levanta PostgreSQL y ejecuta la generación + carga automáticamente
docker compose up data-generation
```

El contenedor:
1. Arranca y espera a que PostgreSQL esté disponible (`pg_isready`)
2. Ejecuta `generate_data.py` → genera los archivos en `output/`
3. Ejecuta `load_data.py` → carga todos los datos en PostgreSQL (`raw` schema)

### Verificar la carga

```bash
# Conectarse al PostgreSQL local
docker compose exec postgres psql -U logitrack -d logitrack_db -c "
  SELECT schemaname, tablename, n_live_tup AS filas
  FROM pg_stat_user_tables
  WHERE schemaname = 'raw'
  ORDER BY n_live_tup DESC;
"
```

### Acceder a pgAdmin

Navegar a `http://localhost:5050` con las credenciales definidas en `.env`.

---

## Modelo de datos (schema `raw`)

```
ope_conductores          cli_remitentes
  id_conductor (PK)        id_remitente (PK)
  nombre                   razon_social
  apellido                 ciudad_origen
  tipo_licencia            telefono
  ciudad_base
  telefono                geo_zonas
                            id_zona (PK)
tms_envios (fact)           nombre_zona
  id_envio (PK)             ciudad
  id_conductor (FK)         departamento
  id_remitente (FK)
  id_destinatario (FK)   gps_rutas
  id_zona (FK)              id_punto (PK)
  fec_recepcion             id_envio (FK)
  fec_entrega_prometida     timestamp_punto
  fec_entrega_real          latitud / longitud
  estado_envio              velocidad_kmh
  tipo_paquete
  peso_kg                cal_destinatarios
  volumen_cm3               id_destinatario (PK)
  valor_declarado           nombre_destinatario
  nombre_receptor           direccion / ciudad
  intentos_entrega          telefono

dir_novedades
  id_novedad (PK)
  id_envio (FK)
  id_conductor (FK)
  tipo_novedad
  descripcion
  fec_novedad
```
