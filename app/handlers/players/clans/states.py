# Clan FSM states.
# Separate states keep clan creation and invites from fighting over input.
#
# Состояния FSM для кланов.
# Отдельные состояния не дают созданию клана и приглашениям перехватывать ввод друг друга.

from aiogram.fsm.state import State, StatesGroup

CLAN_KICK_WAITING = "clan_kick_waiting"


class ClanCreationStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_tag = State()


class ClanInviteStates(StatesGroup):
    waiting_for_user = State()
