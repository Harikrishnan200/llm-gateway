from app.security.api_key import display_prefix, generate_api_key, hash_api_key


def test_generated_keys_are_unique() -> None:
    assert generate_api_key() != generate_api_key()


def test_generated_key_has_expected_prefix() -> None:
    assert generate_api_key().startswith("gw_")


def test_hash_is_deterministic() -> None:
    key = generate_api_key()
    assert hash_api_key(key) == hash_api_key(key)


def test_different_keys_hash_differently() -> None:
    assert hash_api_key(generate_api_key()) != hash_api_key(generate_api_key())


def test_display_prefix_never_exposes_full_key() -> None:
    key = generate_api_key()
    assert len(display_prefix(key)) == 12
    assert display_prefix(key) != key
