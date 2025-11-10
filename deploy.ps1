
# follow instructions at https://learn.microsoft.com/en-us/azure/azure-functions/functions-event-grid-blob-trigger?pivots=programming-language-python

# Assume the function app is already created.
# this is mainly focussed on deploying the function code and setting up the event grid subscription 
# the event grid subscription setup is not working yet. There is an issue with the endpoint url or authentication.
# follow instructions at https://learn.microsoft.com/en-us/azure/azure-functions/functions-event-grid-blob-trigger?pivots=programming-language-python

az login
az account set --subscription "<SUBSCRIPTION_ID_OR_NAME>"



$FUNCTIONAPPNAME = "<FUNCTION_APP_NAME>"
$RESOURCEGROUP = "<RESOURCE_GROUP>"
$AZURE_STORAGE_CONNECTION_STRING = "<AZURE_STORAGE_CONNECTION_STRING>"
$SFTP_HOST="sftp.example.com" 
$SFTP_PORT="22"
$SFTP_USER="sftpuser"
$SFTP_PASSWORD="sftppassword"
$STORAGE_ACCOUNT_NAME="storageaccountname"
$FUNCTION_NAME="blob_event_trigger"
$SUB_ID=az account show --query id --output tsv


az functionapp show --name $FUNCTIONAPPNAME --resource-group $RESOURCEGROUP



# set the application settings for the function app

az functionapp config appsettings set `
  --name $FUNCTIONAPPNAME `
  --resource-group $RESOURCEGROUP `
  --settings `
    SFTP_HOST=$SFTP_HOST `
    SFTP_PORT=$SFTP_PORT `
    SFTP_USER=$SFTP_USER `
    SFTP_PASSWORD=$SFTP_PASSWORD `
    fdc3b0_STORAGE=$AZURE_STORAGE_CONNECTION_STRING

# deploy the function code. first zip up the function code
 Remove-Item -Path .\functionapp.zip -ErrorAction SilentlyContinue
Compress-Archive -Path * -DestinationPath .\functionapp.zip -Force
   
az functionapp deployment source config-zip `
  --resource-group $RESOURCEGROUP `
  --name $FUNCTIONAPPNAME `
  --src .\functionapp.zip



# monitor the function app logs (optional))
az webapp log tail --resource-group $RESOURCEGROUP --name $FUNCTIONAPPNAME




# setup event grid -- not working yet 






# Build the webhook URL for the Azure Function
# you can use the webhook URL when you setup the event grid subscription manually. that seems to work!
$code=az functionapp keys list -n $FUNCTIONAPPNAME -g $RESOURCEGROUP --query "systemKeys.blobs_extension" -o tsv
$webhookUrl = "https://$FUNCTIONAPPNAME.azurewebsites.net/runtime/webhooks/blobs?functionName=Host.Functions.$FUNCTION_NAME&code=$code"
Write-Host "Webhook URL: $webhookUrl"

# create a system topic for the storage account
az eventgrid system-topic create `
  --resource-group $RESOURCEGROUP `
  --name "$STORAGE_ACCOUNT_NAME-blob-events" `
  --location $LOCATION `
  --topic-type "Microsoft.Storage.StorageAccounts" `
  --source "/subscriptions/$SUB_ID/resourceGroups/$RESOURCEGROUP/providers/Microsoft.Storage/storageAccounts/$STORAGE_ACCOUNT_NAME"

# extract the existing system topic name
$systemTopicName = az eventgrid system-topic list `
  --resource-group $RESOURCEGROUP `
  --query "[?source=='/subscriptions/$SUB_ID/resourceGroups/$RESOURCEGROUP/providers/Microsoft.Storage/storageAccounts/$STORAGE_ACCOUNT_NAME'].name" `
  --output tsv
Write-Host "System Topic Name: $systemTopicName"
$filter="/blobServices/default/containers/mycontainer"
az eventgrid system-topic event-subscription create `
  --resource-group $RESOURCEGROUP `
  --name "my-blob-event-sub" `
  --system-topic-name "dirco9d86-58a2becd-3ba7-49ed-b2b1-f52cc79fb0de" `
  --endpoint-type "webhook" `
  --endpoint $webhookUrl `
  --included-event-types "Microsoft.Storage.BlobCreated" `
  --subject-begins-with $filter


az eventgrid event-subscription list `
  --resource-group $RESOURCEGROUP `
  --source-resource-id "/subscriptions/$SUB_ID/resourceGroups/$RESOURCEGROUP/providers/Microsoft.Storage/storageAccounts/$STORAGE_ACCOUNT_NAME" `
  --output table


# upload a test blob to trigger the function

# copy testfile.txt to a new file and generate a unique name. 
$uniqueid = [guid]::NewGuid().ToString()
Copy-Item -Path ".\testfile.sample" -Destination ".\testblob.txt"
# rename the copied file to include the unique id
Rename-Item -Path ".\testblob.txt" -NewName "testblob_$uniqueid.txt"

# upload a blob to test
az storage blob upload `
  --account-name $STORAGE_ACCOUNT_NAME `
  --container-name "ftpcontainer" `
  --name "testblob_$uniqueid.txt" `
  --file ".\testblob_$uniqueid.txt"


