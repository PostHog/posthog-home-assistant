import pytest

from ha_posthog.events import build_event


def make(state: str, **attributes):
    return build_event(
        entity_id="sensor.bedroom_co2",
        state=state,
        previous_state="640",
        attributes=attributes,
        timestamp="2026-12-19T20:00:00+00:00",
        home="Example Home",
        area="Bedroom",
    )


@pytest.mark.parametrize(
    ("state", "value"),
    [("654", 654.0), ("19.2", 19.2), ("Good Service", None), ("inf", None), ("nan", None)],
)
def test_value_is_numeric_only_for_finite_numbers(state, value):
    assert make(state)["properties"]["value"] == value


def test_event_shape():
    event = make("654", friendly_name="Bedroom CO2", unit_of_measurement="ppm", device_class="carbon_dioxide")

    assert event["event"] == "home_state_changed"
    assert event["distinct_id"] == "home_assistant:Example Home"
    assert event["timestamp"] == "2026-12-19T20:00:00+00:00"
    props = event["properties"]
    assert props["domain"] == "sensor"
    assert props["name"] == "Bedroom CO2"
    assert props["unit"] == "ppm"
    assert props["area"] == "Bedroom"
    assert props["previous_state"] == "640"
    assert props["$process_person_profile"] is False
    assert props["$geoip_disable"] is True
