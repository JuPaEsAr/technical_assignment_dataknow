import os

SUBSCRIPTION_ID   = os.environ["AZURE_SUBSCRIPTION_ID"]
RESOURCE_GROUP    = os.environ.get("AZURE_RESOURCE_GROUP", "rg-logitrack-dev")
ADF_NAME          = os.environ.get("ADF_NAME", "adf-logitrack-dev")
STORAGE_ACCOUNT   = os.environ.get("AZURE_STORAGE_ACCOUNT_NAME", "stlogitrackdev27")
LOCATION          = os.environ.get("AZURE_LOCATION", "centralus")

LS_POSTGRESQL = "ls-postgresql-logitrack"
LS_ADLS       = "ls-adls-logitrack"

BRONZE = "bronze"
SILVER = "silver"
GOLD   = "gold"

RAW_TABLES = [
    "ope_conductores",
    "cli_remitentes",
    "geo_zonas",
    "tms_envios",
    "gps_rutas",
    "cal_destinatarios",
    "dir_novedades",
]
