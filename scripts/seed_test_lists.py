import os, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

from sqlmodel import Session, select
from app.database.models import engine, UsersSchema, UserBansSchema, WarnsSchema, GameProfilesSchema

tz = ZoneInfo("Europe/Moscow")
now = datetime.now(tz)

def ensure_user(session, telegram_id, username, first_name, role='player'):
    user = session.exec(select(UsersSchema).where(UsersSchema.telegram_id == telegram_id)).first()
    if not user:
        user = UsersSchema(telegram_id=telegram_id, username=username, first_name=first_name, role=role, league='free')
        session.add(user)
        session.commit()
        session.refresh(user)
        print(f'created user {username} id={user.user_id}')
    else:
        print(f'exists user {username} id={user.user_id}')
    # profile
    prof = session.exec(select(GameProfilesSchema).where(GameProfilesSchema.user_id == user.user_id)).first()
    if not prof:
        prof = GameProfilesSchema(user_id=user.user_id, nickname=username, game_id=str(telegram_id)[-8:])
        session.add(prof)
        session.commit()
        print(f'created profile {username}')
    return user

with Session(engine) as session:
    admin = ensure_user(session, 900000001, 'test_admin', 'TestAdmin', role='admin')
    u1 = ensure_user(session, 900000101, 'banned_user1', 'Banned1')
    u2 = ensure_user(session, 900000102, 'banned_user2', 'Banned2')
    u3 = ensure_user(session, 900000103, 'warned_user1', 'Warned1')

    # clear old test bans/warns for these users for clean demo
    for u in (u1,u2,u3):
        old_bans = session.exec(select(UserBansSchema).where(UserBansSchema.user_id == u.user_id, UserBansSchema.reason.like('[TEST]%'))).all()
        for b in old_bans:
            session.delete(b)
        old_warns = session.exec(select(WarnsSchema).where(WarnsSchema.user_id == u.user_id, WarnsSchema.reason.like('[TEST]%'))).all()
        for w in old_warns:
            session.delete(w)
    session.commit()

    bans = [
        UserBansSchema(user_id=u1.user_id, banned_by=admin.user_id, ban_type='admin_temporary_ban', reason='[TEST] токсичность', duration_minutes=120,
                       banned_at=now - timedelta(hours=1), unbanned_at=now + timedelta(hours=1), is_active=True),
        UserBansSchema(user_id=u2.user_id, banned_by=admin.user_id, ban_type='permanent_ban', reason='[TEST] читы', duration_minutes=0,
                       banned_at=now - timedelta(days=2), unbanned_at=None, is_active=True),
        UserBansSchema(user_id=u1.user_id, banned_by=admin.user_id, ban_type='moderator_ban', reason='[TEST] старый бан', duration_minutes=60,
                       banned_at=now - timedelta(days=5), unbanned_at=now - timedelta(days=5, hours=-1), is_active=False, unbanned_by=admin.user_id, unbanned_at_time=now - timedelta(days=4)),
    ]
    for b in bans:
        session.add(b)

    warns = [
        WarnsSchema(user_id=u3.user_id, warned_by=admin.user_id, reason='[TEST] оскорбление', warned_at=now - timedelta(days=1), expires_at=now + timedelta(days=6), is_active=True),
        WarnsSchema(user_id=u3.user_id, warned_by=admin.user_id, reason='[TEST] флуд', warned_at=now - timedelta(days=8), expires_at=now - timedelta(days=1), is_active=False),
    ]
    for w in warns:
        session.add(w)
    session.commit()

print('Seed done.')
print('Test commands in bot chat (from admin):')
print('/banlist')
print('/banhistory banned_user1')
print('/warns warned_user1')
