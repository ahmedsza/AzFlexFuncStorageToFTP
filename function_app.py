import azure.functions as func
import logging
import os
import io
import paramiko
from paramiko.ssh_exception import SSHException
import uuid
import socket

app = func.FunctionApp()

@app.blob_trigger(arg_name="myblob", source="EventGrid", path="mycontainer",
                           connection="fdc3b0_STORAGE") 
def EventGridBlobTrigger(myblob: func.InputStream):
    logging.info(f"Python blob trigger function processed blob"
                f"Name: {myblob.name}"
                f"Blob Size: {myblob.length} bytes")



# @app.blob_trigger(arg_name="myblob", path="mycontainer",connection="fdc3b0_STORAGE")
def blob_trigger(myblob: func.InputStream):
    """
    Triggered by a new blob in container 'mycontainer'.
    Streams the blob to a configured SFTP server.

    Environment variables required for auth:
      - SFTP_HOST (required)
      - SFTP_USER (required)
      - Either SFTP_PASSWORD or SFTP_PRIVATE_KEY (PEM contents)
    Optional:
      - SFTP_PORT (default 22)
      - SFTP_REMOTE_PATH (default '/')
    """
    logging.info(f"Python blob trigger function processed blob. Name: {myblob.name} Size: {myblob.length} bytes")

    # Read SFTP configuration from environment early so we can use it for diagnostics
    host = os.environ.get("SFTP_HOST")
    user = os.environ.get("SFTP_USER")
    port = int(os.environ.get("SFTP_PORT", "22"))
    password = os.environ.get("SFTP_PASSWORD")
    private_key_str = os.environ.get("SFTP_PRIVATE_KEY")
    remote_base = os.environ.get("SFTP_REMOTE_PATH", "/")

    # Determine outgoing public IP via an HTTP service (ifconfig.me) as a best-effort
    try:
        # Import here so requests is optional unless this path runs
        import requests
        # ifconfig.me responds with plain text IP. Use a short timeout and a User-Agent.
        resp = requests.get("https://ifconfig.me", timeout=3, headers={"User-Agent": "curl/7.54.0"})
        if resp.status_code == 200:
            outgoing_ip = resp.text.strip()
            logging.info(f"Outgoing public IP address: {outgoing_ip}")
        else:
            logging.warning(f"Could not determine outgoing IP address: HTTP {resp.status_code}")
    except Exception as e:
        logging.warning(f"Could not determine outgoing IP address via HTTP: {e}")
    if not host or not user or (not password and not private_key_str):
        logging.error("Missing SFTP configuration. Require SFTP_HOST, SFTP_USER and SFTP_PASSWORD or SFTP_PRIVATE_KEY.")
        return

    # Derive remote filename from blob name
    # Derive remote filename from blob name and add GUID for uniqueness
    base_filename = os.path.basename(myblob.name) or "upload.bin"
    name_parts = os.path.splitext(base_filename)
    unique_filename = f"{name_parts[0]}_{uuid.uuid4()}{name_parts[1]}"
    
    # Ensure remote path uses forward slashes
    remote_path = os.path.join(remote_base, unique_filename).replace("\\", "/")

    transport = None
    sftp = None
    try:
        logging.info(f"Connecting to SFTP {host}:{port} as {user}")
        transport = paramiko.Transport((host, port))

        if private_key_str:
            # Load a private key from PEM contents. Support RSA or Ed25519 if available.
            key_file = io.StringIO(private_key_str)
            pkey = None
            load_error = None
            try:
                pkey = paramiko.RSAKey.from_private_key(key_file)
            except Exception as e:
                load_error = e
                try:
                    key_file.seek(0)
                    pkey = paramiko.Ed25519Key.from_private_key(key_file)
                except Exception as e2:
                    logging.exception("Failed to load private key from SFTP_PRIVATE_KEY")
                    raise load_error
            transport.connect(username=user, pkey=pkey)
        else:
            transport.connect(username=user, password=password)

        sftp = paramiko.SFTPClient.from_transport(transport)

        # Ensure stream is at start
        try:
            myblob.seek(0)
        except Exception:
            pass

        logging.info(f"Uploading blob to SFTP {remote_path}")
        # Stream the blob to remote using putfo (file-like object)
        sftp.putfo(myblob, remote_path)
        logging.info(f"Upload succeeded: {remote_path}")

    except SSHException:
        logging.exception("SSH / SFTP error during upload")
        raise
    except Exception:
        logging.exception("Unexpected error uploading blob to SFTP")
        raise
    finally:
        if sftp:
            try:
                sftp.close()
            except Exception:
                pass
        if transport:
            try:
                transport.close()
            except Exception:
                pass

