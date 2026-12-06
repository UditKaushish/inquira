"""Guest demo mode: short-lived, isolated accounts that let visitors try the bundled demo dataset.

Off unless INQUIRA_GUEST_MODE is set. A guest is an ordinary `users` row with role "guest", so the
existing session cookie, ownership checks, rate limits and audit log all apply to it unchanged. What is
specific to guests lives here:

* a guest only exists while the mode is on, its account has not expired, and the active datasource is
  the bundled demo (a guest must never be able to query anything else);
* every question is charged against the guest's own allowance, a per-day allowance for the client
  address (so clearing cookies doesn't buy more) and a per-day allowance for all guests together, all
  in the database, with atomic conditional updates so parallel requests cannot overspend them;
* expired guests are deleted lazily (their conversations and messages cascade).

Which endpoints a guest may call is decided in api/deps.py: guests are refused everywhere by default.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from inquira.core.config import get_settings
from inquira.core.errors import ApiError
from inquira.core.security import _derive_hkdf
from inquira.db import GuestUsage, User, _now
from inquira.services import settings_store

log = logging.getLogger(__name__)

ROLE = "guest"
EMAIL_DOMAIN = "guest.invalid"  # reserved TLD: never a real mailbox
_UNUSABLE_HASH = "!"  # not a valid argon2 hash, so no password can ever match: guests cannot sign in
DAILY_LIMIT_MESSAGE = "The demo has reached its limit for today. Please try again tomorrow."
EVERYONE = "all"  # guest_usage.scope for the totals across all guests


def is_guest(user: User | None) -> bool:
    return user is not None and user.role == ROLE


def _demo_is_active(db: Session) -> bool:
    return settings_store.datasource_kind(db) == "demo"


def available(db: Session) -> bool:
    """Whether a visitor can start a guest session right now: the mode is on, setup is complete (an admin
    exists and a model is configured) and the active datasource is the bundled demo."""
    if not get_settings().guest_mode or not _demo_is_active(db):
        return False
    has_admin = db.scalar(select(func.count()).select_from(User).where(User.role == "admin")) > 0
    return has_admin and settings_store.load_llm_config(db) is not None


def session_valid(db: Session, user: User) -> bool:
    """Checked on every request a guest makes. Turning the mode off or switching the datasource away
    from the demo refuses all guest sessions at once."""
    if not get_settings().guest_mode:
        return False
    if user.guest_expires_at is None or user.guest_expires_at <= _now():
        purge_expired(db)
        return False
    return _demo_is_active(db)


def seconds_left(user: User) -> int:
    if user.guest_expires_at is None:
        return 0
    return max(0, int((user.guest_expires_at - _now()).total_seconds()))


def _today() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


def address_key(ip: str) -> str:
    """What counts as "one client address" for the guest limits. An IPv6 subscriber controls a whole /64
    and can change address at will, so IPv6 clients are counted by their /64 network."""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if addr.version == 6:
        if addr.ipv4_mapped is not None:
            return str(addr.ipv4_mapped)
        return f"{ipaddress.ip_network(f'{addr}/64', strict=False).network_address}/64"
    return str(addr)


def _ip_scope(ip: str) -> str:
    """The usage-table key for a client address: a keyed hash, so addresses are never stored."""
    key = _derive_hkdf(get_settings().secret_key, b"inquira-guest-ip-v1")
    return "ip:" + hmac.new(key, address_key(ip).encode(), hashlib.sha256).hexdigest()[:32]


def _take_daily(db: Session, scope: str, column: str, limit: int) -> bool:
    """Count one event against today's allowance. Atomic: the row is created if missing, then incremented
    only while below the limit, so concurrent requests (in any number of processes) cannot exceed it.
    Runs in the caller's transaction."""
    if db.get_bind().dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    day = _today()
    db.execute(insert(GuestUsage).values(day=day, scope=scope, questions=0, sessions=0)
               .on_conflict_do_nothing(index_elements=["day", "scope"]))
    counter = getattr(GuestUsage, column)
    taken = db.execute(
        update(GuestUsage).where(GuestUsage.day == day, GuestUsage.scope == scope, counter < limit)
        .values({column: counter + 1}).execution_options(synchronize_session=False)
    ).rowcount
    return taken == 1


