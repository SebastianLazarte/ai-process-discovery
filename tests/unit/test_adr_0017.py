"""ADR 0017 records the accepted risk of AI drafts (RS-100)."""

from pathlib import Path

import pytest

ADR = Path(__file__).resolve().parents[2] / "docs" / "adr"


def _adr() -> str:
    [path] = ADR.glob("0017-*.md")
    return path.read_text(encoding="utf-8")


@pytest.mark.req("RS-100", criterion=7)
def test_adr_0017_says_the_classification_stops_honest_misuse_and_not_an_attacker() -> None:
    assert "It stops honest misuse, and not an attacker." in _adr()


@pytest.mark.req("RS-100", criterion=7)
def test_adr_0017_says_why_the_public_risk_is_accepted() -> None:
    assert "## Why the public risk is accepted" in _adr()
