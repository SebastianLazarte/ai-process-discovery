"""Masks applied to a description before it reaches the provider (RS-100, ADR 0017).

Only email addresses are masked. Phone patterns were rejected in PR #199: they also match
invoice numbers, SKUs and dates, and a regex gives false comfort about personal data.
"""

import re

EMAIL_MASK = "[email]"
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")


def mask_emails(text: str) -> tuple[str, int]:
    """The text with every email address replaced, and how many were replaced."""
    return _EMAIL.subn(EMAIL_MASK, text)
