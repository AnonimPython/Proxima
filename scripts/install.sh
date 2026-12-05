#!/usr/bin/env bash
# Proxima one-command installer for Ubuntu and Debian servers.
# Default mode uses Docker Compose. Native mode installs system PostgreSQL and systemd.
#
# Установщик Proxima для серверов Ubuntu и Debian одной командой.
# Режим по умолчанию использует Docker Compose. Нативный режим ставит PostgreSQL и systemd.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_DIR"

MODE=""
SETTINGS_SOURCE=""
TOTAL_STEPS=0
STEP=0

if [ -t 1 ]; then
  C_RESET=$'\033[0m'
  C_BLUE=$'\033[1;34m'
  C_GREEN=$'\033[1;32m'
  C_YELLOW=$'\033[1;33m'
  C_RED=$'\033[1;31m'
  C_DIM=$'\033[2m'
else
  C_RESET=""
  C_BLUE=""
  C_GREEN=""
  C_YELLOW=""
  C_RED=""
  C_DIM=""
fi

usage() {
  cat <<'EOF'
Usage: bash scripts/install.sh [--docker|--native]

Supported systems: Ubuntu and Debian.

  --docker   Install with Docker Compose. PostgreSQL runs in a container.
  --native   Install system PostgreSQL, create the database, and run the bot with systemd.

Without a flag the installer asks which method to use. In non-interactive mode it uses Docker.
EOF
}

step() {
  STEP=$((STEP + 1))
  printf '\n%s[%d/%d]%s %s\n' "$C_BLUE" "$STEP" "$TOTAL_STEPS" "$C_RESET" "$1"
}

info() {
  printf '  %s\n' "$1"
}

ok() {
  printf '  %s[ok]%s %s\n' "$C_GREEN" "$C_RESET" "$1"
}

warn() {
  printf '  %s[warn]%s %s\n' "$C_YELLOW" "$C_RESET" "$1"
}

fail() {
  printf '\n%s[error]%s %s\n' "$C_RED" "$C_RESET" "$1" >&2
  exit 1
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --docker)
      MODE="docker"
      ;;
    --native)
      MODE="native"
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      fail "Unknown option: $1. Use --help."
      ;;
  esac
  shift
done

if [ "$(id -u)" -eq 0 ]; then
  SUDO=""
  RUN_USER="${SUDO_USER:-root}"
else
  if ! command -v sudo >/dev/null 2>&1; then
    fail "sudo is required. Install sudo or run this script as root."
  fi
  SUDO="sudo"
  RUN_USER="$(id -un)"
fi

RUN_GROUP="$(id -gn "$RUN_USER" 2>/dev/null || printf '%s' "$RUN_USER")"

as_root() {
  if [ -n "$SUDO" ]; then
    "$SUDO" "$@"
  else
    "$@"
  fi
}

as_postgres() {
  if [ -n "$SUDO" ]; then
    "$SUDO" -u postgres "$@"
  else
    runuser -u postgres -- "$@"
  fi
}

as_app() {
  if [ "$(id -u)" -eq 0 ] && [ "$RUN_USER" != "root" ]; then
    runuser -u "$RUN_USER" -- "$@"
  else
    "$@"
  fi
}

read_os() {
  if [ ! -r /etc/os-release ]; then
    fail "Cannot read /etc/os-release. This installer supports Ubuntu and Debian only."
  fi
  # shellcheck disable=SC1091
  . /etc/os-release
  OS_ID="${ID:-unknown}"

  case "$OS_ID" in
    ubuntu|debian)
      ;;
    *)
      fail "This installer supports Ubuntu and Debian only. On another distribution, follow the manual Docker Compose instructions."
      ;;
  esac
}