def _questions_today(db: Session, scope: str) -> int:
    return db.scalar(select(GuestUsage.questions).where(GuestUsage.day == _today(), GuestUsage.scope == scope)) or 0


def daily_limit_reached(db: Session, ip: str) -> bool:
    """No more guest questions today: for everyone, or for this client address."""
    settings = get_settings()
    return (_questions_today(db, EVERYONE) >= settings.guest_daily_question_limit
            or _questions_today(db, _ip_scope(ip)) >= settings.guest_ip_daily_question_limit)


def purge_expired(db: Session) -> int:
    """Delete expired guests. Conversations and messages go with them (ON DELETE CASCADE). Per-address
    usage rows from before yesterday go too; the daily totals are kept as a usage history."""
    removed = db.execute(
        delete(User).where(User.role == ROLE, User.guest_expires_at < _now())
        .execution_options(synchronize_session=False)
    ).rowcount
    yesterday = (datetime.now(UTC) - timedelta(days=1)).strftime("%Y-%m-%d")
    db.execute(delete(GuestUsage).where(GuestUsage.scope != EVERYONE, GuestUsage.day < yesterday)
               .execution_options(synchronize_session=False))
    db.commit()
    if removed:
        log.info("Purged %d expired guest account(s)", removed)
    return removed


def purge_all(db: Session) -> int:
    removed = db.execute(delete(User).where(User.role == ROLE).execution_options(synchronize_session=False)).rowcount
    db.commit()
    return removed


def create_session(db: Session, ip: str) -> User:
    settings = get_settings()
    if not available(db):
        raise ApiError(403, "guest_unavailable", "The demo isn't available right now.")
    purge_expired(db)
    if daily_limit_reached(db, ip) or not _take_daily(db, EVERYONE, "sessions", settings.guest_daily_session_limit):
        db.rollback()
        raise ApiError(429, "guest_daily_limit", DAILY_LIMIT_MESSAGE)
    user = User(
        email=f"guest-{secrets.token_hex(8)}@{EMAIL_DOMAIN}", name="Guest", password_hash=_UNUSABLE_HASH, role=ROLE,
        guest_expires_at=_now() + timedelta(hours=settings.guest_session_ttl_hours),
    )
    db.add(user)
    db.commit()
    log.info("Guest session started: user=%s", user.id)
    return user


def charge_question(db: Session, user: User, ip: str) -> None:
    """Spend one question from the guest's own allowance, from today's allowance for the client address
    and from today's allowance for all guests, or raise.

    Call inside the transaction that records the question, before committing: if any allowance is
    exhausted nothing is saved, and requests racing for the last question cannot all win. Rows are
    always locked in the same order (guest, address, total), so concurrent charges cannot deadlock.
    """
    settings = get_settings()
    taken = db.execute(
        update(User).where(User.id == user.id, User.role == ROLE, User.guest_questions < settings.guest_question_limit)
        .values(guest_questions=User.guest_questions + 1).execution_options(synchronize_session=False)
    ).rowcount
    if taken != 1:
        raise ApiError(429, "guest_limit",
                       f"You've used all {settings.guest_question_limit} questions in this demo session.")
    if not _take_daily(db, _ip_scope(ip), "questions", settings.guest_ip_daily_question_limit):
        raise ApiError(429, "guest_daily_limit", "You've reached today's demo limit. Please try again tomorrow.")
    if not _take_daily(db, EVERYONE, "questions", settings.guest_daily_question_limit):
        raise ApiError(429, "guest_daily_limit", DAILY_LIMIT_MESSAGE)
    log.info("Guest question accepted: user=%s", user.id)


def public_state(db: Session, user: User, ip: str) -> dict[str, Any]:
    """What the UI shows a guest about their own session."""
    limit = get_settings().guest_question_limit
    used = db.scalar(select(User.guest_questions).where(User.id == user.id)) or 0
    return {
        "question_limit": limit,
        "questions_left": max(0, limit - used),
        "daily_limit_reached": daily_limit_reached(db, ip),
        "expires_at": user.guest_expires_at.isoformat() + "Z" if user.guest_expires_at else None,
    }
