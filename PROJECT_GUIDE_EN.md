# Proxima Project Guide (English)

Last checked against the source code: 2026-12-04.

This guide describes the current source code, not old README text. It covers the folder layout, every source file, the commands, the callbacks, the database schema, localization, configuration, logging, and known gaps.

Documentation naming: this guide calls the moderation role **moderator**. The current code and database still use the role value `staff`. `/make_staff` remains an alias of `/make_moderator`.

## Contents

- [Overview](#overview)
- [Runtime flow](#runtime-flow)
- [Roles and access](#roles-and-access)
- [Project layout](#project-layout)
- [Root files](#root-files)
- [Application code](#application-code)
- [Command reference](#command-reference)
- [Callback reference](#callback-reference)
- [Database schema](#database-schema)
- [Localization](#localization)
- [Configuration](#configuration)
- [Logging](#logging)
- [Known gaps](#known-gaps)
- [Maintenance checklist](#maintenance-checklist)

## Overview

Proxima is a Telegram bot for a Standoff 2 community. It handles registration, player profiles, matchmaking lobbies, captain map bans, match-result screenshots, reports, clans, warnings, bans, broadcasts, role checks, localization, and action logging.

Technology stack:

- Python 3.11
- aiogram 3.34
- SQLModel with PostgreSQL
- Loguru for file logs
- python-dotenv for environment variables
- Docker Compose for PostgreSQL and the bot

Main entry point: `app/main.py`.

## Runtime flow

```text
Telegram update
  -> Dispatcher
  -> ActionLoggingMiddleware
  -> one of the routers in app/handlers
  -> database helpers in app/database
  -> response with text, keyboard, file, or database change
```

`app/main.py` loads `.env`, creates `Bot` and `Dispatcher`, attaches the logging middleware, includes all routers, and starts polling.

Router order matters because aiogram checks routers from top to bottom:

```text
start -> menu -> matches -> clans -> register_matches -> report -> rename
-> admin -> moderator -> warns -> alert -> buttons_demo
```

## Roles and access

The role hierarchy is defined in `app/utils/access_checker.py`:

1. `creator` — full access, broadcasts, role management.
2. `admin` — bans, warnings, role promotion.
3. `moderator` — player lookup, warning history, and warnings. The code stores this role under the value `staff`.
4. `match_checker` — reserved for match checking, mostly unused.
5. `player` — normal player commands.

`has_role()` allows a role equal to or higher than the required one. There is no separate database role named `moderator`; `is_moderator()` is an alias for `is_staff()`. Command names such as `/make_moderator` and `/mod_ban` are historical names for the moderator layer.

## Project layout

```text
faceit/
├── app/
│   ├── config.py
│   ├── logger.py
│   ├── main.py
│   ├── common/
│   │   └── buttons.py
│   ├── database/
│   │   ├── action_logs.py
│   │   ├── clans.py
│   │   ├── models.py
│   │   └── users.py
│   ├── handlers/
│   │   ├── dev/
│   │   │   └── buttons_demo.py
│   │   ├── players/
│   │   │   ├── keyboards.py
│   │   │   ├── menu.py
│   │   │   ├── register_matches.py
│   │   │   ├── rename.py
│   │   │   ├── report.py
│   │   │   ├── start.py
│   │   │   ├── clans/
│   │   │   │   ├── create.py
│   │   │   │   ├── invite.py
│   │   │   │   ├── keyboards.py
│   │   │   │   ├── membership.py
│   │   │   │   ├── menu.py
│   │   │   │   ├── service.py
│   │   │   │   └── states.py
│   │   │   └── matches/
│   │   │       ├── bans.py
│   │   │       ├── constants.py
│   │   │       ├── keyboards.py
│   │   │       ├── lobby.py
│   │   │       ├── map_selection.py
│   │   │       └── state.py
│   │   └── staff/
│   │       ├── admin.py
│   │       ├── alert.py
│   │       ├── moderator.py
│   │       └── warns.py
│   ├── localization/
│   │   ├── en.json
│   │   └── ru.json
│   ├── middlewares/
│   │   └── logging.py
│   ├── services/
│   ├── static/
│   └── utils/
│       └── access_checker.py
├── logs/
├── photo_matches/
├── scripts/
│   ├── install.sh
│   └── manage.sh
├── .dockerignore
├── .env.example
├── .gitignore
├── database.db
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

Generated folders such as `.git/`, `.venv/`, `__pycache__/`, `postgres_data/`, and old log files are not source files.

## Root files

### `.env.example`

Template for local and server configuration. Contains the bot token, admin Telegram ID, PostgreSQL settings, report chat ID, and log directory. Copy it to `.env` and replace the placeholders. Never commit the real `.env`.

### `.gitignore`

Git ignore rules for secrets, virtual environments, logs, databases, uploaded files, and editor files.

### `.dockerignore`

Keeps `.git`, `.env`, logs, databases, documentation, and local compose files out of the Docker build context.

### `docker-compose.yml`

Defines two services:

- `postgres` — PostgreSQL 15 Alpine, persistent `postgres_data` volume, health check.
- `bot` — builds the local Dockerfile, loads `.env`, forces the Docker database host and URL, waits for PostgreSQL, mounts `photo_matches` and `logs`.

### `Dockerfile`

Builds the bot image with Python 3.11 slim, installs build dependencies for psycopg2, installs `requirements.txt`, copies `app/`, creates runtime folders, sets `PYTHONPATH=/app`, and runs `python -m app.main`.

### `requirements.txt`

Python dependencies:

- `aiogram==3.34.0`
- `python-dotenv==1.1.1`
- `sqlmodel==0.0.25`
- `psycopg2-binary==2.9.10`
- `loguru==0.7.3`
- `aiofiles==24.1.0`
- `requests==2.32.5`

### `scripts/install.sh`

Installer for the one-command setup on Ubuntu and Debian. It offers Docker or native mode and asks whether the user has a hosting panel or file manager. With a panel, it creates `.env` and waits while the user fills `TELEGRAM_TOKEN` and `ADMIN_TELEGRAM_ID` there, then validates the values. Without a panel, it asks for both values in SSH. Docker mode installs Docker and Docker Compose, creates `.env`, generates a PostgreSQL password, and starts Docker Compose with a PostgreSQL container. Native mode installs system PostgreSQL, creates the bot role and database, writes the local host and port to `.env`, installs Python dependencies, and starts the `proxima` systemd service.

### `scripts/manage.sh`

Interactive menu for an installed instance. It shows and edits `.env`, lists project files, reads and edits files inside the repository, shows Docker or systemd logs, restarts the bot, and prints service status. This is the intended recovery path for a wrong token, admin ID, or database password after installation.

### `database.db`

Old ignored SQLite file. The current bot uses PostgreSQL, not this file.

### `logs/`

Runtime Loguru logs grouped by category. Generated automatically.

### `photo_matches/`

Docker volume target for match photos. Runtime data.

## Application code

### `app/config.py`

Loads `.env` and defines `Config` plus the `config` singleton.

- `BOT_NAME` — `Proxima`.
- `GAME_NAME` — `Standoff 2`.
- `DATABASE_URL` — full PostgreSQL URL. If missing, it is built from `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`, and `POSTGRES_DB`.
- `REPORT_CHAT_ID` — report chat ID. Placeholder in `.env.example`: `-1000000000000`; replace it with the real chat ID.

The module also prints an ASCII banner link when imported.

### `app/logger.py`

Configures Loguru with separate log files for server, game, moderation, clan, and activity logs. Files rotate daily, are kept for 30 days, and are compressed. Exports ready loggers: `server_logger`, `game_logger`, `moderation_logger`, `clan_logger`, `activity_logger`.

### `app/main.py`

Entry point. Loads environment, creates `Bot` and `Dispatcher`, attaches `ActionLoggingMiddleware`, includes every router, and starts polling with `main()`.

### `app/common/`

Shared helpers used by many handlers.

- `buttons.py` — builds inline buttons and keyboards. Supports `ButtonStyle`, emoji, URL, callback data, and disabled buttons through `DisabledButton()`. Key functions: `btn()`, `inline_keyboard()`.

`btn()` is the central place for button color and disabled state, so handlers do not repeat `ButtonStyle` logic.

### `app/database/`

Database layer.

- `models.py` — defines all SQLModel tables, `moscow_tz`, and the shared `engine`. Creates tables on import with up to 5 retries and attempts a `telegram_id` BIGINT migration. Tables: `UsersSchema`, `GameProfilesSchema`, `WarnsSchema`, `UserStatsSchema`, `MatchPlayersSchema`, `MatchesSchema`, `FoundMatchSchema`, `ClansSchema`, `ClanMembersSchema`, `UserBansSchema`, `MatchPhotosSchema`, `ReportsSchema`, `ActionLogsSchema`.
- `users.py` — read-only user and profile queries. Key functions: `get_user_by_telegram_id()`, `get_user_db_id()`, `get_game_profile()`, `get_nickname()`.
- `clans.py` — read-only clan queries. Key functions: `get_user_clan()`, `get_clan_members_count()`.
- `action_logs.py` — writes one action to `action_logs`. Failures are logged as warnings and do not break the handler. Key function: `log_action()`.

Handlers often use `Session(engine)` directly for writes and complex joins. `users.py` and `clans.py` are simple read helpers.

### `app/handlers/`

Groups handlers by audience: players, moderators and admins, and developer demos. `main.py` imports their routers and registers them in a fixed order.

### `app/handlers/players/`

Normal player-facing features.

- `keyboards.py` — reply keyboards for new players, registered players, and the main menu. Text comes from localization keys. Key functions: `get_main_keyboard()`, `get_game_keyboard()`, `get_start_keyboard()`.
- `start.py` — first contact and registration. Creates a user on `/start`, assigns `creator` to `ADMIN_TELEGRAM_ID`, otherwise `player`. Registration collects phone, Game ID, nickname, and confirmation. Commands: `/start`, `/project`, `/register`. Callbacks: `confirm_registration`, `edit_registration`. Key functions: `start_handler()`, `project_info()`, `command_register_handler()`, `process_phone()`, `process_phone_wrong()`, `process_game_id()`, `process_nickname()`, `confirm_registration()`, `edit_registration()`, `get_phone_keyboard()`, `get_confirmation_keyboard()`, `validate_nickname()`, `is_nickname_taken()`, `get_user_league()`.
- `menu.py` — main player menu, profile, history, demonstration stats and top, role-dependent `/commands`, and reply-button handlers. Commands: `/commands`, `/help`, `/support`, `/profile`, `/stats`, `/top`, `/history`. Key functions: `get_level_info()`, `get_active_warns_count()`, `get_warns_text()`, `get_time_on_project()`, `build_profile_text()`, `build_commands_text()`, `commands_handler()`, `help_handler()`, `support_button_handler()`, `profile_handler()`, `stats_handler()`, `top_handler()`, `history_handler()`, `profile_button_handler()`, `lobby_button_handler()`, `stats_button_handler()`, `top_button_handler()`, `history_button_handler()`, `help_button_handler()`, `support_btn_handler()`, `register_btn_handler()`.
- `register_matches.py` — match-result upload flow. Checks the user and game profile, finds the match, checks participation, accepts only a photo, downloads it to `app/photo_matches`, and writes `match_photos`. Commands: `/match_register`, `/cancel`. Callback: `cancel_registration`. Key functions: `MatchRegistrationStates`, `get_cancel_keyboard()`, `start_match_registration()`, `process_match_id()`, `process_match_photo()`, `wrong_content_type()`, `cancel_registration_callback()`, `cancel_registration_command()`.
- `rename.py` — nickname change for Telegram Stars. Sends an invoice for 500 XTR, then collects and validates a new nickname. Command: `/rename`. Payment handler: `F.successful_payment`. Key functions: `RenameStates`, `rename_start()`, `rename_payment_success()`, `rename_process_nickname()`.
- `report.py` — player report flow. Requires a reporter username and registration, stores a report, sends it to `REPORT_CHAT_ID` topic `60`, and posts an accept button. Accepting is moderator-only and sends a DM to the reporter. Command: `/report`. Callback: `accept_report:{report_id}`. Key functions: `get_accept_keyboard()`, `report_player()`, `accept_report()`.

`/stats` and `/top` currently return fixed demonstration data. `/history` reads real matches when possible and falls back to `found_match.players`.

`/profile` with an argument requires moderator access. Moderators see the internal `user_id`, account creation time, and project age. A normal player sees only their own profile.

`build_commands_text()` adds the moderator block only when the exact code role is the moderator value, and the admin block when level is admin or higher. Therefore admins and creators see admin commands but do not see the moderator block.

### `app/handlers/players/clans/`

Full clan system. Data lives in `clans` and `clan_members`.

- `create.py` — clan creation. Collects name and tag, validates them, and creates the clan plus owner membership. The payment step is a local mock and does not charge Telegram Stars. Callbacks: `clan_create`, `clan_pay`, `clan_cancel`. State: `ClanCreationStates`. Key functions: `clan_create_start()`, `clan_create_name()`, `clan_create_tag()`, `clan_process_payment()`, `create_clan()`, `clan_cancel()`.
- `invite.py` — owner invites a user by username, Telegram ID, Game ID, or nickname. The invited player accepts or declines. Callbacks: `clan_invite`, `clan_accept:{clan_id}:{target_user_id}`, `clan_decline`. State: `ClanInviteStates`. Key functions: `clan_invite_start()`, `clan_invite_process()`, `clan_accept_invite()`, `clan_decline_invite()`.
- `keyboards.py` — all clan inline keyboards: main menu, creation confirmation, invite, leave confirmation, disband confirmation. Key functions: `build_main_keyboard()`, `build_create_confirm_keyboard()`, `build_invite_keyboard()`, `build_leave_confirm_keyboard()`, `build_disband_confirm_keyboard()`.
- `membership.py` — leave, disband, and kick actions. The owner cannot leave; only the owner can disband or kick. Callbacks: `clan_leave`, `clan_leave_yes`, `clan_leave_no`, `clan_disband_confirm`, `clan_disband_yes`, `clan_kick`. State: `clan_kick_waiting`. Key functions: `clan_leave_confirm()`, `clan_leave_execute()`, `clan_leave_cancel()`, `clan_disband_confirm()`, `clan_disband_execute()`, `clan_kick_start()`, `clan_kick_process()`.
- `menu.py` — main clan screen, clan info, and member list. Command: `/clan`. Callbacks: `clan_info`, `clan_members`. Key functions: `send_clan_menu()`, `clan_command()`, `clan_info_handler()`, `clan_members_handler()`.
- `service.py` — display helpers for clan text and nicknames. Uses `app/database/clans.py` for reads. Key functions: `get_clan_owner_nickname()`, `get_player_nickname()`, `build_clan_text()`, `build_clan_menu()`.
- `states.py` — FSM states for clan creation, invites, and kick input: `CLAN_KICK_WAITING`, `ClanCreationStates`, `ClanInviteStates`.

The clan folder also builds and exports its combined `router`. `/clan` requires a registered user with a database `user_id`.

### `app/handlers/players/matches/`

In-memory lobby system, captain selection, map bans, and match creation. Lobby and map-selection state is lost when the bot restarts.

- `bans.py` — checks active lobby bans and writes short lobby-leave bans. Key functions: `is_user_banned()`, `ban_user()`.
- `constants.py` — lobby sizes and map pool. Lobbies `1` to `4` hold 10 players; lobby `5` holds 4. Names: `LOBBY_CONFIG`, `MAPS`.
- `keyboards.py` — lobby list, leave button, and captain map-ban keyboard. Full lobbies use disabled buttons. Key functions: `build_leave_keyboard()`, `build_lobby_list_keyboard()`, `build_captain_map_keyboard()`.
- `lobby.py` — shows lobbies, joins, leaves, updates all lobby messages, picks captains when full, and starts map selection. Command: `/lobby`. Callbacks: `join_lobby_{n}`, `leave_lobby_{n}`, `lobby_full_{n}`. Key functions: `update_lobby_messages()`, `update_lobby_list()`, `lobby_handler()`, `handle_lobby_full()`, `handle_lobby_join()`, `handle_leave_lobby()`.
- `map_selection.py` — captain map-ban flow and final match creation. Creates `matches` and `found_match` records, builds teams, and reports the final map. Callback: `ban_map_{lobby_number}:{map_name}`. Key functions: `start_map_selection()`, `show_map_selection_interface()`, `handle_map_ban()`, `finish_map_selection()`.
- `state.py` — in-memory dictionaries for active lobbies and map selections: `active_lobbies`, `map_selections`, `get_lobby_player_count()`.

Leaving a full lobby creates a 1-minute ban through `UserBansSchema`. Using `/lobby` while already in a lobby removes the player from the old lobby first.

When a lobby is full, two random captains are chosen. Captains ban maps one by one. When one map remains, the match is created and both teams are shown.

### `app/handlers/staff/`

Moderation and administration: warnings, bans, unbans, ban lists, role promotion, and creator broadcasts.

- `admin.py` — admin commands. Promotes moderators, issues permanent and temporary bans, unbans, lists active bans, and shows ban history. Has its own `ban_user()` helper. Commands: `/make_me_admin`, `/make_moderator`, `/make_staff`, `/permaban`, `/admin_ban`, `/unban`, `/banlist`, `/banhistory`. Key functions: `ban_user()`, `make_me_admin()`, `make_staff_command()`, `permaban_command()`, `admin_ban_command()`, `unban_command()`, `banlist_command()`, `banhistory_command()`.
- `alert.py` — creator-only broadcast to every user in the `users` table. Updates progress every 10 successful sends. Command: `/alert`. Key function: `alert_command()`.
- `moderator.py` — commands with historical moderator names. `/mod_ban` and `/mod_unban` are admin-only. `/mod_warn` is moderator+ and writes a `user_bans` row with type `warning`. Commands: `/mod_ban`, `/mod_warn`, `/mod_unban`. Key functions: `ban_user()`, `mod_ban_command()`, `mod_warn_command()`, `mod_unban_command()`.
- `warns.py` — warning system using the `warns` table. Admins can issue and remove warnings. The limit depends on league and triggers a 6-hour auto-ban. `/warns` shows history; reasons are visible only to moderators and admins. Commands: `/warn`, `/unwarn`, `/warns`. Key functions: `LEAGUE_LIMITS`, `get_league_limit()`, `get_player_nickname()`, `auto_ban_for_warn_limit()`, `warn_command()`, `unwarn_command()`, `warns_info_command()`.

`/make_staff` and `/make_moderator` are aliases and both set the code role to `staff`. The success text still says moderator because it uses the old localization key.

`/mod_warn` does not use the `warns` table and does not trigger warning limits. It writes to `user_bans` with `ban_type="warning"` and `is_active=False`.

### `app/handlers/dev/`

Non-game commands for testing UI and library behavior.

- `buttons_demo.py` — sends a demo message with primary, success, danger, disabled, and URL buttons. Answers callback presses. Command: `/buttons`. Callback: `btn:*`. Key functions: `show_buttons()`, `on_button()`.

`/buttons` has no access check. It is a development and demo command.

### `app/localization/`

Loads JSON text catalogs, stores translations, and provides `translate()` and `t()` for handlers and keyboards.

- `ru.json` — Russian text catalog. Nested JSON with 298 leaf keys.
- `en.json` — English text catalog. Same structure and key count as `ru.json`.

The localization loader scans this folder for `*.json`, uses the file name as the language code, and loads every catalog into `TRANSLATIONS`. It also provides `load_translations()`, `set_user_language()`, `get_user_language()`, `t()`, `translate`, `set_language`, and `get_language`.

Even though `en.json` exists, `t()` hardcodes the Russian language, and `get_user_language()` always returns Russian. English texts are loaded but not selected at runtime until the language logic is changed.

### `app/middlewares/`

Cross-cutting logic around every update.

- `logging.py` — logs commands, text messages, and callbacks to Loguru and SQL. SQL writes run through `asyncio.to_thread()` so they do not block the event loop. Always passes the update to the next handler. Class: `ActionLoggingMiddleware`.

The middleware classifies text starting with `/` as `command`, other text as `message`, and inline button presses as `callback`.

### `app/utils/`

Shared access-control and user-search logic.

- `access_checker.py` — defines the role hierarchy and checks roles, promotion rights, ban rights, and user lookup. Names: `ROLE_HIERARCHY`, `has_role()`, `is_creator()`, `is_admin()`, `is_staff()`, `is_moderator()`, `is_match_checker()`, `can_manage_roles()`, `can_ban_user()`, `find_user_by_identifier()`.

`find_user_by_identifier()` search order:

1. If the input is digits: `users.telegram_id`, then `game_profiles.game_id`.
2. Otherwise: strip `@`, search `users.username`, then `game_profiles.nickname`.

There is no username history. If a player removes or changes a username, old usernames are not searchable unless they still match a nickname or are stored elsewhere.

### `app/services/` and `app/static/`

- `app/services/` — empty reserved folder for future service-layer code.
- `app/static/` — empty reserved folder for static assets.

No source files are currently imported from these folders.

### Runtime folders

- `app/photo_matches/` — default upload folder used by `register_matches.py` when the bot runs from the project root. Contains downloaded match screenshots.
- `photo_matches/` — Docker Compose volume target. The compose file mounts this folder to `/app/photo_matches`.
- `logs/` — Loguru output. Subfolders: `server`, `game`, `moderation`, `clan`, `activity`.

There is a path mismatch between the code and the Docker volume. The code writes to `app/photo_matches` relative to the working directory. Inside Docker the working directory is `/app`, so the code writes to `/app/app/photo_matches`, while Compose mounts `/app/photo_matches`. Uploaded photos may therefore not persist in the mounted volume.

## Command reference

Access is based on the current code, not only on the text shown by `/commands`.

### `/start`

- Access: everyone.
- File: `app/handlers/players/start.py`.
- What it does: creates the Telegram user on first contact, assigns `creator` to `ADMIN_TELEGRAM_ID`, otherwise `player`, and shows the correct menu.
- Notes: the first `/start` is the main account bootstrap.

### `/project`

- Access: everyone.
- File: `app/handlers/players/start.py`.
- What it does: shows project information.

### `/register`

- Access: everyone with a Telegram username.
- File: `app/handlers/players/start.py`.
- What it does: starts profile registration and collects phone, Game ID, nickname, and confirmation.
- Notes: creates the game profile and initial statistics row after confirmation.

### `/profile`

- Access: everyone for self; moderator or higher for another player.
- File: `app/handlers/players/menu.py`.
- What it does: shows your own profile or a player profile by identifier.
- Notes: moderators see the internal `user_id`, account creation time, and project age.

### `/commands`

- Access: everyone.
- File: `app/handlers/players/menu.py`.
- What it does: shows a role-dependent command list.
- Notes: the text is hardcoded in Russian and differs from the real command set in several places.

### `/help`

- Access: everyone.
- File: `app/handlers/players/menu.py`.
- What it does: shows localized help text and the main keyboard.

### `/support`

- Access: everyone.
- File: `app/handlers/players/menu.py`.
- What it does: shows support contacts.

### `/stats`

- Access: everyone.
- File: `app/handlers/players/menu.py`.
- What it does: shows a demonstration statistics screen.
- Notes: the current data is fixed demo data.

### `/top`

- Access: everyone.
- File: `app/handlers/players/menu.py`.
- What it does: shows a demonstration leaderboard.
- Notes: the current data is fixed demo data.

### `/history`

- Access: everyone.
- File: `app/handlers/players/menu.py`.
- What it does: shows recent matches from the database.
- Notes: reads real matches when possible and falls back to `found_match.players`.

### `/lobby`

- Access: everyone unless banned from a full lobby.
- File: `app/handlers/players/matches/lobby.py`.
- What it does: shows lobbies, joins or leaves a lobby, updates lobby messages, picks captains when full, and starts map selection.
- Notes: lobby state is in memory and is lost on restart. Leaving a full lobby creates a 1-minute ban.

### `/match_register`

- Access: registered player with a game profile.
- File: `app/handlers/players/register_matches.py`.
- What it does: asks for a match ID and accepts a match-result screenshot for a match the player participated in.
- Notes: accepts only photos and writes `match_photos`.

### `/cancel`

- Access: player inside match-result registration.
- File: `app/handlers/players/register_matches.py`.
- What it does: cancels match-result registration.

### `/report`

- Access: registered player with a Telegram username.
- File: `app/handlers/players/report.py`.
- What it does: stores a report, sends it to the report chat topic, and posts an accept button.
- Notes: accepting is moderator-only and sends a DM to the reporter.

### `/rename`

- Access: registered player with a game profile.
- File: `app/handlers/players/rename.py`.
- What it does: buys a nickname change for 500 Telegram Stars, then collects and validates a new nickname.
- Notes: this uses a real Telegram Stars invoice.

### `/clan`

- Access: registered user.
- File: `app/handlers/players/clans/menu.py`.
- What it does: opens clan management.
- Notes: creation uses a local mock payment and does not charge Telegram Stars.

### `/profile <identifier>`

- Access: moderator or higher.
- File: `app/handlers/players/menu.py`.
- What it does: views another player's extended profile.

### `/mod_warn <identifier> <reason>`

- Access: moderator or higher.
- File: `app/handlers/staff/moderator.py`.
- What it does: issues a warning through the `user_bans` table.
- Notes: does not use the `warns` table and does not trigger warning limits.

### `/warns <identifier>`

- Access: intended for moderator or higher; no explicit guard in the current code.
- File: `app/handlers/staff/warns.py`.
- What it does: shows warning history.
- Notes: reasons are visible only to moderators and admins.

### `/make_moderator <identifier>`

- Access: admin or higher.
- File: `app/handlers/staff/admin.py`.
- What it does: sets the target user's role to the moderator role.
- Notes: `/make_staff` is an alias. The command does not check the target's current role.

### `/permaban <identifier> <reason>`

- Access: admin or higher.
- File: `app/handlers/staff/admin.py`.
- What it does: permanently bans a lower-ranked user.

### `/admin_ban <identifier> <time> <reason>`

- Access: admin or higher.
- File: `app/handlers/staff/admin.py`.
- What it does: temporarily bans a lower-ranked user.
- Time units: `m`, `h`, `d`.

### `/unban <username>`

- Access: admin or higher.
- File: `app/handlers/staff/admin.py`.
- What it does: removes all active bans by username.

### `/banlist`

- Access: admin or higher.
- File: `app/handlers/staff/admin.py`.
- What it does: shows active bans.

### `/banhistory <identifier>`

- Access: admin or higher.
- File: `app/handlers/staff/admin.py`.
- What it does: shows up to 10 recent bans of a user.

### `/mod_ban <identifier> <time> <reason>`

- Access: admin or higher.
- File: `app/handlers/staff/moderator.py`.
- What it does: temporary ban with per-unit maximums.
- Limits: `m` up to 1440, `h` and `d` up to 10080 minutes.

### `/mod_unban <identifier>`

- Access: admin or higher.
- File: `app/handlers/staff/moderator.py`.
- What it does: removes active bans that were issued by the same admin.

### `/warn <identifier> <reason>`

- Access: admin or higher.
- File: `app/handlers/staff/warns.py`.
- What it does: adds a 7-day warning.
- Notes: reaching the league limit triggers a 6-hour auto-ban.

### `/unwarn <identifier>`

- Access: admin or higher.
- File: `app/handlers/staff/warns.py`.
- What it does: removes the oldest active warning.

### `/make_me_admin`

- Access: only the Telegram ID in `ADMIN_TELEGRAM_ID`.
- File: `app/handlers/staff/admin.py`.
- What it does: sets the caller's role to `admin`.

### `/alert <text>`

- Access: creator only.
- File: `app/handlers/staff/alert.py`.
- What it does: sends a broadcast to every user in the database.

### `/buttons`

- Access: no guard.
- File: `app/handlers/dev/buttons_demo.py`.
- What it does: shows a demo of colored, disabled, and URL buttons.

### Command-list caveats

- `/commands` is hardcoded in Russian and does not use JSON localization.
- `/commands` lists `/make_admin`, but the real command is `/make_me_admin`.
- `/commands` does not show `/make_me_admin`, `/mod_ban`, or `/mod_unban` in the creator block.
- `/commands` shows the moderator block only for the exact code role value, not for admins.
- `/warns` has no explicit access guard in code, even though the command list presents it as moderator and admin functionality.

## Callback reference

### Registration and match upload

- `confirm_registration` — confirm registration and create the game profile plus statistics row. File: `app/handlers/players/start.py`.
- `edit_registration` — return to nickname entry during registration. File: `app/handlers/players/start.py`.
- `cancel_registration` — cancel match-result upload. File: `app/handlers/players/register_matches.py`.

### Reports

- `accept_report:{report_id}` — moderator accepts a report and sends a DM to the reporter. File: `app/handlers/players/report.py`.

### Clans

- `clan_create` — start clan creation. File: `app/handlers/players/clans/create.py`.
- `clan_pay` — mock payment and clan creation. File: `app/handlers/players/clans/create.py`.
- `clan_cancel` — cancel clan creation. File: `app/handlers/players/clans/create.py`.
- `clan_info` — show clan information. File: `app/handlers/players/clans/menu.py`.
- `clan_members` — show clan member list. File: `app/handlers/players/clans/menu.py`.
- `clan_invite` — start clan invitation. File: `app/handlers/players/clans/invite.py`.
- `clan_accept:{clan_id}:{target_user_id}` — accept a clan invitation. File: `app/handlers/players/clans/invite.py`.
- `clan_decline` — decline a clan invitation. File: `app/handlers/players/clans/invite.py`.
- `clan_leave` — ask for leave confirmation. File: `app/handlers/players/clans/membership.py`.
- `clan_leave_yes` — leave the clan. File: `app/handlers/players/clans/membership.py`.
- `clan_leave_no` — cancel leave and reopen the clan menu. File: `app/handlers/players/clans/membership.py`.
- `clan_disband_confirm` — ask for disband confirmation. File: `app/handlers/players/clans/membership.py`.
- `clan_disband_yes` — disband the clan and delete all memberships. File: `app/handlers/players/clans/membership.py`.
- `clan_kick` — start member kick flow. File: `app/handlers/players/clans/membership.py`.

### Lobbies and maps

- `join_lobby_{n}` — join lobby number `n`. File: `app/handlers/players/matches/lobby.py`.
- `leave_lobby_{n}` — leave lobby number `n`. File: `app/handlers/players/matches/lobby.py`.
- `lobby_full_{n}` — show the "lobby is full" alert. File: `app/handlers/players/matches/lobby.py`.
- `ban_map_{lobby}:{map}` — ban a map during map selection. File: `app/handlers/players/matches/map_selection.py`.

### Demo buttons

- `btn:*` — demo callback for the button example. File: `app/handlers/dev/buttons_demo.py`.

## Database schema

All tables are defined in `app/database/models.py`. PostgreSQL is used through `DATABASE_URL`. Tables are created automatically on import with retry logic.

### `users`

Telegram user and role record.

Key columns: `user_id`, `telegram_id`, `username`, `first_name`, `last_name`, `phone_number`, `role`, `league`, `is_banned`.

### `game_profiles`

Game nickname, Game ID, level, experience, league, and games.

Key columns: `game_profile_id`, `user_id`, `nickname`, `game_id`, `level`, `experience`, `league`, `total_games`.

### `warns`

Proper warning records with expiry.

Key columns: `warn_id`, `user_id`, `warned_by`, `reason`, `warned_at`, `expires_at`, `is_active`.

### `user_statistics`

Player statistics.

Key columns: `stats_id`, `user_id`, `profile_id`, `kills`, `deaths`, `kd_ratio`, `wins`, `losses`, `win_rate`.

### `match_players`

Players inside a match and their stats.

Key columns: `match_player_id`, `match_id`, `user_id`, `kills`, `deaths`, `assists`.

### `matches`

Created matches.

Key columns: `match_id`, `map_name`, `status`, `game_created_at`, `finished_at`, `lobby_id`.

### `found_match`

Lobby snapshot and player list for a finished match.

Key columns: `lobby_id`, `players`, `max_players`, `current_players`, `status`, `match_id`.

### `clans`

Clan record.

Key columns: `clan_id`, `name`, `tag`, `owner_id`, `members_count`.

### `clan_members`

Clan membership.

Key columns: `member_id`, `clan_id`, `user_id`, `role`, `joined_at`.

### `user_bans`

Bans, warnings from `/mod_warn`, and auto-bans.

Key columns: `ban_id`, `user_id`, `banned_by`, `ban_type`, `reason`, `duration_minutes`, `is_active`, `unbanned_at`.

### `match_photos`

Uploaded match result screenshots.

Key columns: `photo_id`, `match_id`, `user_id`, `photo_path`, `status`.

### `reports`

Player reports.

Key columns: `report_id`, `reporter_id`, `reporter_username`, `accused_identifier`, `reason`, `status`, `accepted_by`.

### `action_logs`

Every logged command, message, and callback.

Key columns: `log_id`, `telegram_id`, `username`, `action_type`, `details`, `created_at`.

`moscow_tz` is `Europe/Moscow` and is used by default timestamps.

`database.db` in the project root is an old SQLite file and is not used by the current code.

## Localization

### How it works

1. The localization loader scans `app/localization/` for `*.json`.
2. The file name becomes the language code: `ru.json` becomes `ru`, `en.json` becomes `en`.
3. All catalogs are loaded into `TRANSLATIONS` once, at import time.
4. `t(key, user_id=None, lang=None, **kwargs)` looks up a nested key by splitting it on dots.
5. If the key is missing, `t()` returns the key itself. Missing translations are visible as raw keys.
6. If the value is a string and `kwargs` are passed, `t()` calls Python `str.format(**kwargs)`.
7. If formatting fails with `KeyError`, the raw template is returned.
8. `translate` is an alias for `t`. `set_language` and `get_language` are aliases for the language helpers.
9. Currently `t()` hardcodes the Russian language, and `get_user_language()` always returns Russian. `USER_LANGUAGES` exists but is not used for real language selection yet.

### JSON structure

Keys are nested objects. The path in Python is joined by dots.

```json
{
  "profile": {
    "level": "Уровень",
    "not_found": "Профиль не найден"
  },
  "warns": {
    "info_entry": "Варн #{num}\nПричина: {reason}\nВыдал: @{moderator}\n{date} | {status}"
  }
}
```

```python
translate("profile.level", telegram_id)
translate("warns.info_entry", telegram_id, num=1, reason="...", moderator="admin", date="...", status="...")
```

### How to add a new text

1. Choose a stable nested key, for example `clans.new_feature_title`.
2. Add the same key to both `ru.json` and `en.json`.
3. Keep valid JSON: double quotes, commas, no trailing comma after the last item.
4. Use named placeholders such as `{nickname}`, `{count}`, `{time}`.
5. Do not use `{}` for anything except placeholders, because the text is passed to `str.format`.
6. Use HTML tags only when the message is sent with `parse_mode="HTML"`. The bot sets HTML as the default parse mode.
7. Escape user-provided values if they are inserted into HTML. The codebase often inserts raw values, so be careful with `<`, `>`, and `&`.
8. Use the key in Python:

```python
from app.localization import translate

text = translate("clans.new_feature_title", telegram_id)
text = translate("clans.new_feature_count", telegram_id, count=5)
```

9. Restart the bot after editing JSON. Translations are loaded only at import time; there is no hot reload.

### How to use text in keyboards

Reply and inline keyboards also use `translate()`. In keyboard builders there is often no `telegram_id`, so the second argument is omitted.

```python
KeyboardButton(text=translate("keyboard.profile"))
builder.button(text=translate("clans.invite_btn"), callback_data="clan_invite")
```

If a handler matches a reply-button text, add every language variant to the filter.

```python
@router.message(F.text.in_(["📊 Профиль", "📊 Profile", "📊 Мой профиль"]))
```

### How to add a new language

1. Create `app/localization/xx.json` with the same structure as `ru.json`.
2. The file will be loaded automatically into `TRANSLATIONS["xx"]`.
3. Change `t()` so it chooses the language instead of hardcoding Russian.
4. Change `get_user_language()` and `set_user_language()` to read and store the real user language.
5. If language is stored in the database, add a column or table and update it on user interaction.
6. Restart the bot and test missing keys. A missing key is returned as the key itself.

### Common localization mistakes

- Editing only one JSON file. Add the key to every language file.
- Using a different nesting level in `en.json` and `ru.json`. Keep the same key path.
- Forgetting to pass a placeholder value. `str.format` may raise `KeyError` and return the raw template.
- Using `{` or `}` as normal text. Escape them as `{{` and `}}` or avoid them.
- Expecting English to work automatically. The current code forces Russian.
- Editing JSON while the bot is running. Restart the bot.
- Using invalid JSON. Validate the file after editing.

## Configuration

Environment variables are read from `.env`. Keep values in double quotes as shown in `.env.example`; the loaders remove the quotes at runtime.

- `TELEGRAM_TOKEN` — bot token used by aiogram.
- `ADMIN_TELEGRAM_ID` — Telegram ID that becomes `creator` on first `/start` and can use `/make_me_admin`.
- `DATABASE_URL` — full PostgreSQL connection string. If absent, it is built from the `POSTGRES_*` values.
- `POSTGRES_USER` — PostgreSQL user for the fallback URL and Docker Compose.
- `POSTGRES_PASSWORD` — PostgreSQL password.
- `POSTGRES_HOST` — PostgreSQL host.
- `POSTGRES_PORT` — PostgreSQL port.
- `POSTGRES_DB` — PostgreSQL database name.
- `REPORT_CHAT_ID` — chat ID for reports. Set this to the real report chat ID. Placeholder: `-1000000000000`.
- `CHAT_ID_SPEAKING` — read in `start.py` but not used by a real handler. Legacy test placeholder.
- `LOG_DIR` — log directory. Defaults to `logs`.

`Config.BOT_NAME` is `Proxima` and `Config.GAME_NAME` is `Standoff 2`. Change them in `app/config.py` if the project is renamed.

Docker Compose forces `POSTGRES_HOST=postgres`, `POSTGRES_PORT=5432`, and a Docker-specific `DATABASE_URL` for the bot service. Native installations should use `POSTGRES_HOST=127.0.0.1` and a local PostgreSQL port.

## Logging

- `app/logger.py` creates one log file per category: `server`, `game`, `moderation`, `clan`, `activity`.
- Files are rotated daily, kept for 30 days, and compressed.
- `ActionLoggingMiddleware` writes every command, text message, and callback to Loguru and to `action_logs`.
- The SQL write is executed with `asyncio.to_thread()`.
- If the SQL write fails, `log_action()` logs a warning and the Telegram handler continues.

Old logs may still mention MongoDB. That is historical data; the current code does not use MongoDB.

## Known gaps

- `en.json` exists, but runtime always uses Russian.
- `/commands` is hardcoded and differs from real commands: it lists `/make_admin`, but the real command is `/make_me_admin`.
- `/commands` does not show the moderator block to admins, only to the exact moderator role value.
- `/warns` has no explicit access guard.
- `/mod_ban` and `/mod_unban` are in `moderator.py`, but they are admin-only.
- `/mod_warn` writes to `user_bans`, not to `warns`, and does not trigger warning limits.
- `/stats` and `/top` return demonstration data.
- Clan creation uses a mock payment and does not charge Telegram Stars.
- `/rename` uses a real Telegram Stars invoice for 500 XTR.
- Lobby and map-selection state is in memory and is lost on restart.
- Match photos are saved to `app/photo_matches`, which may not match the Docker volume path.
- `/make_moderator` does not check the target's current role and can set any found user to the moderator role.
- `can_manage_roles()` exists but is not used by the promotion commands.
- `database.db` is an old SQLite file and is not used by the current PostgreSQL code.
- `app/services/` and `app/static/` are empty reserved folders.

## Maintenance checklist

1. Add or change text in both `app/localization/ru.json` and `app/localization/en.json`.
2. Restart the bot so translations reload.
3. If you add a command, create a handler, import its router in `app/main.py`, and register it in the correct order.
4. Add a database table only in `app/database/models.py`.
5. Use `find_user_by_identifier()` for moderator lookups instead of relying on `@username`.
6. Use `telegram_id` as the stable user identifier.
7. Test with a normal player account, a moderator account, and an admin account.
8. Check `logs/activity` and `action_logs` after testing.
