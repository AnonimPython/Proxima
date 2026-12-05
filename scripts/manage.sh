#!/usr/bin/env bash
# Simple file and service manager for an installed Proxima instance.
# Lets a non-technical user view and edit .env, read project files, see logs, restart, and check status.
#
# Простой менеджер файлов и сервиса для установленной Proxima.
# Позволяет без терминальной магии смотреть и менять .env, читать файлы, смотреть логи, перезапускать бота и проверять статус.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_DIR"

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

pause() {
  printf '\n'
  read -r -p 'Нажмите Enter, чтобы вернуться в меню...' _ || true
}

if [ "$(id -u)" -eq 0 ]; then
  SUDO=""
else
  SUDO="sudo"
fi

as_root() {
  if [ -n "$SUDO" ]; then
    "$SUDO" "$@"
  else
    "$@"
  fi
}

DOCKER_CMD="docker"
if [ "$(id -u)" -ne 0 ] && command -v docker >/dev/null 2>&1 && ! docker info >/dev/null 2>&1; then
  DOCKER_CMD="sudo docker"
fi

has_docker_install() {
  command -v docker >/dev/null 2>&1 && [ -f docker-compose.yml ] && $DOCKER_CMD compose ps >/dev/null 2>&1
}

has_systemd_install() {
  command -v systemctl >/dev/null 2>&1 && as_root systemctl cat proxima.service >/dev/null 2>&1
}

choose_editor() {
  if [ -n "${EDITOR:-}" ] && command -v "$EDITOR" >/dev/null 2>&1; then
    printf '%s' "$EDITOR"
    return
  fi
  if command -v nano >/dev/null 2>&1; then
    printf 'nano'
    return
  fi
  if command -v vim >/dev/null 2>&1; then
    printf 'vim'
    return
  fi
  if command -v vi >/dev/null 2>&1; then
    printf 'vi'
    return
  fi
  fail "No text editor found. Install nano: sudo apt install nano"
}

safe_file_path() {
  local input="$1"
  local full

  [ -n "$input" ] || fail "File path cannot be empty."
  case "$input" in
    /*) full="$input" ;;
    *) full="$REPO_DIR/$input" ;;
  esac

  if command -v realpath >/dev/null 2>&1; then
    full="$(realpath -m -- "$full")"
  fi

  case "$full" in
    "$REPO_DIR"/*)
      printf '%s' "$full"
      ;;
    *)
      fail "Use a file path inside the project: $REPO_DIR"
      ;;
  esac
}

show_env() {
  [ -f .env ] || fail ".env not found. Run the installer first."
  printf '\n%s--- %s/.env ---%s\n\n' "$C_BLUE" "$REPO_DIR" "$C_RESET"
  cat .env
  printf '\n'
  ok "This is the real settings file. Change values with menu item 2."
}

edit_env() {
  [ -f .env ] || fail ".env not found. Run the installer first."
  local editor
  editor="$(choose_editor)"
  info "Opening .env in ${editor}."
  "$editor" .env
  ok ".env saved."
  info "Restart the bot with menu item 7 so new values are used."
}

show_files() {
  printf '\n%s--- files in %s ---%s\n\n' "$C_BLUE" "$REPO_DIR" "$C_RESET"
  find . -maxdepth 2 \
    \( -path './.git' -o -path './.venv' -o -path './__pycache__' -o -path '*/__pycache__' \) -prune \
    -o -print | sort
  printf '\n'
  ok "Use menu items 4 and 5 to read or edit a file."
}

view_file() {
  local path
  printf '\n'
  read -r -p 'Путь к файлу, например .env или app/config.py: ' path
  path="$(safe_file_path "$path")"
  [ -f "$path" ] || fail "File not found: $path"

  if command -v less >/dev/null 2>&1; then
    less -R "$path"
  else
    cat "$path"
  fi
}

edit_file() {
  local path
  local editor
  printf '\n'
  read -r -p 'Путь к файлу, например .env или app/config.py: ' path
  path="$(safe_file_path "$path")"
  [ -f "$path" ] || fail "File not found: $path"
  editor="$(choose_editor)"
  info "Opening ${path} in ${editor}."
  "$editor" "$path"
  ok "File saved: $path"
}

show_logs() {
  if has_docker_install; then
    $DOCKER_CMD compose logs --tail=100 bot
    return
  fi
  if has_systemd_install; then
    as_root journalctl -u proxima -n 100 --no-pager
    return
  fi
  fail "No Docker or systemd installation found."
}

restart_bot() {
  if has_docker_install; then
    $DOCKER_CMD compose restart bot
    ok "Docker bot restarted."
    return
  fi
  if has_systemd_install; then
    as_root systemctl restart proxima.service
    ok "systemd service proxima restarted."
    return
  fi
  fail "No Docker or systemd installation found."
}

show_status() {
  if has_docker_install; then
    $DOCKER_CMD compose ps
    return
  fi
  if has_systemd_install; then
    as_root systemctl status proxima.service --no-pager || true
    return
  fi
  warn "No Docker or systemd installation found."
}

show_menu() {
  printf '\n%sProxima: файлы и управление%s\n' "$C_BLUE" "$C_RESET"
  printf '%sПапка проекта: %s%s\n\n' "$C_DIM" "$REPO_DIR" "$C_RESET"
  printf '  1) Показать настройки (.env)\n'
  printf '  2) Изменить настройки (.env)\n'
  printf '  3) Показать файлы проекта\n'
  printf '  4) Прочитать файл\n'
  printf '  5) Изменить файл\n'
  printf '  6) Показать последние логи\n'
  printf '  7) Перезапустить бота\n'
  printf '  8) Показать статус\n'
  printf '  0) Выход\n'
}

while true; do
  show_menu
  read -r -p 'Выберите пункт: ' choice || break

  case "$choice" in
    1)
      show_env
      pause
      ;;
    2)
      edit_env
      pause
      ;;
    3)
      show_files
      pause
      ;;
    4)
      view_file
      pause
      ;;
    5)
      edit_file
      pause
      ;;
    6)
      show_logs
      pause
      ;;
    7)
      restart_bot
      pause
      ;;
    8)
      show_status
      pause
      ;;
    0|q|Q|exit)
      printf '\n'
      break
      ;;
    *)
      warn "Нет такого пункта: $choice"
      pause
      ;;
  esac
done