choose_mode() {
  if [ -n "$MODE" ]; then
    return
  fi

  if [ ! -t 0 ]; then
    MODE="docker"
    return
  fi

  printf 'Choose installation method:\n'
  printf '  1) Docker Compose (recommended)\n'
  printf '  2) Native Linux with system PostgreSQL\n'

  local choice=""
  read -r -p 'Enter 1 or 2 [1]: ' choice
  case "${choice:-1}" in
    1) MODE="docker" ;;
    2) MODE="native" ;;
    *) fail "Invalid choice: $choice" ;;
  esac
}

set_env() {
  local key="$1"
  local value="$2"
  local escaped="$value"
  local line

  escaped="${escaped//\\/\\\\}"
  escaped="${escaped//\"/\\\"}"
  line="${key}=\"${escaped}\""

  if grep -q "^${key}=" .env; then
    awk -v k="$key" -v line="$line" '
      BEGIN { FS = "=" }
      $1 == k { print line; next }
      { print }
    ' .env > .env.tmp
    mv .env.tmp .env
  else
    printf '%s\n' "$line" >> .env
  fi
}

get_env() {
  local key="$1"
  local value

  value="$(grep "^${key}=" .env 2>/dev/null | tail -n 1 | cut -d= -f2- || true)"
  case "$value" in
    \"*\") value="${value#\"}"; value="${value%\"}" ;;
    \'*\") value="${value#\'}"; value="${value%\'}" ;;
  esac
  printf '%s' "$value"
}

remove_env() {
  local key="$1"

  if grep -q "^${key}=" .env 2>/dev/null; then
    awk -v k="$key" 'BEGIN { FS = "=" } $1 != k { print }' .env > .env.tmp
    mv .env.tmp .env
  fi
}

ensure_env_file() {
  if [ ! -f .env ]; then
    [ -f .env.example ] || fail ".env.example is missing."
    umask 077
    cp .env.example .env
    ok "Created .env from .env.example."
  fi

  chmod 600 .env 2>/dev/null || true
  if [ "$(id -u)" -eq 0 ] && [ "$RUN_USER" != "root" ]; then
    chown "$RUN_USER":"$RUN_GROUP" .env 2>/dev/null || true
  fi
}

prompt_env() {
  local key="$1"
  local label="$2"
  local placeholder="$3"
  local current
  local value=""

  current="$(get_env "$key")"

  if [ ! -t 0 ]; then
    if [ -n "$current" ] && [ "$current" != "$placeholder" ]; then
      return
    fi
    fail "Set ${key} in .env before running this script without an interactive terminal."
  fi

  if [ -n "$current" ] && [ "$current" != "$placeholder" ]; then
    read -r -p "${label} [${current}]: " value
  else
    read -r -p "${label}: " value
  fi

  if [ -z "$value" ]; then
    if [ -n "$current" ] && [ "$current" != "$placeholder" ]; then
      return
    fi
    fail "${key} cannot be empty."
  fi

  set_env "$key" "$value"
}

validate_credentials() {
  local token
  local admin_id

  token="$(get_env TELEGRAM_TOKEN)"
  admin_id="$(get_env ADMIN_TELEGRAM_ID)"

  [ -n "$token" ] && [ "$token" != "your_bot_token_here" ] || return 1
  case "$token" in
    *:*) ;;
    *) return 1 ;;
  esac

  [ -n "$admin_id" ] && [ "$admin_id" != "123456789" ] || return 1
  case "$admin_id" in
    ''|*[!0-9]*) return 1 ;;
  esac

  return 0
}

show_saved_credentials() {
  ok "Check the saved values:"
  info "TELEGRAM_TOKEN=$(get_env TELEGRAM_TOKEN)"
  info "ADMIN_TELEGRAM_ID=$(get_env ADMIN_TELEGRAM_ID)"
  info "If something is wrong, edit .env and restart the bot."
}

