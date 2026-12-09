"""Emails sent by the accounts app. Links point at the website (FRONTEND_URL)."""

import logging

from django.conf import settings
from django.core.mail import send_mail

from .models import Invite, User

log = logging.getLogger(__name__)


def send_invite(invite: Invite) -> None:
    try:
        _send_invite(invite)
    except Exception:  # noqa: BLE001 - the invite is saved; the manager can copy the link from Members
        log.exception("Invite email for invite %s failed", invite.pk)


def _send_invite(invite: Invite) -> None:
    link = f"{settings.FRONTEND_URL}/invite/{invite.token}"
    role = invite.get_role_display().lower()
    send_mail(
        subject=f"You're invited to join {invite.team.name} on The Development League",
        message=(
            f"You've been invited to join {invite.team.name} as a {role}.\n\n"
            f"Accept the invite here: {link}\n\n"
            f"The link expires on {invite.expires_at:%d %b %Y}."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[invite.email],
    )


def send_password_reset(user: User, uid: str, token: str) -> None:
    link = f"{settings.FRONTEND_URL}/auth/reset?uid={uid}&token={token}"
    days = max(1, settings.PASSWORD_RESET_TIMEOUT // 86400)
    try:
        _send_reset(user, link, days)
    except Exception:  # noqa: BLE001 - a mail outage must not break the page or reveal the account
        log.exception("Password reset email to user %s failed", user.pk)


def _send_reset(user: User, link: str, days: int) -> None:
    send_mail(
        subject="Reset your password - The Development League",
        message=(
            "Someone asked to reset the password for this account.\n\n"
            f"Choose a new password here: {link}\n\n"
            f"The link works once and expires in {days} day{'s' if days != 1 else ''}.\n"
            "If it wasn't you, ignore this email: your password stays the same."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )
