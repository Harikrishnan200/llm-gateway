from app.security.password import hash_password, verify_password


def test_verify_succeeds_for_correct_password() -> None:
    hashed = hash_password("correct horse battery staple")
    assert verify_password("correct horse battery staple", hashed) is True


def test_verify_fails_for_wrong_password() -> None:
    hashed = hash_password("correct horse battery staple")
    assert verify_password("wrong password", hashed) is False


def test_hash_is_not_the_plaintext() -> None:
    hashed = hash_password("secret")
    assert hashed != "secret"
