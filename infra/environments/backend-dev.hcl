# Backend config for the dev environment.
# Usage:
#   export ARM_ACCESS_KEY=$(az storage account keys list \
#     --resource-group rg-logitrack-tfstate \
#     --account-name stlogitracktfstatedev27 \
#     --query "[0].value" -o tsv)
#   terraform init -backend-config=environments/backend-dev.hcl
#
# No key in this file (never commit it) — it's read from the ARM_ACCESS_KEY
# env var at init time. Access-key auth is used instead of `use_azuread_auth`
# because this tenant blocks Microsoft.Authorization role-assignment
# operations entirely, so RBAC-only backend auth isn't viable here.
# The Storage Account is created once by bootstrap/ (see bootstrap/outputs.tf).

resource_group_name  = "rg-logitrack-tfstate"
storage_account_name = "stlogitracktfstatedev27"
container_name       = "tfstate"
key                  = "logitrack-dev.tfstate"
