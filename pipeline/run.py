"""
run.py — Entry point: create all ADF resources and optionally trigger pipelines.

Usage:
  # 1. Get a token on the host (Windows PowerShell):
  #    $env:AZURE_ACCESS_TOKEN = az account get-access-token --query accessToken -o tsv
  #
  # 2. Run:
  #    docker compose run --rm -e AZURE_SUBSCRIPTION_ID=... -e AZURE_ACCESS_TOKEN pipeline --setup
  #    docker compose run --rm -e AZURE_SUBSCRIPTION_ID=... -e AZURE_ACCESS_TOKEN pipeline --setup --trigger
  #    docker compose run --rm -e AZURE_SUBSCRIPTION_ID=... -e AZURE_ACCESS_TOKEN pipeline --trigger
"""

import argparse
import os
import time
from azure.core.credentials import AccessToken
from azure.mgmt.datafactory import DataFactoryManagementClient

from config import SUBSCRIPTION_ID, RESOURCE_GROUP, ADF_NAME
from datasets import create_datasets
from bronze import create_bronze_pipeline
from silver import create_silver_pipeline
from gold import create_gold_pipeline


class _StaticTokenCredential:
    """Wraps a bearer token obtained from the host `az account get-access-token`."""
    def __init__(self, token: str):
        self._token = token

    def get_token(self, *scopes, **kwargs) -> AccessToken:
        return AccessToken(self._token, int(time.time()) + 3600)


def get_client() -> DataFactoryManagementClient:
    token = os.environ.get("AZURE_ACCESS_TOKEN")
    if not token:
        raise EnvironmentError(
            "AZURE_ACCESS_TOKEN is not set.\n"
            "Run on the host (PowerShell):\n"
            "  $env:AZURE_ACCESS_TOKEN = az account get-access-token --query accessToken -o tsv\n"
            "Then pass it with: -e AZURE_ACCESS_TOKEN"
        )
    return DataFactoryManagementClient(
        credential=_StaticTokenCredential(token),
        subscription_id=SUBSCRIPTION_ID,
    )


def trigger_and_wait(client, pipeline_name: str) -> None:
    print(f"\n  Triggering {pipeline_name}...")
    run = client.pipelines.create_run(RESOURCE_GROUP, ADF_NAME, pipeline_name)
    run_id = run.run_id

    while True:
        status = client.pipeline_runs.get(RESOURCE_GROUP, ADF_NAME, run_id)
        state = status.status
        print(f"    [{pipeline_name}] status: {state}")
        if state in ("Succeeded", "Failed", "Cancelled"):
            break
        time.sleep(30)

    if state != "Succeeded":
        raise RuntimeError(f"{pipeline_name} ended with status: {state}")
    print(f"  {pipeline_name} completed successfully.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--setup",   action="store_true", help="Create ADF resources")
    parser.add_argument("--trigger", action="store_true", help="Trigger pipelines")
    args = parser.parse_args()

    if not args.setup and not args.trigger:
        parser.print_help()
        return

    client = get_client()

    if args.setup:
        print("\n=== Creating ADF datasets ===")
        create_datasets(client, RESOURCE_GROUP, ADF_NAME)

        print("\n=== Creating Bronze pipeline ===")
        create_bronze_pipeline(client, RESOURCE_GROUP, ADF_NAME)

        print("\n=== Creating Silver data flows + pipeline ===")
        create_silver_pipeline(client, RESOURCE_GROUP, ADF_NAME)

        print("\n=== Creating Gold data flows + pipeline ===")
        create_gold_pipeline(client, RESOURCE_GROUP, ADF_NAME)

        print("\n=== Setup complete ===")

    if args.trigger:
        trigger_and_wait(client, "pl_bronze_ingestion")
        trigger_and_wait(client, "pl_silver_transform")
        trigger_and_wait(client, "pl_gold_aggregate")
        print("\n=== All pipelines completed successfully ===")


if __name__ == "__main__":
    main()
