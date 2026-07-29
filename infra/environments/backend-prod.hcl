# Backend config for the prod environment.
# Usage:
#   export ARM_ACCESS_KEY=$(az storage account keys list \
#     --resource-group rg-logitrack-tfstate \
#     --account-name stlogitracktfstateprod \
#     --query "[0].value" -o tsv)
#   terraform init -backend-config=environments/backend-prod.hcl
#
# No key in this file (never commit it) — it's read from the ARM_ACCESS_KEY
# env var at init time. Access-key auth is used instead of `use_azuread_auth`
# because this tenant blocks Microsoft.Authorization role-assignment
# operations entirely, so RBAC-only backend auth isn't viable here.
# The Storage Account is created once by bootstrap/ (see bootstrap/outputs.tf).

resource_group_name  = "rg-logitrack-tfstate"
storage_account_name = "stlogitracktfstateprod"
container_name       = "tfstate"
key                  = "logitrack-prod.tfstate"
