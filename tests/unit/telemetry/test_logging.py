from app.middleware.correlation_id import _correlation_id
from app.telemetry.logging import _add_correlation_id


def test_adds_correlation_id_when_set() -> None:
    token = _correlation_id.set("trace-abc")
    try:
        event_dict = _add_correlation_id(None, "info", {"event": "test"})
    finally:
        _correlation_id.reset(token)

    assert event_dict["correlation_id"] == "trace-abc"


def test_omits_correlation_id_when_not_set() -> None:
    event_dict = _add_correlation_id(None, "info", {"event": "test"})

    assert "correlation_id" not in event_dict
