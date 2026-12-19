from ha_posthog.flags import FlagState, parse_flags


def flag(key, enabled=True, variant=None, payload=None, failed=False):
    details = {"key": key, "enabled": enabled, "variant": variant, "metadata": {"payload": payload, "description": None}}
    if failed:
        details["failed"] = True
    return details


def test_parses_boolean_and_multivariate_flags_with_payloads():
    body = {
        "errorsWhileComputingFlags": False,
        "flags": {
            "night-mode": flag("night-mode", payload='{"brightness": 20}'),
            "heating": flag("heating", variant="eco", payload="not json"),
            "off-flag": flag("off-flag", enabled=False),
        },
    }

    flags = parse_flags(body, previous={})

    assert flags["night-mode"].enabled is True
    assert flags["night-mode"].payload == {"brightness": 20}
    assert flags["heating"].variant == "eco"
    assert flags["heating"].payload == "not json"
    assert flags["off-flag"].enabled is False


def test_full_answer_drops_flags_that_no_longer_exist():
    previous = {"old": FlagState("old", True, None, None, None)}
    assert parse_flags({"errorsWhileComputingFlags": False, "flags": {}}, previous) == {}


def test_partial_answer_keeps_last_known_value_for_missing_or_failed_flags():
    previous = {
        "a": FlagState("a", True, None, None, None),
        "b": FlagState("b", True, None, None, None),
    }
    body = {
        "errorsWhileComputingFlags": True,
        "flags": {"a": flag("a", enabled=False), "b": flag("b", enabled=False, failed=True)},
    }

    flags = parse_flags(body, previous)

    assert flags["a"].enabled is False
    assert flags["b"].enabled is True