@app.blob_trigger(arg_name="myblob", path="mycontainer",source=func.BlobSource.EVENT_GRID,
                               connection="fdc3b0_STORAGE")
def blob_event_trigger(myblob: func.InputStream):
    """
    Triggered by a new blob in container 'mycontainer'.
    Streams the blob to a configured SFTP server.

    Environment variables required for auth:
      - SFTP_HOST (required)
      - SFTP_USER (required)
      - Either SFTP_PASSWORD or SFTP_PRIVATE_KEY (PEM contents)
    Optional:
      - SFTP_PORT (default 22)
      - SFTP_REMOTE_PATH (default '/')
    """
    logging.info(f"Python blob event trigger function processed blob. Name: {myblob.name} Size: {myblob.length} bytes")

    # Read SFTP configuration from environment early so we can use it for diagnostics
    host = os.environ.get("SFTP_HOST")
    user = os.environ.get("SFTP_USER")
    port = int(os.environ.get("SFTP_PORT", "22"))
    password = os.environ.get("SFTP_PASSWORD")
    private_key_str = os.environ.get("SFTP_PRIVATE_KEY")
    remote_base = os.environ.get("SFTP_REMOTE_PATH", "/")

    # Determine outgoing public IP via an HTTP service (ifconfig.me) as a best-effort
    try:
        # Import here so requests is optional unless this path runs
        import requests
        # ifconfig.me responds with plain text IP. Use a short timeout and a User-Agent.
        resp = requests.get("https://ifconfig.me", timeout=3, headers={"User-Agent": "curl/7.54.0"})
        if resp.status_code == 200:
            outgoing_ip = resp.text.strip()
            logging.info(f"Outgoing public IP address: {outgoing_ip}")
        else:
            logging.warning(f"Could not determine outgoing IP address: HTTP {resp.status_code}")
    except Exception as e:
        logging.warning(f"Could not determine outgoing IP address via HTTP: {e}")
    if not host or not user or (not password and not private_key_str):
        logging.error("Missing SFTP configuration. Require SFTP_HOST, SFTP_USER and SFTP_PASSWORD or SFTP_PRIVATE_KEY.")
        return


    # Derive remote filename from blob name and add GUID for uniqueness
    base_filename = os.path.basename(myblob.name) or "upload.bin"
    name_parts = os.path.splitext(base_filename)
    unique_filename = f"{name_parts[0]}_{uuid.uuid4()}{name_parts[1]}"
    
    # Ensure remote path uses forward slashes
    remote_path = os.path.join(remote_base, unique_filename).replace("\\", "/")

    transport = None
    sftp = None
    try:
        logging.info(f"Connecting to SFTP {host}:{port} as {user}")
        transport = paramiko.Transport((host, port))

        if private_key_str:
            # Load a private key from PEM contents. Support RSA or Ed25519 if available.
            key_file = io.StringIO(private_key_str)
            pkey = None
            load_error = None
            try:
                pkey = paramiko.RSAKey.from_private_key(key_file)
            except Exception as e:
                load_error = e
                try:
                    key_file.seek(0)
                    pkey = paramiko.Ed25519Key.from_private_key(key_file)
                except Exception as e2:
                    logging.exception("Failed to load private key from SFTP_PRIVATE_KEY")
                    raise load_error
            transport.connect(username=user, pkey=pkey)
        else:
            transport.connect(username=user, password=password)

        sftp = paramiko.SFTPClient.from_transport(transport)

        # Ensure stream is at start
        try:
            myblob.seek(0)
        except Exception:
            pass

        logging.info(f"Uploading blob to SFTP {remote_path}")
        # Stream the blob to remote using putfo (file-like object)
        sftp.putfo(myblob, remote_path)
        logging.info(f"Upload succeeded: {remote_path}")

    except SSHException:
        logging.exception("SSH / SFTP error during upload")
        raise
    except Exception:
        logging.exception("Unexpected error uploading blob to SFTP")
        raise
    finally:
        if sftp:
            try:
                sftp.close()
            except Exception:
                pass
        if transport:
            try:
                transport.close()
            except Exception:
                pass
# This example uses SDK types to directly access the underlying BlobClient object provided by the Blob storage trigger.
# To use, uncomment the section below and add azurefunctions-extensions-bindings-blob to your requirements.txt file
# Ref: aka.ms/functions-sdk-blob-python
#
# import azurefunctions.extensions.bindings.blob as blob
# @app.blob_trigger(arg_name="client", path="mycontainer",
#                   connection="fdc3b0_STORAGE")
# def blob_trigger(client: blob.BlobClient):
#     logging.info(
#         f"Python blob trigger function processed blob \n"
#         f"Properties: {client.get_blob_properties()}\n"
#         f"Blob content head: {client.download_blob().read(size=1)}"
#     )


