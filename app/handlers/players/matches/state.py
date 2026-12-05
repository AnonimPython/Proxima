# In-memory match state.
# Lobbies and map picks are kept while the bot process is running.
#
# Состояние матчей в памяти.
# Лобби и выбор карт живут, пока запущен процесс бота.

active_lobbies: dict[str, dict] = {}
map_selections: dict[str, dict] = {}


def get_lobby_player_count(lobby_number: str) -> int:
    lobby_data = active_lobbies.get(lobby_number, {})
    return len(lobby_data.get("players", []))
