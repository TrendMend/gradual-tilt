# Gradual Tilt

A Home Assistant integration that tilts blinds to a target position in small,
timed steps, for example to let morning light in over half an hour.

It works with any `cover` entity that supports setting a tilt position, such as
the SwitchBot Blind Tilt.

## Install

### From the Marketplace (recommended)

Needs Home Assistant 2026.11 or newer, where the Marketplace is built in. You
need an administrator account and a GitHub account.

[![Open your Home Assistant instance and add Gradual Tilt from the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=TrendMend&repository=gradual-tilt&category=integration)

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

Go to **Settings → Devices & services → Add integration → Gradual Tilt**.

It appears there only after you have installed it and restarted Home Assistant.

1. Name the routine, pick one or more covers, and set the target.
2. Choose what should be calculated, then fill in the other two values.

   | You give | It calculates |
   |---|---|
   | Total time and step size | Wait between moves |
   | Total time and wait | Step size |
   | Step size and wait | Total time |

3. Check the plan for each cover and submit.

One routine is enough for basic use: set the target on its device page and press
**Run**. Make more routines if you want one-press presets with different covers
or timing.

### What each routine gives you

| Entity | What it does |
|---|---|
| Run, Stop | Start or cancel the routine |
| Target value | Where the covers should end up |
| Tolerance | How close counts as already there |
| Step size, Wait between moves, Total time | The two you fill in; the calculated one has no control |
| Status | Idle, running or missed target |
| Finishes at | When the last move is due, while running |
| Open schedule, Open schedule time, Open schedule value | Optional daily opening, off until you turn it on |
| Close schedule, Close schedule time, Close schedule value | Optional daily closing, off until you turn it on |

Changes to these values apply from the next run. To change the covers, what is
calculated, retries or the start delay, use **Configure**, which stops any run
in progress.

### Daily schedule (optional)

If you do not want to write an automation, set a time on the routine's device
page: **Open schedule time** and **Open schedule value**, then turn on **Open schedule**. The close
schedule works the same way. Leave both off to run the routine only yourself.

The time is when the blinds should arrive. The routine starts early enough to
send its last move then, so a 30 minute routine set to open at 07:00 starts at
06:30. In detail:

- It runs every day. For certain days only, use an automation instead.
- If there is less than the full run time left when you turn a schedule on, it
  starts at once and finishes late.
- If Home Assistant is off from before the start until after the set time, that
  day is skipped.
- A scheduled run replaces a run in progress. **Stop** cancels it for that day.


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

To choose the target in the automation, set it before pressing Run:

```yaml
    actions:
      - action: number.set_value
        target:
          entity_id: number.morning_target_value
        data:
          value: 30
      - action: button.press
        target:
          entity_id: button.morning_run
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