@app.route(route="http_trigger", auth_level=func.AuthLevel.ANONYMOUS)
def http_trigger(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('Python HTTP trigger function processed a request.')

    name = req.params.get('name')
    if not name:
        try:
            req_body = req.get_json()
        except ValueError:
            pass
        else:
            name = req_body.get('name')

    if name:
        return func.HttpResponse(f"Hello, {name}. This HTTP triggered function executed successfully.")
    else:
        return func.HttpResponse(
             "This HTTP triggered function executed successfully. Pass a name in the query string or in the request body for a personalized response.",
             status_code=200
        )
    


@app.route(route="http_upload", auth_level=func.AuthLevel.ANONYMOUS)
def http_upload(req: func.HttpRequest) -> func.HttpResponse:
    """
    HTTP endpoint that creates a small in-memory file with a unique filename
    and uploads it to the configured SFTP server. No payload required.
    Logs outgoing public IP address (best-effort).
    """
    logging.info("HTTP-triggered SFTP upload invoked")

    # Read SFTP configuration
    host = os.environ.get("SFTP_HOST")
    user = os.environ.get("SFTP_USER")
    port = int(os.environ.get("SFTP_PORT", "22"))
    password = os.environ.get("SFTP_PASSWORD")
    private_key_str = os.environ.get("SFTP_PRIVATE_KEY")
    remote_base = os.environ.get("SFTP_REMOTE_PATH", "/")

    # Determine outgoing public IP via ifconfig.me (best-effort)
    try:
        import requests
        resp = requests.get("https://ifconfig.me", timeout=3, headers={"User-Agent": "curl/7.54.0"})
        if resp.status_code == 200:
            outgoing_ip = resp.text.strip()
            logging.info(f"Outgoing public IP address: {outgoing_ip}")
        else:
            logging.warning(f"Could not determine outgoing IP address: HTTP {resp.status_code}")
    except Exception as e:
        logging.warning(f"Could not determine outgoing IP address via HTTP: {e}")

    if not host or not user or (not password and not private_key_str):
        msg = "Missing SFTP configuration. Require SFTP_HOST, SFTP_USER and SFTP_PASSWORD or SFTP_PRIVATE_KEY."
        logging.error(msg)
        return func.HttpResponse(msg, status_code=500)

    # Build a simple unique filename (same pattern as blob trigger)
    base_filename = "http_upload.txt"
    name_parts = os.path.splitext(base_filename)
    unique_filename = f"{name_parts[0]}_{uuid.uuid4()}{name_parts[1]}"
    remote_path = os.path.join(remote_base, unique_filename).replace("\\", "/")

    # Create a small bytes payload to upload
    try:
        from datetime import datetime
        content = f"HTTP trigger generated file: {unique_filename}\nTimestamp: {datetime.utcnow().isoformat()}Z\n".encode("utf-8")
        stream = io.BytesIO(content)
    except Exception as e:
        logging.exception("Failed to create in-memory payload")
        return func.HttpResponse(f"Failed to prepare payload: {e}", status_code=500)

    transport = None
    sftp = None
    try:
        logging.info(f"Connecting to SFTP {host}:{port} as {user}")
        transport = paramiko.Transport((host, port))

        if private_key_str:
            key_file = io.StringIO(private_key_str)
            pkey = None
            load_error = None
            try:
                pkey = paramiko.RSAKey.from_private_key(key_file)
            except Exception as e:
                load_error = e
                try:
                    key_file.seek(0)
                    pkey = paramiko.Ed25519Key.from_private_key(key_file)
                except Exception as e2:
                    logging.exception("Failed to load private key from SFTP_PRIVATE_KEY")
                    raise load_error
            transport.connect(username=user, pkey=pkey)
        else:
            transport.connect(username=user, password=password)

        sftp = paramiko.SFTPClient.from_transport(transport)

        # Ensure stream positioned at start
        try:
            stream.seek(0)
        except Exception:
            pass

        logging.info(f"Uploading HTTP-generated payload to SFTP {remote_path}")
        sftp.putfo(stream, remote_path)
        logging.info(f"HTTP upload succeeded: {remote_path}")

        return func.HttpResponse(f"Uploaded: {remote_path}", status_code=200)

    except Exception:
        logging.exception("Unexpected error during HTTP-triggered SFTP upload")
        return func.HttpResponse("Upload failed; see logs for details.", status_code=500)
    finally:
        if sftp:
            try:
                sftp.close()
            except Exception:
                pass
        if transport:
            try:
                transport.close()
            except Exception:
                pass