choose_settings_source() {
  if [ -n "$SETTINGS_SOURCE" ]; then
    return
  fi

  if [ ! -t 0 ]; then
    SETTINGS_SOURCE="terminal"
    return
  fi

  printf '\nHow will you fill the Telegram token and admin ID?\n'
  printf '  1) I have a hosting panel or file manager and will edit .env there.\n'
  printf '  2) No panel. Ask me here in SSH and write the values for me.\n'

  local choice=""
  read -r -p 'Enter 1 or 2 [2]: ' choice
  case "${choice:-2}" in
    1) SETTINGS_SOURCE="panel" ;;
    2) SETTINGS_SOURCE="terminal" ;;
    *) fail "Invalid choice: $choice" ;;
  esac
}

prompt_credentials() {
  prompt_env TELEGRAM_TOKEN "Telegram bot token" "your_bot_token_here"
  prompt_env ADMIN_TELEGRAM_ID "Admin Telegram ID" "123456789"

  if ! validate_credentials; then
    fail "TELEGRAM_TOKEN must look like 123456789:AA... and ADMIN_TELEGRAM_ID must contain digits only."
  fi

  show_saved_credentials
}

prepare_credentials() {
  choose_settings_source

  if [ "$SETTINGS_SOURCE" = "panel" ]; then
    printf '\n%sPanel mode selected%s\n' "$C_BLUE" "$C_RESET"
    info "Open the file manager in your hosting panel."
    info "Edit this file: ${REPO_DIR}/.env"
    info "Set TELEGRAM_TOKEN and ADMIN_TELEGRAM_ID."
    info "Do not change the POSTGRES_* values that the installer already prepared."
    info "Save the file, then return to this SSH window."
    printf '\n'

    while true; do
      read -r -p 'Press Enter after saving .env in the panel...' _ || fail "Installation cancelled."
      if validate_credentials; then
        break
      fi
      warn "TELEGRAM_TOKEN or ADMIN_TELEGRAM_ID is still empty, a placeholder, or invalid."
      warn "Token example: 123456789:AAH...; admin ID example: 123456789."
      info "Fix the values in ${REPO_DIR}/.env via the panel, then press Enter again."
    done

    ok "Telegram credentials found in .env."
    show_saved_credentials
    return
  fi

  prompt_credentials
}

generate_password() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 24
  else
    od -An -N24 -tx1 /dev/urandom | tr -d ' \n'
  fi
}

load_db_settings() {
  DB_USER="$(get_env POSTGRES_USER)"
  DB_NAME="$(get_env POSTGRES_DB)"
  DB_PASSWORD="$(get_env POSTGRES_PASSWORD)"

  [ -n "$DB_USER" ] || DB_USER="proxima"
  [ -n "$DB_NAME" ] || DB_NAME="proxima_db"

  if [ -z "$DB_PASSWORD" ] || [ "$DB_PASSWORD" = "change_me" ]; then
    DB_PASSWORD="$(generate_password)"
    ok "Generated a PostgreSQL password."
  fi

  case "$DB_USER" in
    ''|*[!A-Za-z0-9_]*)
      fail "POSTGRES_USER must contain only letters, digits, and underscores."
      ;;
  esac
  case "$DB_NAME" in
    ''|*[!A-Za-z0-9_]*)
      fail "POSTGRES_DB must contain only letters, digits, and underscores."
      ;;
  esac
}

install_docker() {
  read_os

  if command -v docker >/dev/null 2>&1 && as_root docker compose version >/dev/null 2>&1; then
    ok "Docker and Docker Compose are already installed."
    return
  fi

  info "Installing Docker for ${PRETTY_NAME:-$OS_ID}."

  as_root apt-get update
  as_root apt-get install -y ca-certificates curl
  curl -fsSL https://get.docker.com | as_root sh

  as_root systemctl enable --now docker

  if [ -n "$SUDO" ]; then
    as_root usermod -aG docker "$RUN_USER" >/dev/null 2>&1 || true
  fi

  ok "Docker installed and started."
}

