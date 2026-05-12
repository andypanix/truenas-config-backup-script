import os
import subprocess
import requests
import schedule
import time
import logging
import argparse
import sys
from datetime import datetime
from urllib.parse import urlparse
from dotenv import load_dotenv
from truenas_api_client import Client

# Error categories for clearer diagnostics and alerting.
ERR_CONFIG = "configuration"
ERR_COMPAT = "server-compatibility"
ERR_AUTH = "authentication"
ERR_TRANSPORT = "transport"
ERR_DOWNLOAD = "download"
ERR_IO = "io"

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)

# Load environment variables from .env file
load_dotenv()

# USER CONFIGURABLE VARIABLES
server_url = os.environ.get("SERVER_URL")
api_key = os.environ.get("API_KEY")
api_username = os.environ.get("API_USERNAME")
sec_seed = os.environ.get("SEC_SEED", "true")
backuploc = os.environ.get("BACKUPLOC")
max_nr_of_files = int(os.environ.get("MAXNR_OF_FILES", 10))
scheduled_time = os.environ.get("SCHEDULED_TIME")  # Time to run the job
truenas_ws_uri = os.environ.get("TRUENAS_WS_URI")
truenas_verify_ssl = os.environ.get("TRUENAS_VERIFY_SSL", "true").lower() == "true"
truenas_api_timeout = int(os.environ.get("TRUENAS_API_TIMEOUT", "60"))
truenas_download_timeout = int(os.environ.get("TRUENAS_DOWNLOAD_TIMEOUT", "120"))

# Notification variables
uptime_kuma_url = os.environ.get("UPTIME_KUMA_URL")
telegram_bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
telegram_chat_id = os.environ.get("TELEGRAM_CHAT_ID")

# Set directory for backups
backup_main_dir = backuploc if backuploc else "/app/truenas-backup"
os.makedirs(backup_main_dir, exist_ok=True)


class BackupRuntimeError(Exception):
    def __init__(self, category, message):
        super().__init__(message)
        self.category = category


def resolve_ws_uri(base_url, explicit_ws_uri):
    if explicit_ws_uri:
        parsed = urlparse(explicit_ws_uri)
        if parsed.scheme not in ("ws", "wss"):
            raise BackupRuntimeError(
                ERR_CONFIG,
                f"TRUENAS_WS_URI has invalid scheme '{parsed.scheme}'. Use ws:// or wss://",
            )
        if not parsed.path or parsed.path == "/":
            return f"{parsed.scheme}://{parsed.netloc}/api/current"
        return explicit_ws_uri

    parsed = urlparse(base_url or "")
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise BackupRuntimeError(
            ERR_CONFIG,
            "SERVER_URL is missing or invalid. Expected http(s)://host",
        )
    ws_scheme = "wss" if parsed.scheme == "https" else "ws"
    return f"{ws_scheme}://{parsed.netloc}/api/current"


def build_download_url(base_url, download_path):
    parsed = urlparse(base_url or "")
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise BackupRuntimeError(ERR_CONFIG, "Cannot build download URL from SERVER_URL")
    if not download_path.startswith("/"):
        download_path = f"/{download_path}"
    return f"{parsed.scheme}://{parsed.netloc}{download_path}"


def categorize_client_error(message):
    normalized = (message or "").lower()
    if any(
        token in normalized
        for token in (
            "username is required",
            "missing required field",
            "server_url is required",
            "truenas_ws_uri",
        )
    ):
        return ERR_CONFIG
    if any(
        token in normalized
        for token in (
            "invalid api key",
            "authentication failed",
            "not authenticated",
            "login failed",
        )
    ):
        return ERR_AUTH
    if any(
        token in normalized
        for token in (
            "404",
            "method not found",
            "core.download",
            "config.save",
            "/api/current",
            "handshake status",
            "unsupported",
        )
    ):
        return ERR_COMPAT
    return ERR_TRANSPORT


def validate_backup_configuration():
    if not server_url:
        raise BackupRuntimeError(ERR_CONFIG, "SERVER_URL is required")
    if not api_key:
        raise BackupRuntimeError(ERR_CONFIG, "API_KEY is required")
    if truenas_api_timeout <= 0 or truenas_download_timeout <= 0:
        raise BackupRuntimeError(ERR_CONFIG, "Timeout values must be > 0")


