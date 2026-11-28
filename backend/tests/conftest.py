import pytest

from auth_helpers import TEST_PASSWORD


@pytest.fixture(autouse=True)
def tester_password(monkeypatch):
    # Every production app request requires access; tests use a separate, non-production password.
    monkeypatch.setenv('COSTAR_TEST_PASSWORD', TEST_PASSWORD)