prepare_docker_env() {
  ensure_env_file
  load_db_settings

  set_env POSTGRES_USER "$DB_USER"
  set_env POSTGRES_PASSWORD "$DB_PASSWORD"
  set_env POSTGRES_DB "$DB_NAME"
  set_env POSTGRES_HOST "postgres"
  set_env POSTGRES_PORT "5432"
  remove_env DATABASE_URL

  ok "Docker database settings saved to .env."
}

start_docker_services() {
  local docker_cmd
  if [ "$(id -u)" -eq 0 ] || docker info >/dev/null 2>&1; then
    docker_cmd="docker"
  else
    docker_cmd="sudo docker"
  fi

  if ! $docker_cmd compose version >/dev/null 2>&1; then
    fail "Docker Compose v2 is not available. Install the Compose plugin and rerun this script."
  fi

  mkdir -p photo_matches logs
  info "Building the bot image and starting PostgreSQL plus the bot."
  $docker_cmd compose up -d --build

  ok "Containers started."
  info "Container status:"
  $docker_cmd compose ps
  info "Show logs with: ${docker_cmd} compose logs -f bot"
}

install_native_packages() {
  read_os

  info "Installing Python, PostgreSQL, and system tools for ${PRETTY_NAME:-$OS_ID}."

  as_root apt-get update
  as_root apt-get install -y git curl openssl python3 python3-venv python3-pip postgresql postgresql-contrib

  ok "System packages installed."
}

detect_python() {
  local candidate version
  for candidate in python3.13 python3.12 python3.11 python3; do
    if ! command -v "$candidate" >/dev/null 2>&1; then
      continue
    fi
    version="$("$candidate" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
    if "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'; then
      PYTHON_BIN="$candidate"
      ok "Using Python ${version} (${PYTHON_BIN})."
      return
    fi
  done

  fail "Python 3.11+ is required. Use --docker or install a newer Python."
}

prepare_native_postgres() {
  info "Starting PostgreSQL."
  as_root systemctl enable --now postgresql

  local attempt
  for attempt in $(seq 1 30); do
    if as_postgres pg_isready -q; then
      PGPORT="$(as_postgres psql -tAc 'SHOW port;' | tr -d '[:space:]')"
      [ -n "$PGPORT" ] || PGPORT="5432"
      PGHOST="127.0.0.1"
      ok "PostgreSQL is ready on ${PGHOST}:${PGPORT}."
      return
    fi
    sleep 1
  done

  fail "PostgreSQL did not start. Check: sudo systemctl status postgresql"
}

create_native_database() {
  info "Creating or updating the PostgreSQL role and database."

  as_postgres psql -v ON_ERROR_STOP=1 \
    -v db_user="$DB_USER" \
    -v db_password="$DB_PASSWORD" <<'SQL'
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'db_user', :'db_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'db_user') \gexec
SELECT format('ALTER ROLE %I WITH LOGIN PASSWORD %L', :'db_user', :'db_password') \gexec
SQL

  as_postgres psql -v ON_ERROR_STOP=1 \
    -v db_name="$DB_NAME" \
    -v db_user="$DB_USER" <<'SQL'
SELECT format('CREATE DATABASE %I OWNER %I', :'db_name', :'db_user')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'db_name') \gexec
SELECT format('ALTER DATABASE %I OWNER TO %I', :'db_name', :'db_user') \gexec
SQL

  ok "Database ${DB_NAME} and role ${DB_USER} are ready."
}

prepare_native_env() {
  ensure_env_file
  set_env POSTGRES_USER "$DB_USER"
  set_env POSTGRES_PASSWORD "$DB_PASSWORD"
  set_env POSTGRES_DB "$DB_NAME"
  set_env POSTGRES_HOST "$PGHOST"
  set_env POSTGRES_PORT "$PGPORT"
  remove_env DATABASE_URL

  ok "Native database settings saved to .env."
}

