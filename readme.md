# Dirco Functions Project

This repository contains an Azure Functions app that uploads files to an SFTP server. It includes:

- Blob/Event Grid processing function (`blob_event_trigger`) that receives Storage BlobCreated events and uploads the blob to an SFTP server.
- HTTP-triggered function (`http_upload`) that generates a unique file and uploads it to the same SFTP location.
- Deployment script to zip and deploy the app and wire up Event Grid subscriptions: `deployscript.ps1`.

## Table of contents

- Prerequisites
- Project structure
- Environment variables
- Local development and testing
- Deployment
- Event Grid / webhook details
- Troubleshooting
- Security notes

## Prerequisites

- Azure CLI (latest) installed and logged in (az login).
- Azure Functions Core Tools (for local testing): `func`.
- Python 3.8+ (matching your function runtime) and `pip`.
- Required Python packages (see `requirements.txt`).
- An SFTP server reachable from the Function App (host, user, password or private key).

## Project structure

- `function_app.py` - The Azure Functions entrypoints and implementation (Event Grid and HTTP upload handlers).
- `deployscript.ps1` - PowerShell deployment script that packages and deploys the function and sets Event Grid subscriptions.
- `requirements.txt` - Python dependencies.
- `local.settings.json` - Local settings for Functions Core Tools (not checked into source control normally).

## Environment variables

The functions expect the following environment variables to be set (either in `local.settings.json` for local testing or in App Settings for the Function App):

- `SFTP_HOST` - SFTP server host
- `SFTP_USER` - SFTP username
- `SFTP_PASSWORD` - SFTP password (optional if using private key)
- `SFTP_PRIVATE_KEY` - PEM-format private key string (optional if using password)
- `SFTP_PORT` - SFTP port (defaults to 22)
- `SFTP_REMOTE_PATH` - Base remote path on the SFTP server (defaults to `/`)

Storage and Function App settings used in the deployment script:

- `fdc3b0_STORAGE` - Storage connection string used by the blob processing function (or whichever binding name the function expects)
- `FUNCTIONAPPNAME` - Name of the Azure Function App
- `RESOURCEGROUP` - Azure resource group name
- `STORAGE_ACCOUNT_NAME` - Storage account name used for Event Grid
- `LOCATION` - Azure location for resources

## Local development and testing

1. Install dependencies:

```powershell
pip install -r requirements.txt
```

2. Start Functions host locally:

```powershell
func start
```

3. Test the HTTP upload function:

```powershell
Invoke-WebRequest "http://localhost:7071/api/http_upload" -UseBasicParsing
```

4. To simulate Event Grid validation locally, POST a validation event to the function webhook endpoint using the `eventgrid` webhook path and the system key.

## Deployment (using `deployscript.ps1`)

The `deploy.ps1` script performs these main actions:

- Zips the function app into `functionapp.zip`.
- Sets app settings on the function app.
- Deploys the zip using `az functionapp deployment source config-zip` and Core Tools.
- Optionally creates or reuses an Event Grid "system topic" for the storage account and creates an event subscription to the function webhook.
- Attempts to tail logs to show deployment and validation output.

Important notes when running the script:

- Make sure you are logged in to `az` and the correct subscription is selected:

```powershell
az login
az account set --subscription <subscription-id-or-name>
```

- The script expects  `$SUB_ID` variable
- If a system topic already exists for the storage account, the script will reuse it. Not working yet

## Event Grid / webhook details

- Use the `blobs` webhook path when creating Event Grid subscriptions:

  `https://<functionapp>.azurewebsites.net/runtime/webhooks/blobs?functionName=<FUNCTION>&code=<SYSTEM_KEY>`

- The webhook requires a system-level function key (not a function-specific key) commonly named `blobs_extension`, or similar. The deployment script picks an available system key.

- If you prefer system-topic subscriptions, the script will create a system topic named `<STORAGE_ACCOUNT_NAME>-blob-events` (if not already present) and create a system-topic event subscription. Not working yet

## Troubleshooting

- Webhook validation handshake failed:
  - Verify the Function App is Running:
    ```powershell
    az webapp show --name $FUNCTIONAPPNAME --resource-group $RESOURCEGROUP --query state --output tsv
    ```
  - Confirm the function name is deployed:
    ```powershell
    az functionapp function list --name $FUNCTIONAPPNAME --resource-group $RESOURCEGROUP --query "[].name" --output table
    ```
  - Check function app keys and ensure a system key exists (use that key in the URL):
    ```powershell
    az functionapp keys list --name $FUNCTIONAPPNAME --resource-group $RESOURCEGROUP --output json | ConvertFrom-Json | Format-List
    ```
  - Tail logs while creating the subscription to observe the validation request:
    ```powershell
    az webapp log tail --name $FUNCTIONAPPNAME --resource-group $RESOURCEGROUP
    ```
  - App Service Authentication (EasyAuth): if enabled, Event Grid's anonymous validation may be blocked. Either disable EasyAuth for webhook or ensure the function accepts the system key.

- Permission errors when deploying zip (Permission denied):
  - Ensure the user running the script has read access to the project folder and the script isn't run from a locked mount.
  - Running PowerShell as Administrator may resolve local permission issues.

## Security notes

- Do not commit `local.settings.json` with secrets into source control.
- When using private keys, store them securely in Azure Key Vault and populate App Settings via a secure deployment process.
