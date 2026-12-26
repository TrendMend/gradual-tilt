# Gradual Tilt

A Home Assistant integration that tilts blinds to a target position in small,
timed steps, for example to let morning light in over half an hour.

It works with any `cover` entity that supports setting a tilt position, such as
the SwitchBot Blind Tilt.

## Install

### From the Marketplace (recommended)

Needs Home Assistant 2026.11 or newer, where the Marketplace is built in. You
need an administrator account and a GitHub account.

**[Add Gradual Tilt to your Marketplace](https://my.home-assistant.io/redirect/hacs_repository/?owner=TrendMend&repository=gradual-tilt&category=integration)**

Or add it yourself:

1. Go to **Settings → Marketplace**.
2. Select **Add from link**.
3. Enter `https://github.com/TrendMend/gradual-tilt` and select **Add**.
4. Open **Gradual Tilt** and install it.
5. Restart Home Assistant.

The Marketplace may first ask you to connect GitHub and accept a warning.

### By hand

Copy `custom_components/gradual_tilt` into your `/config/custom_components/`
folder and restart Home Assistant.

## Set up a routine

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=gradual_tilt)

Or go to **Settings → Devices & services → Add integration → Gradual Tilt**.

1. Name the routine, pick one or more covers, and set the target.
2. Choose what should be calculated, then fill in the other two values.

   | You give | It calculates |
   |---|---|
   | Total time and step size | Wait between moves |
   | Total time and wait | Step size |
   | Step size and wait | Total time |

3. Check the plan for each cover and submit.

Each routine gets a **Run** and a **Stop** button. To change a routine, use
**Configure**. This stops any run in progress.

### Run it from an automation

```yaml
automation:
  - alias: Open blinds in the morning
    triggers:
      - trigger: time
        at: "07:00:00"
    actions:
      - action: button.press
        target:
          entity_id: button.morning_run  # for a routine named "Morning"
```

## Settings

| Setting | Meaning |
|---|---|
| Target value | Tilt position, 0 to 100. On a SwitchBot Blind Tilt, 0 is closed down, 50 is open and 100 is closed up. |
| Tolerance | A cover this close to the target is left alone. It is kept below the step size, when you give one. |
| Delay before the first move | Not counted in the total time. |
| Retries | How many times to resend the target if a cover misses it. |
| If the settings do not fit | At run time, either stop and notify you, or adjust and carry on. |

## How it behaves

- Each cover has its own plan, based on how far it has to go.
- Moves are sent on a fixed schedule, so delays do not add up.
- 30 seconds after the last move, each cover's position is checked.
- A run interrupted by a restart resumes, skipping missed moves.

## Development

Tested on Home Assistant 2026.12.3 with simulated covers. Older versions back to
2024.12 are expected to work but have not been tested.

```
python tests/test_planner.py
```

## Credits

The icon uses `blinds-horizontal` from
[Material Design Icons](https://pictogrammers.com/library/mdi/) by Pictogrammers,
under the Apache 2.0 license.
