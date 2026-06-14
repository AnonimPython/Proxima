# Proxima Telegram Bot

A Telegram bot for Standoff 2 gaming community management, match organization, and player statistics tracking.

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![Aiogram](https://img.shields.io/badge/Aiogram-3.x-green.svg)
![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## Features

- Match organization with lobby system
- Map bans by captains
- Player statistics and leaderboard
- Clan system
- Report system
- Multi-language (EN/RU)
- Role-based access (creator > admin > staff > match_checker > player)

## Quick Start

### Prerequisites

- Docker
- Telegram Bot Token ([get from BotFather](https://t.me/BotFather))

### Installation

```bash
git clone https://github.com/AnonimPython/Proxima.git
cd Proxima
```

Create `.env` file:

```
TELEGRAM_TOKEN=your_bot_token
ADMIN_TELEGRAM_ID=your_telegram_id
```

Build and run:

```bash
docker compose up -d --build
```

## Commands

### Creator

| Command            | Description               |
| ------------------ | ------------------------- |
| `/alert`         | Broadcast to all users    |
| `/make_me_admin` | Grant yourself admin role |

### Admin

| Command             | Description           |
| ------------------- | --------------------- |
| `/make_moderator` | Promote user to staff |
| `/warn`           | Issue warning         |
| `/unwarn`         | Remove warning        |
| `/permaban`       | Permanent ban         |
| `/admin_ban`      | Temporary ban         |
| `/unban`          | Unban user            |
| `/banlist`        | Active bans list      |
| `/banhistory`     | User ban history      |

### Staff

| Command            | Description               |
| ------------------ | ------------------------- |
| `/profile @user` | View any player profile   |
| `/warns @user`   | Warn history with details |
| `/mod_ban`       | Ban (max 7 days)          |
| `/mod_warn`      | Issue warning             |
| `/mod_unban`     | Unban (own bans)          |

### All Players

| Command                  | Description                 |
| ------------------------ | --------------------------- |
| `/start`               | Main menu                   |
| `/register`            | Create game profile         |
| `/profile`             | Your stats                  |
| `/lobby`               | Join matchmaking            |
| `/history`             | Match history               |
| `/stats`               | Statistics                  |
| `/top`                 | Leaderboard                 |
| `/rename`              | Change nickname (500 stars) |
| `/clan`                | Clan management             |
| `/report @user reason` | Report a player             |
| `/match_register`      | Submit match result         |
| `/project`             | About the project           |
| `/support`             | Support contacts            |
| `/commands`            | All commands                |
| `/help`                | Help                        |

## Project Structure

```
Proxima/
├── app/
│   ├── handlers/          # Message handlers
│   │   ├── start.py       # Start command and menu
│   │   ├── matches.py     # Match and lobby management
│   │   ├── clans.py       # Clan system
│   │   ├── rename.py      # Nickname change
│   │   ├── report.py      # Report system
│   │   ├── warns.py       # Warning system
│   │   ├── alert.py       # Broadcast alerts
│   │   ├── register_matches.py  # Match result registration
│   │   └── personal/      # Admin and moderator commands
│   ├── database/
│   │   └── models.py      # SQLModel database schema
│   ├── localization/
│   │   ├── en.json        # English localization
│   │   └── ru.json        # Russian localization
│   ├── utils/             # Helper functions
│   ├── middlewares/       # Middleware
│   ├── config.py          # Bot configuration
│   ├── logger.py          # Logging
│   └── main.py            # Entry point
├── docker-compose.yml
├── Dockerfile
└── README.md
```

## Configuration

Edit `app/config.py` to rename the project. All other settings are in `.env`.

## Roadmap

- [X] Clan system
- [X] More leagues
- [X] Star payments
- [ ] Crypto payments
- [X] Phone verification
- [ ] Tournament bracket
- [ ] Achievements
- [ ] Lootboxes
- [ ] Party system

## License

MIT
>>>>>>> b496a48 (update readme with docker-only deployment and command tables)
