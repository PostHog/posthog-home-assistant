# PostHog for Home Assistant

Sends Home Assistant state changes to a PostHog project as events, so you can chart,
query and alert on your home's data with PostHog.

## What it does

- Each state change of a selected entity, or of any entity in a selected domain,
  becomes a `home_state_changed` event.
- Events are sent in batches of up to 100 every 10 seconds through PostHog's
  `/batch` endpoint. When sending fails, for example because the internet is down,
  the events stay queued and are retried. The queue holds up to 10,000 events and
  drops the oldest beyond that.
- Diagnostic sensors show **Events sent**, **Events queued**, **Send failures**
  (with the last error as an attribute) and **Events dropped**.

Each event has these properties:

| Property | Example |
|---|---|
| `entity_id` | `sensor.bedroom_co2` |
| `domain` | `sensor` |
| `name` | `Bedroom CO2` |
| `state` | `654` |
| `value` | `654.0`, or `null` when the state is not a number |
| `previous_state` | `640` |
| `unit` | `ppm` |
| `device_class` | `carbon_dioxide` |
| `area` | `Bedroom` |
| `home` | the Home Assistant location name |

The `distinct_id` is `home_assistant:<location name>`, and no person profiles are
created.

Changes to `unavailable` or `unknown`, and changes that only touch attributes, are
not sent.

## Install

Copy `custom_components/posthog` into your Home Assistant config's
`custom_components/` folder, then restart Home Assistant. HACS: add this repository
as a custom repository of type Integration.

## Set up

1. Go to **Settings → Devices & services → Add integration → PostHog**.
2. Choose the EU or US cloud and enter the project token. It starts with `phc_`
   and is under Settings → Project → Project token in PostHog.
3. Open **Configure** on the integration and choose the entities or domains to send.

## Develop

```sh
uv run --no-project --python 3.13 --with pytest --with aiohttp python -m pytest tests
```

`sender.py` and `events.py` don't import Home Assistant, so they're tested without
it. The rest needs a running Home Assistant.

Deploy to a Home Assistant OS box reachable as `ssh homeassistant`:

```sh
COPYFILE_DISABLE=1 tar -C custom_components -czf - --exclude __pycache__ posthog \
  | ssh homeassistant 'sudo tar -C /homeassistant/custom_components -xzf - && sh -lc "ha core restart"'
```

## Brand images

`custom_components/posthog/brand/` holds the icon and logo, in light and dark
versions. They come from the official PostHog logo files at
[brand.posthog.com](https://brand.posthog.com/logo): the square logomark for the
icon and the landscape logo for the logo.

## Ideas for later

- Feature flags as switches or binary sensors in Home Assistant.
- The home as a PostHog group, to compare several homes or sites.
- A `posthog.capture` action for automations to send custom events.
