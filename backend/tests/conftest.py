import pytest

from auth_helpers import TEST_PASSWORD


@pytest.fixture(autouse=True)
def tester_password(monkeypatch):
    # Every production app request requires access; tests use a separate, non-production password.
    monkeypatch.setenv('COSTAR_TEST_PASSWORD', TEST_PASSWORD)


@pytest.fixture(autouse=True)
def default_scorer(monkeypatch):
    # A developer's .env may switch the scorer; tests choose it themselves.
    from app import config
    monkeypatch.setattr(config, 'SCORING', 'legacy')
