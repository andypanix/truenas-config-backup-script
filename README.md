This script is designed to automate the process of creating backups of your TrueNAS configuration and deleting old backups once a specified limit is reached. The script uses environment variables to configure various settings, such as the server URL, API key, backup location, and the maximum number of backup files to keep. Here's a simple explanation of the main components of the script:

## Setup Instructions

1. Copy the provided `.env.template` file to `.env`:
   ```bash
   cp .env.template .env
   ```
2. Open the `.env` file and populate it with your specific values (TrueNAS URL, API Key, path, etc.).
3. Build and start the container using Docker Compose:
   ```bash
   docker compose up -d --build
   ```

### TrueNAS Version Requirement

This project now uses the supported JSON-RPC 2.0 over WebSocket API (`/api/current`).
Use TrueNAS 25.04 or newer.

### Transport Configuration

The script supports explicit API transport settings via environment variables:

- `API_USERNAME`: Username associated with the API key (required when the active client/server auth flow uses username-aware API key authentication)
- `TRUENAS_WS_URI`: Optional explicit WebSocket URI (`ws(s)://host/api/current`)
- `TRUENAS_VERIFY_SSL`: TLS certificate verification for TrueNAS API (`true`/`false`)
- `TRUENAS_API_TIMEOUT`: Timeout (seconds) for WebSocket API calls
- `TRUENAS_DOWNLOAD_TIMEOUT`: Timeout (seconds) for backup file download

## Security Considerations (API Key)

⚠️ **IMPORTANT:** In TrueNAS CORE (and older versions of SCALE), downloading the system configuration with the `secretseed` requires administrative privileges. This means the API Key you provide in the `.env` file usually has **root-level access** to your NAS.

To protect your system, strongly adhere to these best practices:
1. **Protect your `.env` file:** Never commit your `.env` file to version control (it is ignored by default via `.gitignore`). Ensure the file permissions on your Docker host are restrictive (e.g., `chmod 600 .env`).
2. **Restrict Network Access:** Ensure your TrueNAS management interface (ports 80/443) is not exposed to the public internet.
3. **IP Firewalling (Recommended):** Since the API Key has root privileges, configure a firewall rule on your TrueNAS network settings to reject API calls unless they originate from the specific IP address of the machine running this Docker container.

## How It Works

Import required libraries: The script imports various libraries needed for its functionality, such as os, subprocess, requests, schedule, time, logging, datetime, and dotenv.
Load environment variables: The script uses the dotenv library to load environment variables from the `.env` file, which contains user-configurable variables like the server URL, API key, secret seed, backup location, maximum number of backup files, and scheduled time for the backup.

Create the backup directory: The script creates a directory for storing backup files using the os.makedirs() function.

Define the backup function: The backup() function is responsible for creating a new backup of the TrueNAS configuration and deleting old backups if the maximum number of backup files is reached. The function does the following:
Generates a file name for the backup based on the hostname and the current date and time.
Authenticates to TrueNAS over JSON-RPC WebSocket and requests `core.download` for `config.save`.
Downloads the generated backup stream from the provided temporary download URL.
Writes the configuration data to a file in the backup directory.
Checks if there are more backup files than the maximum number allowed and deletes the oldest backup files until the limit is reached.

### Optional DR Notifications
The script optionally supports Disaster Recovery (DR) level notifications:
1. **Passive Monitoring (Uptime Kuma):** You can set `UPTIME_KUMA_URL` to a Push monitor URL. The script will ping this URL *only* when a backup succeeds. If Uptime Kuma doesn't receive this ping within your scheduled timeframe (e.g. 24h), it can trigger its own alerts.
2. **Active Error Alerting (Telegram):** If you configure `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`, the script will send a direct message to that Telegram chat if any error occurs during the backup process (network issue, API error, disk write permission, etc.).

### Manual / Instant Backup
By default, the script runs as a background daemon, waiting for the `SCHEDULED_TIME`. If you want to force an immediate backup (e.g., to test credentials or before performing a system upgrade), you can run the script with the `--now` flag.

If the container is already running:
```bash
docker exec -it truenas-backup-config python truenas-backup.py --now
```

If the container is not running (creates a temporary container that deletes itself after execution):
```bash
docker compose run --rm truenas-backup-config python truenas-backup.py --now
```

Schedule the backup function: The script uses the schedule library to schedule the backup() function to run at the specified time every day.
Keep the script running: The script continuously runs the scheduled tasks using a while loop, which checks for pending tasks and sleeps for one second between checks.
The script is designed to run indefinitely, creating new backups and deleting old ones according to the specified schedule and maximum number of backup files allowed.