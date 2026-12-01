# GlukosMugg on the mug (PixelMug S1 Pro / Lite)

The glucose graph, fetched and drawn **on the mug itself**. The mug logs in to Dexcom Share,
reads the last 6 hours once per sensor reading (every 5 minutes, 20 s after the
next reading is due) and draws a 32×16 graph: one bar per column, and at the top a small face
and the current value. The face's colour and mouth show where the value is (green smile in
range, yellow straight mouth high, red frown low) and its eyes look up while glucose rises and
down while it falls. Everything turns grey when the newest value is older than 16 minutes.
Once it runs, no phone or computer has to stay on.

Not a medical device: your CGM app and its alarms still rule.

## Parts

| Part | Where it runs | What it does |
| --- | --- | --- |
| `bot/` | Studio (or your server) | `/bindPixelMug`, `/installMPY`, `/settings` (opens the settings page) |
| `webapp/` | Bubble App on the phone | Dexcom login, region, unit and range, sent to the mug over Bluetooth |
| `mpy/` | The mug (MicroPython) | `dexcom.py` Share client, `graph.py` drawing, `__main__.py` loop + Bluetooth |

**Where the login lives.** The settings page sends it over Bluetooth (BLE app id
`GlukosMugg`, config `settings`) straight to the mug, which keeps it in `settings.json` in
its own flash. It never goes through the bot, Studio or any server, and it is not part of the
code. The page only ever gets a masked username back (`to***@example.com`), never the password.
A reinstall may wipe the mug's files; it then shows **SETUP** until you send the form again.

## On the mug

| Screen | Meaning |
| --- | --- |
| `SETUP` | No login yet: open `/settings` |
| `LOGIN` | Logging in to Dexcom |
| graph + number | Working |
| `LOGIN?` (red) | Dexcom rejected the login. The mug stops trying (repeated wrong passwords lock the account) until new settings are saved |
| `ERROR` (red) | Dexcom could not be reached; retries after 30 s, 1, 2 and 5 min |
| blue top-left pixel | A phone is connected over Bluetooth |

While a phone is connected the mug only polls Bluetooth (an HTTPS call blocks for a few
seconds), except for one immediate test login when new settings arrive, so the page can say
whether they work.

## Run in Studio

1. Open this folder in PixelMug Studio. Bot entry `bot/index.js`, a bot with its token set in
   **My Bubble**. Studio needs `npm` on its PATH; if it was installed with Homebrew, start Studio as
   `PATH=/opt/homebrew/bin:$PATH "/Applications/PixelMug Studio.app/Contents/MacOS/PixelMug Studio"`.
2. **Start agent**. Keep the computer, the phone and the mug on the same network.
3. In the Bubble chat with the bot: `/bindPixelMug` (once), then `/installMPY`. The mug shows `SETUP`.
4. `/settings` → **Connect to the mug** → enter the Dexcom login → **Save on the mug**.

Studio's test run lasts while the agent runs; stopping it restarts the mug. A permanent
install goes through **Deploy application** (bot + WebApp on a server, `mpy/` uploaded as an
MPS package). `settings.json` is created on the mug at runtime and is never in `mpy/`.

## Check on a computer

The Python files run under CPython with stand-ins for `micropyxel`, `requests` and
`maopaoBleApp`, which is how the graph and the settings flow were tested before going to the mug.
