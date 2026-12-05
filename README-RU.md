# Proxima Telegram Bot

Telegram-бот для сообщества Standoff 2: регистрация, профили, поиск матчей, баны карт, скриншоты результатов, жалобы, кланы, предупреждения, баны, рассылки, роли, локализация и логи действий.

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![Aiogram](https://img.shields.io/badge/Aiogram-3.x-green.svg)
![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

**Документация:** [Руководство по проекту (русский)](PROJECT_GUIDE_RU.md) | [Project guide (English)](PROJECT_GUIDE_EN.md)

## Содержание

- [Возможности](#возможности)
- [Требования](#требования)
- [Установка](#установка)
- [Настройка](#настройка)
- [Команды](#команды)
- [Обслуживание](#обслуживание)
- [Решение проблем](#решение-проблем)
- [Документация](#документация)
- [Лицензия](#лицензия)

## Возможности

- Регистрация игроков и профили
- Лобби для поиска матчей с банами карт капитанами
- Загрузка скриншотов результатов матчей
- Статистика игроков, история матчей и экран рейтинга
- Создание кланов, приглашения, состав и расформирование
- Жалобы игроков с принятием модератором
- Система предупреждений и банов
- Управление ролями
- Рассылки от создателя
- Русский и английский JSON-каталоги текстов
- PostgreSQL, модели SQLModel и логирование действий
- Развёртывание через Docker Compose

Порядок ролей в этой документации: `creator > admin > moderator > match_checker > player`.

В текущем коде роль модератора хранится как `staff`. В документации она называется **moderator**; `/make_staff` оставлен как алиас `/make_moderator`.

## Требования

Для Docker-способов:

- Linux-сервер или любая машина с Docker Engine 24+
- Docker Compose v2
- Токен Telegram-бота от [@BotFather](https://t.me/BotFather)
- Числовой Telegram ID для аккаунта создателя

Для нативного способа:

- Ubuntu 24.04+ или Debian 12+
- Python 3.11+
- PostgreSQL 14+
- Git

## Установка

### Способ 1: одна команда на Ubuntu или Debian

Установщик поддерживает только Ubuntu и Debian. Для нативного режима используйте Ubuntu 24.04+ или Debian 12+, чтобы системный Python был 3.11 или новее.

```bash
git clone https://github.com/AnonimPython/Proxima.git && cd Proxima && bash scripts/install.sh
```

Установщик спросит, использовать Docker или нативный режим. Ещё он спросит, есть ли у вас панель хостинга или файловый менеджер. Если есть, он создаст `.env` и подождёт, пока вы заполните `TELEGRAM_TOKEN` и `ADMIN_TELEGRAM_ID` в панели, затем проверит их и продолжит. Если панели нет, он спросит оба значения в SSH.

Docker-режим:

- Ставит Docker и Docker Compose v2, если их нет.
- Запускает PostgreSQL в контейнере.
- Собирает образ бота и запускает бота.

Нативный режим:

- Ставит PostgreSQL, Python и пакеты для виртуального окружения.
- Запускает PostgreSQL и создаёт базу и пользователя бота.
- Записывает в `.env` `POSTGRES_HOST=127.0.0.1` и локальный порт PostgreSQL.
- Создаёт `.venv`, ставит `requirements.txt` и запускает systemd-сервис `proxima`.

Оба режима:

- Создают `.env` из `.env.example`.
- Генерируют пароль PostgreSQL.
- Спрашивают токен Telegram-бота и Telegram ID админа в SSH или через панель.
- Показывают оба значения при вводе, чтобы их можно было проверить.
- После ввода ещё раз показывают сохранённые значения.
- Записывают оба значения в `.env` и показывают статус и команду для просмотра логов.

Чтобы пропустить выбор режима, передайте `--docker` или `--native`:

```bash
bash scripts/install.sh --docker
bash scripts/install.sh --native
```

### Способ 2: Docker Compose вручную

Этот способ подойдёт, если Docker уже установлен.

```bash
git clone https://github.com/AnonimPython/Proxima.git
cd Proxima
cp .env.example .env
nano .env
docker compose up -d --build
```

Минимально заполните в `.env`:

```dotenv
TELEGRAM_TOKEN="your_bot_token_here"
ADMIN_TELEGRAM_ID="123456789"
POSTGRES_USER="proxima"
POSTGRES_PASSWORD="change_me"
POSTGRES_DB="proxima_db"
POSTGRES_HOST="postgres"
POSTGRES_PORT="5432"
```

Держите значения в кавычках. `python-dotenv` и Docker Compose убирают кавычки при чтении. `docker compose` читает `.env` автоматически. Не коммитьте настоящий `.env`.

Если Docker ещё не установлен на Ubuntu или Debian:

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```

После `usermod` выйдите из сессии и войдите снова либо используйте `sudo docker compose`, пока изменение группы не применится.

### Способ 3: нативный Linux без Docker (Ubuntu/Debian)

Этот способ запускает бота напрямую через Python и локальный PostgreSQL. Используйте Ubuntu 24.04+ или Debian 12+, чтобы системный Python был 3.11 или новее.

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

Для нативного PostgreSQL укажите в `.env` `POSTGRES_HOST=127.0.0.1` и `POSTGRES_PORT=5432`. Если в системе Python старше 3.11, сначала установите более новый Python или используйте Docker.

#### Нативный чек-лист

1. Установите Git, Python 3.11+ и PostgreSQL.
2. Создайте пользователя и базу PostgreSQL.
3. Клонируйте репозиторий.
4. Создайте виртуальное окружение и установите `requirements.txt`.
5. Скопируйте `.env.example` в `.env`.
6. Заполните `TELEGRAM_TOKEN`, `ADMIN_TELEGRAM_ID` и значения `POSTGRES_*`.
7. Запустите бота командой `python -m app.main`.

Для постоянной работы на сервере запускайте команду через systemd, supervisor или другой менеджер процессов. Docker-способы уже перезапускают контейнеры автоматически.

## Настройка

Все рабочие настройки читаются из `.env`. Держите значения в двойных кавычках, как в `.env.example`; это защищает от проблем с пробелами, `#` и другими спецсимволами.

- `TELEGRAM_TOKEN` — токен бота от BotFather. Обязательно.
- `ADMIN_TELEGRAM_ID` — Telegram ID, который становится `creator` при первом `/start`. Обязательно.
- `POSTGRES_USER` — пользователь PostgreSQL.
- `POSTGRES_PASSWORD` — пароль PostgreSQL.
- `POSTGRES_DB` — имя базы PostgreSQL.
- `POSTGRES_HOST` — `postgres` для Docker Compose и `127.0.0.1` для нативного PostgreSQL.
- `POSTGRES_PORT` — `5432` для Docker Compose и обычно `5432` для нативного PostgreSQL.
- `DATABASE_URL` — необязательная полная строка подключения. Переопределяет значения `POSTGRES_*`.
- `REPORT_CHAT_ID` — ID чата для жалоб.
- `LOG_DIR` — папка логов. По умолчанию `logs`.

`BOT_NAME` и `GAME_NAME` задаются в `app/config.py`.

## Команды

Доступ к командам основан на текущем коде, а не только на тексте, который показывает `/commands`.

### Команды игроков

- `/start` — создать пользователя при первом контакте или показать меню вернувшегося игрока.
- `/project` — показать информацию о проекте.
- `/register` — начать регистрацию профиля: телефон, Game ID, ник и подтверждение.
- `/profile` — показать свой профиль.
- `/commands` — показать список команд по роли.
- `/help` — показать локализованную помощь и главную клавиатуру.
- `/support` — показать контакты поддержки.
- `/stats` — показать демонстрационный экран статистики.
- `/top` — показать демонстрационный рейтинг.
- `/history` — показать последние матчи из базы.
- `/lobby` — показать лобби, войти или выйти и запустить игровой сценарий.
- `/match_register` — загрузить скриншот результата матча, в котором вы играли.
- `/cancel` — отменить регистрацию результата матча.
- `/report <идентификатор> <причина>` — отправить жалобу в чат жалоб.
- `/rename` — купить смену ника за 500 Telegram Stars.
- `/clan` — открыть управление кланом.

### Команды модераторов

- `/profile <идентификатор>` — посмотреть расширенный профиль другого игрока.
- `/mod_warn <идентификатор> <причина>` — выдать предупреждение через таблицу `user_bans`.
- `/warns <идентификатор>` — показать историю предупреждений. В текущем коде нет явной проверки доступа, но команда задумана для модераторов и админов.

### Команды админов

- `/make_moderator <идентификатор>` — выдать пользователю роль модератора. Алиас: `/make_staff`.
- `/permaban <идентификатор> <причина>` — перманентно забанить пользователя ниже по иерархии.
- `/admin_ban <идентификатор> <время> <причина>` — временно забанить пользователя ниже по иерархии. Единицы времени: `m`, `h`, `d`.
- `/unban <username>` — снять все активные баны по username.
- `/banlist` — показать активные баны.
- `/banhistory <идентификатор>` — показать до 10 последних банов пользователя.
- `/mod_ban <идентификатор> <время> <причина>` — временный бан с лимитами: `m` до 1440, `h` и `d` до 10080 минут.
- `/mod_unban <идентификатор>` — снять активные баны, выданные этим же админом.
- `/warn <идентификатор> <причина>` — выдать предупреждение на 7 дней. Достижение лимита лиги вызывает автобан на 6 часов.
- `/unwarn <идентификатор>` — снять самое старое активное предупреждение.

### Команды создателя

- `/make_me_admin` — выставить себе роль `admin`. Доступно только Telegram ID из `ADMIN_TELEGRAM_ID`.
- `/alert <текст>` — отправить рассылку всем пользователям в базе.

### Служебные команды

- `/buttons` — показать демо цветных, отключённых и URL-кнопок. У команды нет проверки доступа.

## Обслуживание

Если у вас есть панель хостинга с файловым менеджером, редактируйте `.env` там. Если панели нет, используйте простое SSH-меню:

```bash
bash scripts/manage.sh
```

Меню позволяет смотреть и менять `.env`, показывать файлы проекта, читать и редактировать файлы, смотреть логи, перезапускать бота и проверять статус. Это самый простой способ исправить неверный токен или Telegram ID после установки.

Показать логи:

```bash
docker compose logs -f bot
```

Показать статус контейнеров:

```bash
docker compose ps
```

Перезапустить:

```bash
docker compose restart
```

Обновить существующую Docker-установку:

```bash
git pull
docker compose up -d --build
```

Остановить без удаления данных:

```bash
docker compose down
```

Удалить контейнеры и том PostgreSQL:

```bash
docker compose down -v
```

Последняя команда удаляет базу. Используйте её только для полностью чистой установки.

## Решение проблем

- Неверный `TELEGRAM_TOKEN`: бот завершается при запуске. Запустите `bash scripts/manage.sh`, исправьте `.env` и перезапустите бота.
- PostgreSQL не проходит healthcheck: проверьте `POSTGRES_USER`, `POSTGRES_PASSWORD` и `POSTGRES_DB` в `.env`.
- Бот не подключается к PostgreSQL в Docker: оставьте `POSTGRES_HOST=postgres` и `POSTGRES_PORT=5432` для Docker Compose.
- `permission denied` для Docker: выполните `sudo usermod -aG docker "$USER"`, затем выйдите из сессии и войдите снова.
- Бот запускается, но не отвечает: проверьте `docker compose logs -f bot` и убедитесь, что с одним токеном не запущено два экземпляра бота.
- Фото матчей не появляются в смонтированной папке: код сейчас пишет в `app/photo_matches`, а Docker монтирует `/app/photo_matches`. Это известное расхождение путей.
- Английские тексты не появляются: `en.json` существует, но текущий код локализации всегда выбирает русский.

## Документация

- [Project guide in English](PROJECT_GUIDE_EN.md)
- [Руководство по проекту на русском](PROJECT_GUIDE_RU.md)
- [README на русском](README-RU.md)

## Лицензия

MIT
