"""Age and consent: who may sign up, accept the Terms, play Predictions or pay DC entry fees.

TDL is for people aged 13 or over. Under-18s need a parent or guardian's agreement (Nigeria
Data Protection Act 2023, section 31) and can't play Predictions or pay DC entry fees.
Everything here is switched by ``settings.LEGAL_CHECKS`` (off in the test settings so older
tests keep working; the tests for this module switch it on).
"""

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from .models import AgeGroup, User

UNDER_13 = "under13"
ADULT_ONLY = "This is for people aged 18 or over."


def checks_on() -> bool:
    return bool(settings.LEGAL_CHECKS)


class ConsentSerializer(serializers.Serializer):
    """The age question and the Terms tick, on every way of making an account."""

    age_group = serializers.ChoiceField(choices=[*AgeGroup.values, UNDER_13])
    accept_terms = serializers.BooleanField()
    guardian_ok = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if attrs["age_group"] == UNDER_13:
            raise ValidationError({"age_group": ["You must be 13 or older to join TDL."]})
        if not attrs["accept_terms"]:
            raise ValidationError(
                {"accept_terms": ["Accept the Terms of Use and Privacy Policy to continue."]}
            )
        if attrs["age_group"] == AgeGroup.TEEN and not attrs["guardian_ok"]:
            raise ValidationError(
                {"guardian_ok": ["Under 18, your parent or guardian must agree to you joining."]}
            )
        return attrs


def read_consent(data) -> dict | None:
    """The valid consent answers in a request, or None. With the checks on, missing or
    wrong answers are refused (``ValidationError``)."""
    s = ConsentSerializer(data=data)
    if s.is_valid():
        return s.validated_data
    if checks_on():
        raise ValidationError(s.errors)
    return None


def record_consent(user: User, consent: dict | None) -> None:
    if not consent:
        return
    user.age_group = consent["age_group"]
    user.terms_version = settings.TERMS_VERSION
    user.terms_accepted_at = timezone.now()
    user.save(update_fields=["age_group", "terms_version", "terms_accepted_at"])


def needs_consent(user: User) -> bool:
    """Signed in but hasn't accepted the current Terms (or told us their age) yet."""
    return checks_on() and (not user.age_group or user.terms_version != settings.TERMS_VERSION)


def adult_or_refused(user) -> str | None:
    """None if this person may play Predictions or pay DC fees, else the reason to show."""
    if not checks_on() or getattr(user, "is_adult", False):
        return None
    if not getattr(user, "age_group", ""):
        return "Confirm your age on My account first. " + ADULT_ONLY
    return ADULT_ONLY


def require_tick(data, field: str, message: str) -> None:
    """Refuse unless the form's tick box ``field`` came back ticked (JSON or multipart)."""
    if not checks_on():
        return
    value = data.get(field) if hasattr(data, "get") else None
    if str(value).lower() not in ("true", "1", "on", "yes"):
        raise ValidationError({field: [message]})
