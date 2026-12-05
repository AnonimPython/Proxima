# Руководство по проекту Proxima (русский)

Последняя сверка с исходным кодом: 2026-12-04.

Это руководство описывает текущий исходный код, а не старый текст README. Здесь есть структура папок, описание каждого файла, команды, callback'и, схема базы данных, локализация, настройка, логирование и известные особенности.

Названия в документации: роль модерации здесь называется **moderator** (модератор). В текущем коде и базе значение роли всё ещё `staff`. `/make_staff` остаётся алиасом `/make_moderator`.

## Содержание

- [Обзор](#обзор)
- [Поток выполнения](#поток-выполнения)
- [Роли и доступ](#роли-и-доступ)
- [Структура проекта](#структура-проекта)
- [Файлы в корне](#файлы-в-корне)
- [Код приложения](#код-приложения)
- [Справочник команд](#справочник-команд)
- [Справочник callback](#справочник-callback)
- [Схема базы данных](#схема-базы-данных)
- [Локализация](#локализация)
- [Конфигурация](#конфигурация)
- [Логирование](#логирование)
- [Известные особенности](#известные-особенности)
- [Чек-лист сопровождения](#чек-лист-сопровождения)

## Обзор

Proxima — Telegram-бот для сообщества Standoff 2. Он отвечает за регистрацию, профили игроков, лобби, выбор карт капитанами, загрузку скриншотов результатов матчей, жалобы, кланы, предупреждения, баны, рассылки, проверку ролей, локализацию и логирование действий.

Стек:

- Python 3.11
- aiogram 3.34
- SQLModel и PostgreSQL
- Loguru для файловых логов
- python-dotenv для переменных окружения
- Docker Compose для PostgreSQL и бота

Главная точка входа: `app/main.py`.

## Поток выполнения

```text
Обновление Telegram
  -> Dispatcher
  -> ActionLoggingMiddleware
  -> один из роутеров в app/handlers
  -> помощники базы данных в app/database
  -> ответ текстом, клавиатурой, файлом или изменением в базе
```

`app/main.py` загружает `.env`, создаёт `Bot` и `Dispatcher`, подключает middleware логирования, подключает все роутеры и запускает polling.

Порядок роутеров важен, потому что aiogram проверяет их сверху вниз:

```text
start -> menu -> matches -> clans -> register_matches -> report -> rename
-> admin -> moderator -> warns -> alert -> buttons_demo
```

## Роли и доступ

Иерархия ролей определена в `app/utils/access_checker.py`:

1. `creator` — полный доступ, рассылки, управление ролями.
2. `admin` — баны, предупреждения, выдача ролей.
3. `moderator` — просмотр профилей, история предупреждений и предупреждения. В коде эта роль хранится под значением `staff`.
4. `match_checker` — зарезервировано для проверки матчей, почти не используется.
5. `player` — обычные игровые команды.

`has_role()` разрешает роль равную или выше требуемой. Отдельной роли `moderator` в базе нет; `is_moderator()` — алиас для `is_staff()`. Названия команд вроде `/make_moderator` и `/mod_ban` исторические для слоя модераторов.

## Структура проекта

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

Сгенерированные папки вроде `.git/`, `.venv/`, `__pycache__/`, `postgres_data/` и старые лог-файлы не являются исходным кодом.

## Файлы в корне

### `.env.example`

Шаблон локальной и серверной конфигурации. Содержит токен бота, Telegram ID админа, настройки PostgreSQL, ID чата жалоб и папку логов. Скопируйте его в `.env` и замените заглушки. Настоящий `.env` не коммитьте.

### `.gitignore`

Правила Git для секретов, окружений, логов, баз, загруженных файлов и файлов редакторов.

### `.dockerignore`

Не пускает `.git`, `.env`, логи, базы, документацию и локальные compose-файлы в Docker build context.

### `docker-compose.yml`

Описывает два сервиса:

- `postgres` — PostgreSQL 15 Alpine, постоянный том `postgres_data`, health check.
- `bot` — собирает локальный Dockerfile, загружает `.env`, принудительно задаёт Docker-хост и URL базы, ждёт PostgreSQL, монтирует `photo_matches` и `logs`.

### `Dockerfile`

Собирает образ бота на Python 3.11 slim, ставит зависимости для сборки psycopg2, устанавливает `requirements.txt`, копирует `app/`, создаёт рабочие папки, задаёт `PYTHONPATH=/app` и запускает `python -m app.main`.

### `requirements.txt`

Python-зависимости:

- `aiogram==3.34.0`
- `python-dotenv==1.1.1`
- `sqlmodel==0.0.25`
- `psycopg2-binary==2.9.10`
- `loguru==0.7.3`
- `aiofiles==24.1.0`
- `requests==2.32.5`

### `scripts/install.sh`

Установщик для запуска одной командой на Ubuntu и Debian. Предлагает Docker- или нативный режим и спрашивает, есть ли у пользователя панель хостинга или файловый менеджер. При наличии панели он создаёт `.env` и ждёт, пока пользователь заполнит `TELEGRAM_TOKEN` и `ADMIN_TELEGRAM_ID` там, затем проверяет значения. Без панели спрашивает оба значения в SSH. Docker-режим ставит Docker и Docker Compose, создаёт `.env`, генерирует пароль PostgreSQL и запускает Docker Compose с контейнером PostgreSQL. Нативный режим ставит системный PostgreSQL, создаёт роль и базу бота, записывает локальный host и порт в `.env`, устанавливает Python-зависимости и запускает systemd-сервис `proxima`.

### `scripts/manage.sh`

Интерактивное меню для установленного экземпляра. Показывает и редактирует `.env`, выводит файлы проекта, читает и редактирует файлы внутри репозитория, показывает логи Docker или systemd, перезапускает бота и выводит статус сервиса. Это основной способ исправить неверный токен, ID админа или пароль базы после установки.

### `database.db`

Старый игнорируемый файл SQLite. Текущий бот использует PostgreSQL, а не этот файл.

### `logs/`

Рабочие логи Loguru по категориям. Создаются автоматически.

### `photo_matches/`

Целевая папка Docker-тома для фото матчей. Рабочие данные.

## Код приложения

### `app/config.py`

Загружает `.env` и определяет `Config` плюс singleton `config`.

- `BOT_NAME` — `Proxima`.
- `GAME_NAME` — `Standoff 2`.
- `DATABASE_URL` — полный URL PostgreSQL. Если его нет, он собирается из `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` и `POSTGRES_DB`.
- `REPORT_CHAT_ID` — ID чата жалоб. Укажите реальный ID чата. Заглушка: `-1000000000000`.

При импорте модуль также печатает ASCII-баннер со ссылкой.

### `app/logger.py`

Настраивает Loguru с отдельными лог-файлами для сервера, игр, модерации, кланов и активности. Файлы ротируются ежедневно, хранятся 30 дней и сжимаются. Экспортирует готовые логгеры: `server_logger`, `game_logger`, `moderation_logger`, `clan_logger`, `activity_logger`.

### `app/main.py`

Точка входа. Загружает окружение, создаёт `Bot` и `Dispatcher`, подключает `ActionLoggingMiddleware`, включает все роутеры и запускает polling через `main()`.

### `app/common/`

Общие помощники для хендлеров.

- `buttons.py` — создаёт inline-кнопки и клавиатуры. Поддерживает `ButtonStyle`, emoji, URL, callback data и отключённые кнопки через `DisabledButton()`. Ключевые функции: `btn()`, `inline_keyboard()`.

`btn()` — центральное место для цвета и блокировки кнопок, чтобы не повторять логику `ButtonStyle` в каждом хендлере.

### `app/database/`

Слой базы данных.

- `models.py` — определяет все SQLModel-таблицы, `moscow_tz` и общий `engine`. Создаёт таблицы при импорте с 5 попытками и пытается выполнить миграцию `telegram_id` в BIGINT. Таблицы: `UsersSchema`, `GameProfilesSchema`, `WarnsSchema`, `UserStatsSchema`, `MatchPlayersSchema`, `MatchesSchema`, `FoundMatchSchema`, `ClansSchema`, `ClanMembersSchema`, `UserBansSchema`, `MatchPhotosSchema`, `ReportsSchema`, `ActionLogsSchema`.
- `users.py` — только чтение пользователей и игровых профилей. Ключевые функции: `get_user_by_telegram_id()`, `get_user_db_id()`, `get_game_profile()`, `get_nickname()`.
- `clans.py` — только чтение кланов. Ключевые функции: `get_user_clan()`, `get_clan_members_count()`.
- `action_logs.py` — пишет одно действие в `action_logs`. Ошибки логируются как warning и не ломают хендлер. Ключевая функция: `log_action()`.

Хендлеры часто используют `Session(engine)` напрямую для записи и сложных join-запросов. `users.py` и `clans.py` — простые помощники чтения.

### `app/handlers/`

Группирует хендлеры по аудитории: игроки, модераторы и админы, разработчик и демо. `main.py` импортирует их роутеры и регистрирует в фиксированном порядке.

### `app/handlers/players/`

Обычные игровые функции.

- `keyboards.py` — reply-клавиатуры для новых игроков, зарегистрированных игроков и главного меню. Тексты берутся из ключей локализации. Ключевые функции: `get_main_keyboard()`, `get_game_keyboard()`, `get_start_keyboard()`.
- `start.py` — первый контакт и регистрация. Создаёт пользователя на `/start`, выдаёт `creator` для `ADMIN_TELEGRAM_ID`, иначе `player`. Регистрация собирает телефон, Game ID, ник и подтверждение. Команды: `/start`, `/project`, `/register`. Callback'и: `confirm_registration`, `edit_registration`. Ключевые функции: `start_handler()`, `project_info()`, `command_register_handler()`, `process_phone()`, `process_phone_wrong()`, `process_game_id()`, `process_nickname()`, `confirm_registration()`, `edit_registration()`, `get_phone_keyboard()`, `get_confirmation_keyboard()`, `validate_nickname()`, `is_nickname_taken()`, `get_user_league()`.
- `menu.py` — главное меню игрока, профиль, история, демонстрационные статистика и топ, ролевой `/commands` и обработчики reply-кнопок. Команды: `/commands`, `/help`, `/support`, `/profile`, `/stats`, `/top`, `/history`. Ключевые функции: `get_level_info()`, `get_active_warns_count()`, `get_warns_text()`, `get_time_on_project()`, `build_profile_text()`, `build_commands_text()`, `commands_handler()`, `help_handler()`, `support_button_handler()`, `profile_handler()`, `stats_handler()`, `top_handler()`, `history_handler()`, `profile_button_handler()`, `lobby_button_handler()`, `stats_button_handler()`, `top_button_handler()`, `history_button_handler()`, `help_button_handler()`, `support_btn_handler()`, `register_btn_handler()`.
- `register_matches.py` — загрузка результата матча. Проверяет пользователя и игровой профиль, ищет матч, проверяет участие, принимает только фото, скачивает его в `app/photo_matches` и пишет `match_photos`. Команды: `/match_register`, `/cancel`. Callback: `cancel_registration`. Ключевые функции: `MatchRegistrationStates`, `get_cancel_keyboard()`, `start_match_registration()`, `process_match_id()`, `process_match_photo()`, `wrong_content_type()`, `cancel_registration_callback()`, `cancel_registration_command()`.
- `rename.py` — смена ника за Telegram Stars. Отправляет счёт на 500 XTR, затем принимает и проверяет новый ник. Команда: `/rename`. Платёжный обработчик: `F.successful_payment`. Ключевые функции: `RenameStates`, `rename_start()`, `rename_payment_success()`, `rename_process_nickname()`.
- `report.py` — жалобы игроков. Требует username и регистрацию, сохраняет жалобу, отправляет её в `REPORT_CHAT_ID` тему `60` и публикует кнопку принятия. Принять может только модератор, после чего жалобщику отправляется ЛС. Команда: `/report`. Callback: `accept_report:{report_id}`. Ключевые функции: `get_accept_keyboard()`, `report_player()`, `accept_report()`.

`/stats` и `/top` сейчас возвращают фиксированные демонстрационные данные. `/history` читает реальные матчи, когда может, и откатывается к `found_match.players`.

`/profile` с аргументом требует доступ модератора. Модераторы видят внутренний `user_id`, дату создания аккаунта и время на проекте. Обычный игрок видит только свой профиль.

`build_commands_text()` добавляет блок модератора только при точном значении роли модератора, а блок админа — при уровне admin и выше. Поэтому админы и создатели видят админские команды, но не видят блок модератора.

### `app/handlers/players/clans/`

Полная система кланов. Данные лежат в `clans` и `clan_members`.

- `create.py` — создание клана. Собирает имя и тег, проверяет их, создаёт клан и участие владельца. Оплата — локальная заглушка, Telegram Stars реально не списываются. Callback'и: `clan_create`, `clan_pay`, `clan_cancel`. Состояние: `ClanCreationStates`. Ключевые функции: `clan_create_start()`, `clan_create_name()`, `clan_create_tag()`, `clan_process_payment()`, `create_clan()`, `clan_cancel()`.
- `invite.py` — владелец приглашает игрока по username, Telegram ID, Game ID или нику. Приглашённый принимает или отклоняет. Callback'и: `clan_invite`, `clan_accept:{clan_id}:{target_user_id}`, `clan_decline`. Состояние: `ClanInviteStates`. Ключевые функции: `clan_invite_start()`, `clan_invite_process()`, `clan_accept_invite()`, `clan_decline_invite()`.
- `keyboards.py` — все inline-клавиатуры кланов: главное меню, подтверждение создания, приглашение, подтверждение выхода, подтверждение расформирования. Ключевые функции: `build_main_keyboard()`, `build_create_confirm_keyboard()`, `build_invite_keyboard()`, `build_leave_confirm_keyboard()`, `build_disband_confirm_keyboard()`.
- `membership.py` — выход, расформирование и исключение. Владелец не может выйти; только владелец может расформировать клан или исключить игрока. Callback'и: `clan_leave`, `clan_leave_yes`, `clan_leave_no`, `clan_disband_confirm`, `clan_disband_yes`, `clan_kick`. Состояние: `clan_kick_waiting`. Ключевые функции: `clan_leave_confirm()`, `clan_leave_execute()`, `clan_leave_cancel()`, `clan_disband_confirm()`, `clan_disband_execute()`, `clan_kick_start()`, `clan_kick_process()`.
- `menu.py` — главный экран клана, информация о клане и список участников. Команда: `/clan`. Callback'и: `clan_info`, `clan_members`. Ключевые функции: `send_clan_menu()`, `clan_command()`, `clan_info_handler()`, `clan_members_handler()`.
- `service.py` — помощники отображения текста клана и ников. Использует чтение из `app/database/clans.py`. Ключевые функции: `get_clan_owner_nickname()`, `get_player_nickname()`, `build_clan_text()`, `build_clan_menu()`.
- `states.py` — FSM-состояния для создания клана, приглашений и ввода ника для исключения: `CLAN_KICK_WAITING`, `ClanCreationStates`, `ClanInviteStates`.

Папка кланов также собирает и экспортирует общий `router`. `/clan` требует зарегистрированного пользователя с `user_id` в базе.

### `app/handlers/players/matches/`

Лобби в памяти, выбор капитанов, баны карт и создание матча. Состояние лобби и выбора карт теряется при перезапуске бота.

- `bans.py` — проверяет активные баны лобби и записывает короткие баны за выход. Ключевые функции: `is_user_banned()`, `ban_user()`.
- `constants.py` — размеры лобби и пул карт. Лобби `1`–`4` на 10 игроков, лобби `5` на 4 игрока. Имена: `LOBBY_CONFIG`, `MAPS`.
- `keyboards.py` — список лобби, кнопка выхода и клавиатура банов карт для капитанов. Заполненные лобби используют отключённые кнопки. Ключевые функции: `build_leave_keyboard()`, `build_lobby_list_keyboard()`, `build_captain_map_keyboard()`.
- `lobby.py` — показывает лобби, выполняет вход, выход, обновляет сообщения лобби, выбирает капитанов при заполнении и запускает выбор карт. Команда: `/lobby`. Callback'и: `join_lobby_{n}`, `leave_lobby_{n}`, `lobby_full_{n}`. Ключевые функции: `update_lobby_messages()`, `update_lobby_list()`, `lobby_handler()`, `handle_lobby_full()`, `handle_lobby_join()`, `handle_leave_lobby()`.
- `map_selection.py` — выбор карт капитанами и создание матча. Создаёт записи `matches` и `found_match`, делит команды и сообщает финальную карту. Callback: `ban_map_{lobby_number}:{map_name}`. Ключевые функции: `start_map_selection()`, `show_map_selection_interface()`, `handle_map_ban()`, `finish_map_selection()`.
- `state.py` — словари в памяти для активных лобби и выбора карт: `active_lobbies`, `map_selections`, `get_lobby_player_count()`.

Выход из заполненного лобби создаёт бан на 1 минуту через `UserBansSchema`. Повторное использование `/lobby`, когда игрок уже в лобби, сначала убирает его из старого лобби.

Когда лобби заполнено, случайно выбираются два капитана. Капитаны по очереди банят карты. Когда остаётся одна карта, создаётся матч и показываются обе команды.

### `app/handlers/staff/`

Модерация и администрирование: предупреждения, баны, разбаны, списки банов, выдача ролей и рассылки создателя.

- `admin.py` — админские команды. Выдаёт роль модератора, перманентные и временные баны, разбаны, список активных банов и историю банов. Имеет собственный `ban_user()`. Команды: `/make_me_admin`, `/make_moderator`, `/make_staff`, `/permaban`, `/admin_ban`, `/unban`, `/banlist`, `/banhistory`. Ключевые функции: `ban_user()`, `make_me_admin()`, `make_staff_command()`, `permaban_command()`, `admin_ban_command()`, `unban_command()`, `banlist_command()`, `banhistory_command()`.
- `alert.py` — рассылка только для создателя всем пользователям из таблицы `users`. Обновляет прогресс каждые 10 успешных отправок. Команда: `/alert`. Ключевая функция: `alert_command()`.
- `moderator.py` — команды с историческими названиями модератора. `/mod_ban` и `/mod_unban` доступны только админам. `/mod_warn` доступен модераторам и выше и пишет строку в `user_bans` с типом `warning`. Команды: `/mod_ban`, `/mod_warn`, `/mod_unban`. Ключевые функции: `ban_user()`, `mod_ban_command()`, `mod_warn_command()`, `mod_unban_command()`.
- `warns.py` — система предупреждений через таблицу `warns`. Админы выдают и снимают предупреждения. Лимит зависит от лиги и вызывает автобан на 6 часов. `/warns` показывает историю; причины видны только модераторам и админам. Команды: `/warn`, `/unwarn`, `/warns`. Ключевые функции: `LEAGUE_LIMITS`, `get_league_limit()`, `get_player_nickname()`, `auto_ban_for_warn_limit()`, `warn_command()`, `unwarn_command()`, `warns_info_command()`.

`/make_staff` и `/make_moderator` — алиасы, обе выставляют роль `staff` в коде. Текст успеха всё ещё говорит «модератор», потому что используется старый ключ локализации.

`/mod_warn` не использует таблицу `warns` и не запускает лимиты предупреждений. Он пишет в `user_bans` с `ban_type="warning"` и `is_active=False`.

### `app/handlers/dev/`

Неигровые команды для проверки интерфейса и возможностей библиотеки.

- `buttons_demo.py` — отправляет демо-сообщение с primary, success, danger, отключённой и URL-кнопками. Отвечает на нажатия callback. Команда: `/buttons`. Callback: `btn:*`. Ключевые функции: `show_buttons()`, `on_button()`.

`/buttons` не имеет проверки доступа. Это служебная и демонстрационная команда.

### `app/localization/`

Загружает JSON-каталоги текстов, хранит переводы и предоставляет `translate()` и `t()` для хендлеров и клавиатур.

- `ru.json` — русский каталог текстов. Вложенный JSON с 298 конечными ключами.
- `en.json` — английский каталог текстов. Та же структура и число ключей, что в `ru.json`.

Загрузчик локализации сканирует эту папку на `*.json`, использует имя файла как код языка и загружает все каталоги в `TRANSLATIONS`. Он также предоставляет `load_translations()`, `set_user_language()`, `get_user_language()`, `t()`, `translate`, `set_language` и `get_language`.

Хотя `en.json` существует, `t()` жёстко задаёт русский язык, а `get_user_language()` всегда возвращает русский. Английские тексты загружаются, но не выбираются во время работы, пока не изменена логика языка.

### `app/middlewares/`

Сквозная логика вокруг каждого обновления.

- `logging.py` — логирует команды, текстовые сообщения и callback в Loguru и SQL. Запись в SQL идёт через `asyncio.to_thread()`, чтобы не блокировать event loop. Всегда передаёт обновление следующему хендлеру. Класс: `ActionLoggingMiddleware`.

Middleware классифицирует текст, начинающийся с `/`, как `command`, остальной текст как `message`, а нажатия inline-кнопок как `callback`.

### `app/utils/`

Общая логика проверки доступа и поиска пользователей.

- `access_checker.py` — определяет иерархию ролей, проверяет роли, право выдачи ролей, право бана и ищет пользователей. Имена: `ROLE_HIERARCHY`, `has_role()`, `is_creator()`, `is_admin()`, `is_staff()`, `is_moderator()`, `is_match_checker()`, `can_manage_roles()`, `can_ban_user()`, `find_user_by_identifier()`.

Порядок поиска в `find_user_by_identifier()`:

1. Если ввод состоит из цифр: `users.telegram_id`, затем `game_profiles.game_id`.
2. Иначе: убрать `@`, искать `users.username`, затем `game_profiles.nickname`.

Истории username нет. Если игрок убрал или сменил username, старые username не находятся, если они не совпадают с ником или не сохранены отдельно.

### `app/services/` и `app/static/`

- `app/services/` — пустая зарезервированная папка для будущего сервисного слоя.
- `app/static/` — пустая зарезервированная папка для статических файлов.

Сейчас из этих папок не импортируется ни один файл.

### Рабочие папки

- `app/photo_matches/` — папка загрузки по умолчанию для `register_matches.py`, если бот запущен из корня проекта. Содержит скачанные скриншоты матчей.
- `photo_matches/` — целевая папка Docker-тома. Compose монтирует её в `/app/photo_matches`.
- `logs/` — вывод Loguru. Подпапки: `server`, `game`, `moderation`, `clan`, `activity`.

Есть расхождение путей между кодом и Docker-томом. Код пишет в `app/photo_matches` относительно рабочей директории. В Docker рабочая директория `/app`, поэтому код пишет в `/app/app/photo_matches`, а Compose монтирует `/app/photo_matches`. Поэтому загруженные фото могут не сохраняться в смонтированном томе.

## Справочник команд

Доступ основан на текущем коде, а не только на тексте, который показывает `/commands`.

### `/start`

- Доступ: все.
- Файл: `app/handlers/players/start.py`.
- Что делает: создаёт Telegram-пользователя при первом контакте, выдаёт `creator` для `ADMIN_TELEGRAM_ID`, иначе `player`, и показывает нужное меню.
- Особенности: первый `/start` — основной способ создать аккаунт.

### `/project`

- Доступ: все.
- Файл: `app/handlers/players/start.py`.
- Что делает: показывает информацию о проекте.

### `/register`

- Доступ: все, у кого есть Telegram username.
- Файл: `app/handlers/players/start.py`.
- Что делает: запускает регистрацию профиля и собирает телефон, Game ID, ник и подтверждение.
- Особенности: после подтверждения создаёт игровой профиль и начальную строку статистики.

### `/profile`

- Доступ: все для себя; модератор и выше для другого игрока.
- Файл: `app/handlers/players/menu.py`.
- Что делает: показывает свой профиль или профиль игрока по идентификатору.
- Особенности: модераторы видят внутренний `user_id`, дату создания аккаунта и время на проекте.

### `/commands`

- Доступ: все.
- Файл: `app/handlers/players/menu.py`.
- Что делает: показывает список команд по роли.
- Особенности: текст жёстко зашит на русском и в нескольких местах отличается от реального набора команд.

### `/help`

- Доступ: все.
- Файл: `app/handlers/players/menu.py`.
- Что делает: показывает локализованную помощь и главную клавиатуру.

### `/support`

- Доступ: все.
- Файл: `app/handlers/players/menu.py`.
- Что делает: показывает контакты поддержки.

### `/stats`

- Доступ: все.
- Файл: `app/handlers/players/menu.py`.
- Что делает: показывает демонстрационный экран статистики.
- Особенности: текущие данные фиксированные, демонстрационные.

### `/top`

- Доступ: все.
- Файл: `app/handlers/players/menu.py`.
- Что делает: показывает демонстрационный рейтинг.
- Особенности: текущие данные фиксированные, демонстрационные.

### `/history`

- Доступ: все.
- Файл: `app/handlers/players/menu.py`.
- Что делает: показывает последние матчи из базы.
- Особенности: читает реальные матчи, когда может, и откатывается к `found_match.players`.

### `/lobby`

- Доступ: все, кроме забаненных за выход из заполненного лобби.
- Файл: `app/handlers/players/matches/lobby.py`.
- Что делает: показывает лобби, выполняет вход или выход, обновляет сообщения лобби, выбирает капитанов при заполнении и запускает выбор карт.
- Особенности: состояние лобби в памяти и теряется при перезапуске. Выход из заполненного лобби создаёт бан на 1 минуту.

### `/match_register`

- Доступ: зарегистрированный игрок с игровым профилем.
- Файл: `app/handlers/players/register_matches.py`.
- Что делает: спрашивает ID матча и принимает скриншот результата для матча, в котором игрок участвовал.
- Особенности: принимает только фото и пишет `match_photos`.

### `/cancel`

- Доступ: игрок внутри регистрации результата матча.
- Файл: `app/handlers/players/register_matches.py`.
- Что делает: отменяет регистрацию результата матча.

### `/report`

- Доступ: зарегистрированный игрок с Telegram username.
- Файл: `app/handlers/players/report.py`.
- Что делает: сохраняет жалобу, отправляет её в тему чата жалоб и публикует кнопку принятия.
- Особенности: принять может только модератор, после чего жалобщику отправляется ЛС.

### `/rename`

- Доступ: зарегистрированный игрок с игровым профилем.
- Файл: `app/handlers/players/rename.py`.
- Что делает: покупает смену ника за 500 Telegram Stars, затем принимает и проверяет новый ник.
- Особенности: использует реальный счёт Telegram Stars.

### `/clan`

- Доступ: зарегистрированный пользователь.
- Файл: `app/handlers/players/clans/menu.py`.
- Что делает: открывает управление кланом.
- Особенности: создание использует локальную заглушку оплаты и не списывает Telegram Stars.

### `/profile <идентификатор>`

- Доступ: модератор и выше.
- Файл: `app/handlers/players/menu.py`.
- Что делает: смотрит расширенный профиль другого игрока.

### `/mod_warn <идентификатор> <причина>`

- Доступ: модератор и выше.
- Файл: `app/handlers/staff/moderator.py`.
- Что делает: выдаёт предупреждение через таблицу `user_bans`.
- Особенности: не использует таблицу `warns` и не запускает лимиты предупреждений.

### `/warns <идентификатор>`

- Доступ: задумано для модераторов и выше; в текущем коде нет явной проверки.
- Файл: `app/handlers/staff/warns.py`.
- Что делает: показывает историю предупреждений.
- Особенности: причины видны только модераторам и админам.

### `/make_moderator <идентификатор>`

- Доступ: админ и выше.
- Файл: `app/handlers/staff/admin.py`.
- Что делает: выставляет целевому пользователю роль модератора.
- Особенности: `/make_staff` — алиас. Команда не проверяет текущую роль цели.

### `/permaban <идентификатор> <причина>`

- Доступ: админ и выше.
- Файл: `app/handlers/staff/admin.py`.
- Что делает: перманентно банит пользователя ниже по иерархии.

### `/admin_ban <идентификатор> <время> <причина>`

- Доступ: админ и выше.
- Файл: `app/handlers/staff/admin.py`.
- Что делает: временно банит пользователя ниже по иерархии.
- Единицы времени: `m`, `h`, `d`.

### `/unban <username>`

- Доступ: админ и выше.
- Файл: `app/handlers/staff/admin.py`.
- Что делает: снимает все активные баны по username.

### `/banlist`

- Доступ: админ и выше.
- Файл: `app/handlers/staff/admin.py`.
- Что делает: показывает активные баны.

### `/banhistory <идентификатор>`

- Доступ: админ и выше.
- Файл: `app/handlers/staff/admin.py`.
- Что делает: показывает до 10 последних банов пользователя.

### `/mod_ban <идентификатор> <время> <причина>`

- Доступ: админ и выше.
- Файл: `app/handlers/staff/moderator.py`.
- Что делает: временный бан с лимитами по единицам.
- Лимиты: `m` до 1440, `h` и `d` до 10080 минут.

### `/mod_unban <идентификатор>`

- Доступ: админ и выше.
- Файл: `app/handlers/staff/moderator.py`.
- Что делает: снимает активные баны, выданные этим же админом.

### `/warn <идентификатор> <причина>`

- Доступ: админ и выше.
- Файл: `app/handlers/staff/warns.py`.
- Что делает: добавляет предупреждение на 7 дней.
- Особенности: достижение лимита лиги вызывает автобан на 6 часов.

### `/unwarn <идентификатор>`

- Доступ: админ и выше.
- Файл: `app/handlers/staff/warns.py`.
- Что делает: снимает самое старое активное предупреждение.

### `/make_me_admin`

- Доступ: только Telegram ID из `ADMIN_TELEGRAM_ID`.
- Файл: `app/handlers/staff/admin.py`.
- Что делает: выставляет вызывающему роль `admin`.

### `/alert <текст>`

- Доступ: только создатель.
- Файл: `app/handlers/staff/alert.py`.
- Что делает: отправляет рассылку всем пользователям в базе.

### `/buttons`

- Доступ: без проверки.
- Файл: `app/handlers/dev/buttons_demo.py`.
- Что делает: показывает демо цветных, отключённых и URL-кнопок.

### Особенности списка команд

- `/commands` жёстко написан на русском и не использует JSON-локализацию.
- `/commands` показывает `/make_admin`, но реальная команда — `/make_me_admin`.
- `/commands` не показывает `/make_me_admin`, `/mod_ban` и `/mod_unban` в блоке создателя.
- `/commands` показывает блок модератора только для точного значения роли, а не для админов.
- У `/warns` в коде нет явной проверки доступа, хотя список команд подаёт её как функцию модераторов и админов.

## Справочник callback

### Регистрация и загрузка матчей

- `confirm_registration` — подтверждает регистрацию и создаёт игровой профиль и строку статистики. Файл: `app/handlers/players/start.py`.
- `edit_registration` — возвращает к вводу ника во время регистрации. Файл: `app/handlers/players/start.py`.
- `cancel_registration` — отменяет загрузку результата матча. Файл: `app/handlers/players/register_matches.py`.

### Жалобы

- `accept_report:{report_id}` — модератор принимает жалобу и отправляет ЛС жалобщику. Файл: `app/handlers/players/report.py`.

### Кланы

- `clan_create` — начинает создание клана. Файл: `app/handlers/players/clans/create.py`.
- `clan_pay` — заглушка оплаты и создание клана. Файл: `app/handlers/players/clans/create.py`.
- `clan_cancel` — отменяет создание клана. Файл: `app/handlers/players/clans/create.py`.
- `clan_info` — показывает информацию о клане. Файл: `app/handlers/players/clans/menu.py`.
- `clan_members` — показывает список участников клана. Файл: `app/handlers/players/clans/menu.py`.
- `clan_invite` — начинает приглашение в клан. Файл: `app/handlers/players/clans/invite.py`.
- `clan_accept:{clan_id}:{target_user_id}` — принимает приглашение в клан. Файл: `app/handlers/players/clans/invite.py`.
- `clan_decline` — отклоняет приглашение в клан. Файл: `app/handlers/players/clans/invite.py`.
- `clan_leave` — запрашивает подтверждение выхода. Файл: `app/handlers/players/clans/membership.py`.
- `clan_leave_yes` — выходит из клана. Файл: `app/handlers/players/clans/membership.py`.
- `clan_leave_no` — отменяет выход и открывает меню клана. Файл: `app/handlers/players/clans/membership.py`.
- `clan_disband_confirm` — запрашивает подтверждение расформирования. Файл: `app/handlers/players/clans/membership.py`.
- `clan_disband_yes` — расформировывает клан и удаляет всех участников. Файл: `app/handlers/players/clans/membership.py`.
- `clan_kick` — начинает исключение участника. Файл: `app/handlers/players/clans/membership.py`.

### Лобби и карты

- `join_lobby_{n}` — войти в лобби номер `n`. Файл: `app/handlers/players/matches/lobby.py`.
- `leave_lobby_{n}` — выйти из лобби номер `n`. Файл: `app/handlers/players/matches/lobby.py`.
- `lobby_full_{n}` — показать уведомление «лобби заполнено». Файл: `app/handlers/players/matches/lobby.py`.
- `ban_map_{lobby}:{map}` — забанить карту во время выбора карт. Файл: `app/handlers/players/matches/map_selection.py`.

### Демо-кнопки

- `btn:*` — демо-callback для примера кнопок. Файл: `app/handlers/dev/buttons_demo.py`.

## Схема базы данных

Все таблицы определены в `app/database/models.py`. Используется PostgreSQL через `DATABASE_URL`. Таблицы создаются автоматически при импорте с повторными попытками.

### `users`

Запись Telegram-пользователя и роли.

Ключевые колонки: `user_id`, `telegram_id`, `username`, `first_name`, `last_name`, `phone_number`, `role`, `league`, `is_banned`.

### `game_profiles`

Игровой ник, Game ID, уровень, опыт, лига и игры.

Ключевые колонки: `game_profile_id`, `user_id`, `nickname`, `game_id`, `level`, `experience`, `league`, `total_games`.

### `warns`

Нормальные записи предупреждений со сроком.

Ключевые колонки: `warn_id`, `user_id`, `warned_by`, `reason`, `warned_at`, `expires_at`, `is_active`.

### `user_statistics`

Статистика игрока.

Ключевые колонки: `stats_id`, `user_id`, `profile_id`, `kills`, `deaths`, `kd_ratio`, `wins`, `losses`, `win_rate`.

### `match_players`

Игроки матча и их статистика.

Ключевые колонки: `match_player_id`, `match_id`, `user_id`, `kills`, `deaths`, `assists`.

### `matches`

Созданные матчи.

Ключевые колонки: `match_id`, `map_name`, `status`, `game_created_at`, `finished_at`, `lobby_id`.

### `found_match`

Снимок лобби и список игроков для завершённого матча.

Ключевые колонки: `lobby_id`, `players`, `max_players`, `current_players`, `status`, `match_id`.

### `clans`

Запись клана.

Ключевые колонки: `clan_id`, `name`, `tag`, `owner_id`, `members_count`.

### `clan_members`

Участие в клане.

Ключевые колонки: `member_id`, `clan_id`, `user_id`, `role`, `joined_at`.

### `user_bans`

Баны, предупреждения из `/mod_warn` и автобаны.

Ключевые колонки: `ban_id`, `user_id`, `banned_by`, `ban_type`, `reason`, `duration_minutes`, `is_active`, `unbanned_at`.

### `match_photos`

Загруженные скриншоты результатов матчей.

Ключевые колонки: `photo_id`, `match_id`, `user_id`, `photo_path`, `status`.

### `reports`

Жалобы игроков.

Ключевые колонки: `report_id`, `reporter_id`, `reporter_username`, `accused_identifier`, `reason`, `status`, `accepted_by`.

### `action_logs`

Каждая записанная команда, сообщение и callback.

Ключевые колонки: `log_id`, `telegram_id`, `username`, `action_type`, `details`, `created_at`.

`moscow_tz` — это `Europe/Moscow`, используется для времени по умолчанию.

`database.db` в корне проекта — старый файл SQLite, текущий код его не использует.

## Локализация

### Как это работает

1. Загрузчик локализации сканирует `app/localization/` на `*.json`.
2. Имя файла становится кодом языка: `ru.json` → `ru`, `en.json` → `en`.
3. Все каталоги загружаются в `TRANSLATIONS` один раз, при импорте.
4. `t(key, user_id=None, lang=None, **kwargs)` ищет вложенный ключ, разбивая его по точкам.
5. Если ключ не найден, `t()` возвращает сам ключ. Так пропущенный перевод виден как сырой ключ.
6. Если значение — строка и переданы `kwargs`, `t()` вызывает Python `str.format(**kwargs)`.
7. Если форматирование падает с `KeyError`, возвращается исходный шаблон.
8. `translate` — алиас для `t`. `set_language` и `get_language` — алиасы для функций языка.
9. Сейчас `t()` жёстко задаёт русский язык, а `get_user_language()` всегда возвращает русский. `USER_LANGUAGES` существует, но для реального выбора языка пока не используется.

### Структура JSON

Ключи — вложенные объекты. Путь в Python соединяется точками.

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

### Как добавить новый текст

1. Выберите стабильный вложенный ключ, например `clans.new_feature_title`.
2. Добавьте тот же ключ в `ru.json` и `en.json`.
3. Соблюдайте валидный JSON: двойные кавычки, запятые, без запятой после последнего элемента.
4. Используйте именованные плейсхолдеры: `{nickname}`, `{count}`, `{time}`.
5. Не используйте `{}` ни для чего, кроме плейсхолдеров, потому что текст передаётся в `str.format`.
6. HTML-теги используйте только если сообщение отправляется с `parse_mode="HTML"`. Бот ставит HTML режимом по умолчанию.
7. Экранируйте пользовательские значения, если вставляете их в HTML. В коде часто вставляются сырые значения, поэтому осторожно с `<`, `>` и `&`.
8. Используйте ключ в Python:

```python
from app.localization import translate

text = translate("clans.new_feature_title", telegram_id)
text = translate("clans.new_feature_count", telegram_id, count=5)
```

9. Перезапустите бота после правки JSON. Переводы загружаются только при импорте; горячей перезагрузки нет.

### Как использовать текст в клавиатурах

Reply- и inline-клавиатуры тоже используют `translate()`. В конструкторах клавиатур часто нет `telegram_id`, поэтому второй аргумент не передаётся.

```python
KeyboardButton(text=translate("keyboard.profile"))
builder.button(text=translate("clans.invite_btn"), callback_data="clan_invite")
```

Если хендлер ловит текст reply-кнопки, добавьте все языковые варианты в фильтр.

```python
@router.message(F.text.in_(["📊 Профиль", "📊 Profile", "📊 Мой профиль"]))
```

### Как добавить новый язык

1. Создайте `app/localization/xx.json` с той же структурой, что у `ru.json`.
2. Файл автоматически загрузится в `TRANSLATIONS["xx"]`.
3. Измените `t()`, чтобы он выбирал язык, а не жёстко ставил русский.
4. Измените `get_user_language()` и `set_user_language()`, чтобы читать и сохранять реальный язык пользователя.
5. Если язык хранится в базе, добавьте колонку или таблицу и обновляйте её при действиях пользователя.
6. Перезапустите бота и проверьте пропущенные ключи. Пропущенный ключ возвращается как сам ключ.

### Частые ошибки локализации

- Править только один JSON. Добавляйте ключ во все языковые файлы.
- Разный уровень вложенности в `en.json` и `ru.json`. Держите одинаковый путь ключа.
- Забыли передать значение плейсхолдера. `str.format` может вызвать `KeyError` и вернуть сырой шаблон.
- Использование `{` или `}` как обычного текста. Экранируйте как `{{` и `}}` или избегайте их.
- Ожидание, что английский заработает сам. Текущий код принудительно использует русский.
- Правка JSON на работающем боте. Перезапустите бота.
- Невалидный JSON. Проверяйте файл после правки.

## Конфигурация

Переменные окружения читаются из `.env`. Держите значения в двойных кавычках, как в `.env.example`; загрузчики убирают кавычки при чтении.

- `TELEGRAM_TOKEN` — токен бота для aiogram.
- `ADMIN_TELEGRAM_ID` — Telegram ID, который становится `creator` при первом `/start` и может использовать `/make_me_admin`.
- `DATABASE_URL` — полная строка подключения к PostgreSQL. Если нет, собирается из значений `POSTGRES_*`.
- `POSTGRES_USER` — пользователь PostgreSQL для fallback-URL и Docker Compose.
- `POSTGRES_PASSWORD` — пароль PostgreSQL.
- `POSTGRES_HOST` — хост PostgreSQL.
- `POSTGRES_PORT` — порт PostgreSQL.
- `POSTGRES_DB` — имя базы PostgreSQL.
- `REPORT_CHAT_ID` — ID чата жалоб. Укажите реальный ID чата. Заглушка: `-1000000000000`.
- `CHAT_ID_SPEAKING` — читается в `start.py`, но не используется реальным хендлером. Старая тестовая заглушка.
- `LOG_DIR` — папка логов. По умолчанию `logs`.

`Config.BOT_NAME` — `Proxima`, `Config.GAME_NAME` — `Standoff 2`. Меняйте их в `app/config.py`, если проект переименовывается.

Docker Compose принудительно задаёт `POSTGRES_HOST=postgres`, `POSTGRES_PORT=5432` и Docker-специфичный `DATABASE_URL` для сервиса бота. Нативные установки должны использовать `POSTGRES_HOST=127.0.0.1` и локальный порт PostgreSQL.

## Логирование

- `app/logger.py` создаёт отдельный лог-файл на категорию: `server`, `game`, `moderation`, `clan`, `activity`.
- Файлы ротируются ежедневно, хранятся 30 дней и сжимаются.
- `ActionLoggingMiddleware` пишет каждую команду, текстовое сообщение и callback в Loguru и в `action_logs`.
- Запись в SQL выполняется через `asyncio.to_thread()`.
- Если запись в SQL упала, `log_action()` пишет warning, а Telegram-хендлер продолжает работу.

Старые логи могут упоминать MongoDB. Это исторические данные; текущий код MongoDB не использует.

## Известные особенности

- `en.json` существует, но runtime всегда использует русский.
- `/commands` жёстко зашит и отличается от реальных команд: показывает `/make_admin`, хотя реальная команда — `/make_me_admin`.
- `/commands` не показывает блок модератора админам, только точному значению роли модератора.
- У `/warns` нет явной проверки доступа.
- `/mod_ban` и `/mod_unban` лежат в `moderator.py`, но доступны только админам.
- `/mod_warn` пишет в `user_bans`, а не в `warns`, и не запускает лимиты предупреждений.
- `/stats` и `/top` возвращают демонстрационные данные.
- Создание клана использует заглушку оплаты и не списывает Telegram Stars.
- `/rename` использует реальный счёт Telegram Stars на 500 XTR.
- Состояние лобби и выбора карт в памяти и теряется при перезапуске.
- Фото матчей сохраняются в `app/photo_matches`, что может не совпадать с путём Docker-тома.
- `/make_moderator` не проверяет текущую роль цели и может выставить роль модератора любому найденному пользователю.
- `can_manage_roles()` существует, но не используется командами выдачи ролей.
- `database.db` — старый файл SQLite, текущий PostgreSQL-код его не использует.
- `app/services/` и `app/static/` — пустые зарезервированные папки.

## Чек-лист сопровождения

1. Добавляйте или меняйте текст сразу в `app/localization/ru.json` и `app/localization/en.json`.
2. Перезапускайте бота, чтобы переводы перезагрузились.
3. Если добавляете команду, создайте хендлер, импортируйте его роутер в `app/main.py` и зарегистрируйте в правильном порядке.
4. Добавляйте таблицу базы только в `app/database/models.py`.
5. Для поиска игроков модераторами используйте `find_user_by_identifier()`, а не только `@username`.
6. Используйте `telegram_id` как стабильный идентификатор пользователя.
7. Проверяйте с обычным аккаунтом, аккаунтом модератора и админ-аккаунтом.
8. После тестов смотрите `logs/activity` и `action_logs`.
