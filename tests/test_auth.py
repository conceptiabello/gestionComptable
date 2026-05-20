from app.auth.router import ANONYMOUS_ACCOUNTANT_ID, _accountant_label, is_strong_password


def test_password_strength_validation():
    assert is_strong_password("Compta@2026")
    assert not is_strong_password("secret")


def test_anonymous_accountant_label():
    assert _accountant_label(ANONYMOUS_ACCOUNTANT_ID) == "Expert-comptable anonyme Fintech"