def fetch_backup_stream_jsonrpc(file_name):
    validate_backup_configuration()
    ws_uri = resolve_ws_uri(server_url, truenas_ws_uri)
    logging.info(f"Resolved TrueNAS WebSocket endpoint: {ws_uri}")
    try:
        try:
            with Client(uri=ws_uri, verify_ssl=truenas_verify_ssl) as client:
                try:
                    login_with_api_key = getattr(client, "login_with_api_key", None)
                    if callable(login_with_api_key):
                        if not api_username:
                            raise BackupRuntimeError(
                                ERR_CONFIG,
                                "API_USERNAME is required for this client authentication flow",
                            )
                        login_with_api_key(api_username or "", api_key)
                    elif not client.call("auth.login_with_api_key", api_key):
                        raise ValueError("Invalid API key")
                except Exception as e:
                    if isinstance(e, BackupRuntimeError):
                        raise
                    category = categorize_client_error(str(e))
                    if category == ERR_TRANSPORT:
                        category = ERR_AUTH
                    raise BackupRuntimeError(category, f"API key authentication failed: {e}")

                options = {
                    "secretseed": sec_seed.lower() == "true",
                    "pool_keys": False,
                    "root_authorized_keys": False,
                }
                try:
                    download_info = client.call(
                        "core.download",
                        "config.save",
                        [options],
                        file_name,
                        True,
                        timeout=truenas_api_timeout,
                    )
                except Exception as e:
                    category = categorize_client_error(str(e))
                    raise BackupRuntimeError(category, f"core.download failed: {e}")

                if (
                    not isinstance(download_info, list)
                    or len(download_info) < 2
                    or not isinstance(download_info[1], str)
                ):
                    raise BackupRuntimeError(ERR_DOWNLOAD, "Invalid core.download response")

                download_url = build_download_url(server_url, download_info[1])
                response = requests.get(
                    download_url,
                    stream=True,
                    timeout=truenas_download_timeout,
                    verify=truenas_verify_ssl,
                )
                response.raise_for_status()
                return response
        except requests.RequestException as e:
            raise BackupRuntimeError(ERR_DOWNLOAD, f"File download failed: {e}")
        except BackupRuntimeError:
            raise
        except Exception as e:
            category = categorize_client_error(str(e))
            raise BackupRuntimeError(category, f"JSON-RPC client error: {e}")
    except BackupRuntimeError:
        raise
    except Exception as e:
        category = categorize_client_error(str(e))
        raise BackupRuntimeError(category, f"JSON-RPC flow failed: {e}")


def send_telegram_alert(message):
    """Sends an alert to Telegram if configured."""
    if not telegram_bot_token or not telegram_chat_id:
        return

    try:
        url = f"https://api.telegram.org/bot{telegram_bot_token}/sendMessage"
        payload = {
            "chat_id": telegram_chat_id,
            "text": f"🚨 TrueNAS Backup Error\n\n{message}",
        }
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        logging.info("Telegram alert sent successfully.")
    except Exception as e:
        logging.error(f"Failed to send Telegram alert: {e}")


def uptime_kuma_ping():
    """Pings Uptime Kuma if configured."""
    if not uptime_kuma_url:
        return

    try:
        response = requests.get(uptime_kuma_url, timeout=10)
        response.raise_for_status()
        logging.info("Successfully pinged Uptime Kuma.")
    except Exception as e:
        logging.error(f"Failed to ping Uptime Kuma: {e}")


def backup():
    logging.info("Starting backup process...")
    try:
        # Use appropriate extension if we are exporting the secret seed
        file_ext = "tar" if sec_seed.lower() == "true" else "db"

        # Generate file name
        file_name = f"{subprocess.check_output('hostname').decode().strip()}-TrueNAS-{datetime.now().strftime('%Y%m%d%H%M%S')}.{file_ext}"

        logging.info("Requesting backup from TrueNAS JSON-RPC API...")
        response = fetch_backup_stream_jsonrpc(file_name)

        logging.info(f"Saving backup to {file_name}...")
        try:
            with open(os.path.join(backup_main_dir, file_name), "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
        except OSError as e:
            raise BackupRuntimeError(ERR_IO, f"Cannot write backup file: {e}")

        # The next section checks for and deletes old backups
        if max_nr_of_files != 0:
            file_list = [
                f
                for f in os.listdir(backup_main_dir)
                if os.path.isfile(os.path.join(backup_main_dir, f))
            ]
            nr_of_files = len(file_list)

            if max_nr_of_files < nr_of_files:
                n_files_to_remove = nr_of_files - max_nr_of_files
                file_list.sort(
                    key=lambda f: os.path.getctime(os.path.join(backup_main_dir, f))
                )

                for i in range(n_files_to_remove):
                    file_to_remove = file_list[i]
                    file_path = os.path.join(backup_main_dir, file_to_remove)
                    os.remove(file_path)
                    logging.info(f"Removed old backup: {file_to_remove}")

        logging.info("Backup completed successfully.")
        uptime_kuma_ping()
        return True

    except BackupRuntimeError as e:
        error_msg = f"Backup failed [{e.category}]: {str(e)}"
        logging.error(error_msg)
        send_telegram_alert(error_msg)
        return False
    except Exception as e:
        error_msg = f"Backup failed [unknown]: {str(e)}"
        logging.error(error_msg)
        send_telegram_alert(error_msg)
        return False


# Parse command line arguments
parser = argparse.ArgumentParser(description="TrueNAS Config Backup Script")
parser.add_argument(
    "--now", action="store_true", help="Run backup immediately and exit"
)
args = parser.parse_args()

if args.now:
    logging.info("Running manual one-shot backup (--now flag provided)...")
    success = backup()
    if success:
        logging.info("Manual backup finished successfully. Exiting.")
        sys.exit(0)
    else:
        logging.error("Manual backup failed. Exiting with error code 1.")
        sys.exit(1)

# Schedule the backup function
if scheduled_time:
    schedule.every().day.at(scheduled_time).do(backup)
    logging.info(f"Backup scheduled daily at {scheduled_time}")
else:
    logging.error(
        "SCHEDULED_TIME environment variable is not set. Backup will not run."
    )
    sys.exit(1)

# Print message before starting the backup
print("Starting backup service in background mode...")

# Keep the script running
while True:
    schedule.run_pending()
    time.sleep(1)
