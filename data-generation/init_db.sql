-- DDL for LogiTrack raw schema (Scenario D)
-- All tables mirror source system nomenclature exactly.

CREATE SCHEMA IF NOT EXISTS raw;

-- ─────────────────────────────────────────────
-- Dimension-like tables
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS raw.ope_conductores (
    cond_id               VARCHAR(20)    PRIMARY KEY,
    nomb_cond             VARCHAR(100)   NOT NULL,
    apell_cond            VARCHAR(100)   NOT NULL,
    tip_doc               VARCHAR(10)    NOT NULL,
    num_doc_hash          VARCHAR(64)    NOT NULL,
    fec_ingreso           DATE           NOT NULL,
    id_ciudad_base        VARCHAR(10)    NOT NULL,
    tip_vehiculo          VARCHAR(20)    NOT NULL,
    cod_zona_asignada     VARCHAR(20),
    activo                BOOLEAN        NOT NULL,
    calific_promedio_acum NUMERIC(3,2)
);

CREATE TABLE IF NOT EXISTS raw.cli_remitentes (
    id_remitente          VARCHAR(20)    PRIMARY KEY,
    razon_social          VARCHAR(200)   NOT NULL,
    tipo_cliente          VARCHAR(50)    NOT NULL,
    ciudad_principal      VARCHAR(10)    NOT NULL,
    sla_entrega_horas     NUMERIC(5,2)   NOT NULL,
    penalidad_porc        NUMERIC(5,2)   NOT NULL,
    activo                BOOLEAN        NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.geo_zonas (
    id_zona               VARCHAR(20)    PRIMARY KEY,
    nom_zona              VARCHAR(100)   NOT NULL,
    id_ciudad             VARCHAR(10)    NOT NULL,
    barrio_referencia     VARCHAR(100),
    latitud_centroide     NUMERIC(10,7)  NOT NULL,
    longitud_centroide    NUMERIC(10,7)  NOT NULL,
    nivel_trafico_prom    NUMERIC(3,1)   NOT NULL,
    tip_zona              VARCHAR(30)    NOT NULL,
    distancia_bodega_km   NUMERIC(6,2)   NOT NULL
);

-- ─────────────────────────────────────────────
-- Fact-like tables
-- ─────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS raw.tms_envios (
    id_envio              VARCHAR(30)    NOT NULL,
    id_remitente          VARCHAR(20)    NOT NULL,
    cond_id               VARCHAR(20)    NOT NULL,
    id_zona_destino       VARCHAR(20)    NOT NULL,
    tip_paquete           VARCHAR(30)    NOT NULL,
    peso_kg               NUMERIC(8,2),
    fec_recepcion         DATE           NOT NULL,
    hra_recepcion         TIME           NOT NULL,
    fec_entrega_programada DATE          NOT NULL,
    fec_intento1          DATE,
    hra_intento1          TIME,
    resultado_intento1    VARCHAR(30),
    fec_intento2          DATE,
    hra_intento2          TIME,
    resultado_intento2    VARCHAR(30),
    fec_entrega_real      DATE,
    estado_final          VARCHAR(30)    NOT NULL,
    motivo_fallo_cod      VARCHAR(10),
    vr_declarado          NUMERIC(12,2)  NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.gps_rutas (
    id_ruta               VARCHAR(30)    PRIMARY KEY,
    cond_id               VARCHAR(20)    NOT NULL,
    fec_ruta              DATE           NOT NULL,
    hra_inicio            TIME           NOT NULL,
    hra_fin               TIME,
    km_recorridos         NUMERIC(8,2),
    num_paradas_plan      INTEGER        NOT NULL,
    num_paradas_real      INTEGER,
    desviacion_ruta_km    NUMERIC(8,2),
    consumo_combustible   NUMERIC(8,2)
);

CREATE TABLE IF NOT EXISTS raw.cal_destinatarios (
    id_calificacion       VARCHAR(30)    PRIMARY KEY,
    id_envio              VARCHAR(30)    NOT NULL,
    fec_calificacion      DATE           NOT NULL,
    puntaje_1_5           INTEGER        NOT NULL,
    comentario_texto      TEXT,
    canal_calificacion    VARCHAR(30)    NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.dir_novedades (
    id_novedad            VARCHAR(30)    PRIMARY KEY,
    id_envio              VARCHAR(30)    NOT NULL,
    fec_novedad           DATE           NOT NULL,
    tip_novedad           VARCHAR(50)    NOT NULL,
    desc_novedad          TEXT,
    id_agente_registro    VARCHAR(20),
    requiere_accion       BOOLEAN        NOT NULL
);
