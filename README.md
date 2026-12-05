# Proxima Telegram Bot

Telegram bot for a Standoff 2 community: registration, profiles, matchmaking, map bans, match-result screenshots, reports, clans, warnings, bans, broadcasts, roles, localization, and action logs.

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![Aiogram](https://img.shields.io/badge/Aiogram-3.x-green.svg)
![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

**Documentation:** [Project guide (English)](PROJECT_GUIDE_EN.md) | [Руководство по проекту (русский)](PROJECT_GUIDE_RU.md)

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Configuration](#configuration)
- [Commands](#commands)
- [Operations](#operations)
- [Troubleshooting](#troubleshooting)
- [Documentation](#documentation)
- [License](#license)

## Features

- Player registration and profiles
- Matchmaking lobbies with captain map bans
- Match-result screenshot uploads
- Player statistics, match history, and leaderboard screens
- Clan creation, invitations, membership, and disbanding
- Player reports with a moderator accept flow
- Warning and ban system
- Role management
- Creator broadcasts
- Russian and English JSON text catalogs
- PostgreSQL storage, SQLModel models, and action logging
- Docker Compose deployment

Role order in this documentation: `creator > admin > moderator > match_checker > player`.

The current code stores the moderator role as `staff`. The documentation calls it **moderator**; `/make_staff` is kept as an alias of `/make_moderator`.

## Requirements

For the Docker methods:

- Linux server or any machine with Docker Engine 24+
- Docker Compose v2
- Telegram bot token from [@BotFather](https://t.me/BotFather)
- Your Telegram numeric ID for the creator account

For the native method:

- Ubuntu 24.04+ or Debian 12+
- Python 3.11+
- PostgreSQL 14+
- Git

## Installation

There are three supported paths. Use the first one if you want the fastest server setup.

### Method 1: one command on Ubuntu or Debian

This is the recommended path. The installer supports Ubuntu and Debian only. For native mode, use Ubuntu 24.04+ or Debian 12+ so the system Python is 3.11 or newer.

```bash
git clone https://github.com/AnonimPython/Proxima.git && cd Proxima && bash scripts/install.sh
```

The installer asks whether to use Docker or native mode. It also asks whether you have a hosting panel or file manager. If yes, it creates `.env` and waits while you fill `TELEGRAM_TOKEN` and `ADMIN_TELEGRAM_ID` in the panel, then validates them and continues. If no, it asks for both values in SSH.

Docker mode:

- Installs Docker and Docker Compose v2 if they are missing.
- Runs PostgreSQL in a container.
- Builds the bot image and starts the bot.

Native mode:

- Installs PostgreSQL, Python, and the virtual-environment packages.
- Starts PostgreSQL and creates the bot database and user.
- Writes `POSTGRES_HOST=127.0.0.1` and the local PostgreSQL port to `.env`.
- Creates `.venv`, installs `requirements.txt`, and starts a `proxima` systemd service.

Both modes:

- Create `.env` from `.env.example`.
- Generate a PostgreSQL password.
- Ask for the Telegram bot token and admin ID either in SSH or through your panel.
- Show both values while typing so they can be checked.
- Print the saved values one more time after input.
- Write both values into `.env` and print the status and log command.

To skip the mode prompt, pass `--docker` or `--native`:

```bash
bash scripts/install.sh --docker
bash scripts/install.sh --native
```

### Method 2: Docker Compose manually

Use this if Docker is already installed and you want to control every step.

```bash
git clone https://github.com/AnonimPython/Proxima.git
cd Proxima
cp .env.example .env
nano .env
docker compose up -d --build
```

At minimum, set these values in `.env`:

```dotenv
TELEGRAM_TOKEN="your_bot_token_here"
ADMIN_TELEGRAM_ID="123456789"
POSTGRES_USER="proxima"
POSTGRES_PASSWORD="change_me"
POSTGRES_DB="proxima_db"
POSTGRES_HOST="postgres"
POSTGRES_PORT="5432"
```

Keep the quotes around values. `python-dotenv` and Docker Compose remove them at runtime. `docker compose` reads `.env` automatically. Do not commit the real `.env` file.

If Docker is not installed yet on Ubuntu or Debian:

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```

Log out and log in again after `usermod`, or use `sudo docker compose` until the group change is active.

### Method 3: native Linux without Docker (Ubuntu/Debian)

This path runs the bot directly with Python and a local PostgreSQL server. Use Ubuntu 24.04+ or Debian 12+ so the system Python is 3.11 or newer.

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip postgresql
sudo systemctl enable --now postgresql
sudo -u postgres psql -c "CREATE USER proxima WITH PASSWORD 'change_me';"
sudo -u postgres psql -c "CREATE DATABASE proxima_db OWNER proxima;"
git clone https://github.com/AnonimPython/Proxima.git
cd Proxima
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
nano .env
python -m app.main
```

For native PostgreSQL, set `POSTGRES_HOST=127.0.0.1` and `POSTGRES_PORT=5432` in `.env`. If your system provides Python older than 3.11, install a newer Python first or use the Docker method.

#### Native checklist

1. Install Git, Python 3.11+, and PostgreSQL.
2. Create a PostgreSQL user and database.
3. Clone the repository.
4. Create a virtual environment and install `requirements.txt`.
5. Copy `.env.example` to `.env`.
6. Set `TELEGRAM_TOKEN`, `ADMIN_TELEGRAM_ID`, and the `POSTGRES_*` values.
7. Start the bot with `python -m app.main`.

For a long-running server, run the command under systemd, supervisor, or another process manager. The Docker methods already restart containers automatically.

## Configuration

All runtime settings are read from `.env`. Keep values in double quotes, as shown in `.env.example`; this avoids problems with spaces, `#`, and other special characters.

- `TELEGRAM_TOKEN` — bot token from BotFather. Required.
- `ADMIN_TELEGRAM_ID` — Telegram ID that becomes `creator` on first `/start`. Required.
- `POSTGRES_USER` — PostgreSQL user.
- `POSTGRES_PASSWORD` — PostgreSQL password.
- `POSTGRES_DB` — PostgreSQL database name.
- `POSTGRES_HOST` — use `postgres` for Docker Compose and `127.0.0.1` for native PostgreSQL.
- `POSTGRES_PORT` — use `5432` for Docker Compose and usually `5432` for native PostgreSQL.
- `DATABASE_URL` — optional full connection string. It overrides the `POSTGRES_*` values.
- `REPORT_CHAT_ID` — chat ID for reports.
- `LOG_DIR` — log directory. Defaults to `logs`.

`BOT_NAME` and `GAME_NAME` are set in `app/config.py`.

## Commands

Command access is based on the current code, not only on the text printed by `/commands`.

### Player commands

- `/start` — create the user record on first contact or show the returning-player menu.
- `/project` — show project information.
- `/register` — start profile registration: phone, Game ID, nickname, and confirmation.
- `/profile` — show your own profile.
- `/commands` — show the role-dependent command list.
- `/help` — show localized help and the main keyboard.
- `/support` — show support contacts.
- `/stats` — show a demonstration statistics screen.
- `/top` — show a demonstration leaderboard.
- `/history` — show recent matches from the database.
- `/lobby` — show lobbies, join or leave a lobby, and start the match flow.
- `/match_register` — upload a match-result screenshot for a match you played.
- `/cancel` — cancel match-result registration.
- `/report <identifier> <reason>` — send a report to the report chat.
- `/rename` — buy a nickname change for 500 Telegram Stars.
- `/clan` — open clan management.

### Moderator commands

- `/profile <identifier>` — view another player's extended profile.
- `/mod_warn <identifier> <reason>` — issue a warning through the `user_bans` table.
- `/warns <identifier>` — show warning history. The current code has no explicit access guard, but the command is intended for moderators and admins.

### Admin commands

- `/make_moderator <identifier>` — promote a user to moderator. Alias: `/make_staff`.
- `/permaban <identifier> <reason>` — permanently ban a lower-ranked user.
- `/admin_ban <identifier> <time> <reason>` — temporarily ban a lower-ranked user. Time units: `m`, `h`, `d`.
- `/unban <username>` — remove all active bans by username.
- `/banlist` — show active bans.
- `/banhistory <identifier>` — show up to 10 recent bans of a user.
- `/mod_ban <identifier> <time> <reason>` — temporary ban with per-unit maximums: `m` up to 1440, `h` and `d` up to 10080 minutes.
- `/mod_unban <identifier>` — remove active bans issued by the same admin.
- `/warn <identifier> <reason>` — add a 7-day warning. Reaching the league limit triggers a 6-hour auto-ban.
- `/unwarn <identifier>` — remove the oldest active warning.

### Creator commands

- `/make_me_admin` — set your own role to `admin`. Only the Telegram ID in `ADMIN_TELEGRAM_ID` can use it.
- `/alert <text>` — send a broadcast to every user in the database.

### Service commands

- `/buttons` — show a demo of colored, disabled, and URL buttons. This command has no access guard.

## Operations

If you have a hosting panel with a file manager, edit `.env` there. If you do not, use the simple SSH menu:

```bash
bash scripts/manage.sh
```

The menu lets you show and edit `.env`, list project files, read and edit files, show logs, restart the bot, and show status. This is the easiest way to fix a wrong token or admin ID after installation.

Show logs:

```bash
docker compose logs -f bot
```

Show container status:

```bash
docker compose ps
```

Restart:

```bash
docker compose restart
```

Update an existing Docker installation:

```bash
git pull
docker compose up -d --build
```

Stop without deleting data:

```bash
docker compose down
```

Delete containers and the PostgreSQL volume:

```bash
docker compose down -v
```

The last command deletes the database. Use it only when you really want a clean install.

## Troubleshooting

- `TELEGRAM_TOKEN` is invalid: the bot exits at startup. Run `bash scripts/manage.sh`, edit `.env`, then restart the bot.
- PostgreSQL is unhealthy: check `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` in `.env`.
- The bot cannot connect to PostgreSQL inside Docker: keep `POSTGRES_HOST=postgres` and `POSTGRES_PORT=5432` for Docker Compose.
- `permission denied` for Docker: run `sudo usermod -aG docker "$USER"`, then log out and log in again.
- The bot starts but does not answer: check `docker compose logs -f bot` and make sure only one bot instance is polling with the same token.
- Match photos do not appear in the mounted folder: the code currently writes to `app/photo_matches`, while Docker mounts `/app/photo_matches`. This is a known path mismatch.
- English texts do not appear: `en.json` exists, but the current localization code always selects Russian.

## Documentation

- [Project guide in English](PROJECT_GUIDE_EN.md)
- [Руководство по проекту на русском](PROJECT_GUIDE_RU.md)
- [README на русском](README-RU.md)

## License

MIT