install_python_dependencies() {
  info "Creating the virtual environment."
  if [ -d .venv ]; then
    as_root chown -R "$RUN_USER":"$RUN_GROUP" .venv 2>/dev/null || true
  fi

  as_app "$PYTHON_BIN" -m venv .venv
  as_app .venv/bin/python -m pip install --upgrade pip
  as_app .venv/bin/pip install -r requirements.txt

  ok "Python dependencies installed."
}

print_file_help() {
  local restart_hint="$1"

  printf '\n%sFiles, settings, and fixes%s\n' "$C_BLUE" "$C_RESET"
  info "Project folder: ${REPO_DIR}"
  info "Settings file:  ${REPO_DIR}/.env"
  info "Logs folder:    ${REPO_DIR}/logs"
  info "Match photos:   ${REPO_DIR}/photo_matches"

  if [ "$SETTINGS_SOURCE" = "panel" ]; then
    info "You chose a hosting panel: edit ${REPO_DIR}/.env in its file manager."
    info "If the token, admin ID, or password is wrong, fix .env in the panel."
    info "Then restart the bot with: ${restart_hint}"
    info "You can still use the SSH menu: bash scripts/manage.sh"
    return
  fi

  info "Open the menu with: bash scripts/manage.sh"
  info "Menu lets you view .env, edit .env, read files, edit files, show logs, restart, and show status."
  info "If the token, admin ID, or password is wrong:"
  info "  1. Run: bash scripts/manage.sh"
  info "  2. Choose item 2 to edit .env."
  info "  3. Choose item 7 to restart the bot."
  info "Direct edit without the menu: nano .env"
  info "After editing .env: ${restart_hint}"
}

install_systemd_service() {
  local unit_path="/etc/systemd/system/proxima.service"

  info "Writing ${unit_path}."
  as_root tee "$unit_path" >/dev/null <<EOF
[Unit]
Description=Proxima Telegram Bot
After=network-online.target postgresql.service
Wants=network-online.target

[Service]
Type=simple
User=${RUN_USER}
Group=${RUN_GROUP}
WorkingDirectory=${REPO_DIR}
EnvironmentFile=${REPO_DIR}/.env
ExecStart=${REPO_DIR}/.venv/bin/python -m app.main
Restart=always
RestartSec=5
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
EOF

  as_root systemctl daemon-reload
  as_root systemctl enable proxima.service >/dev/null 2>&1 || true
  as_root systemctl restart proxima.service

  ok "Service proxima.service started."
  info "Status: sudo systemctl status proxima"
  info "Logs:   sudo journalctl -u proxima -f"
}

run_docker_mode() {
  TOTAL_STEPS=6
  step "Checking the system"
  read_os
  ensure_env_file
  ok "Detected ${PRETTY_NAME:-$OS_ID}."
  info "PostgreSQL will run in a Docker container, so no system PostgreSQL is needed."

  step "Telegram settings"
  prepare_credentials

  step "Installing Docker"
  install_docker

  step "Preparing .env"
  prepare_docker_env

  step "Starting PostgreSQL and the bot"
  start_docker_services

  step "Finished"
  ok "Docker installation completed."
  print_file_help "docker compose restart bot"
}

run_native_mode() {
  TOTAL_STEPS=8
  step "Checking the system"
  read_os
  ensure_env_file
  ok "Detected ${PRETTY_NAME:-$OS_ID}."

  step "Telegram settings"
  prepare_credentials

  step "Installing system packages"
  install_native_packages

  step "Checking Python"
  detect_python

  step "Preparing PostgreSQL"
  prepare_native_postgres

  step "Creating the database"
  load_db_settings
  create_native_database

  step "Writing .env"
  prepare_native_env

  step "Installing Python dependencies and starting the service"
  install_python_dependencies
  install_systemd_service
  ok "Native installation completed."
  print_file_help "sudo systemctl restart proxima"
}

choose_mode

case "$MODE" in
  docker)
    run_docker_mode
    ;;
  native)
    run_native_mode
    ;;
  *)
    fail "Unknown installation mode: $MODE"
    ;;
esac
