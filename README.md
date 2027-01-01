# GlukosMugg

Your glucose graph on a PixelMug S1 Pro or S1 Lite, fetched and drawn by the mug itself, from
**Dexcom Share**, **LibreLinkUp** (FreeStyle Libre 2 and 3) or a **Nightscout** site (which covers
most other CGM setups: xDrip+, Juggluco, AAPS, Loop, and bridges for Medtronic and Eversense).

![GlukosMugg on the mug: the graph grows in, the face blinks and the forecast blinks by turns](docs/images/graph.gif)

**The face and colours follow the value:**

![In range, steady with sunglasses, high, low, an old value and a second person](docs/images/moods.png)

**A tap shows the weather, your drink and the time in range, and at night a dimmed clock:**

![Weather, snow, time in range, a hot drink, the night clock and SETUP](docs/images/views.png)

**Eyes in blue, green or brown:**

![Blue, green or brown eyes, chosen on the settings page](docs/images/eyes.png)

*Mockups drawn from the mug's own code with made-up values (`python3 scripts/render_mockups.py`).*

**One view slides into the next: the graph, the large number, a drink, the weather at dawn and the time in range:**

![The views sliding from one to the next](docs/images/slide.gif)

**Two styles**, chosen on the settings page: *playful* (the default, above) and *refined*, with only the
value, a small trend arrow and the curve:

![The refined style: in range, high and rising, low, an old value](docs/images/refined.png)

![The start picture becomes the mug, then the first value; a new value rolls in and a light runs along the curve](docs/images/start.gif)

**On a real mug, tapping from the graph to the time in range and the weather:**

![GlukosMugg on a real PixelMug: the glucose graph with a face and 7.3, then time in range, then the weather](docs/images/mug.gif)

**And with a cellist whose face matches the one on the mug:**

<img src="docs/images/cello.gif" alt="A cellist plays next to the mug, then the camera moves in to the graph, the face and the current value" width="270">

The mug logs in to the source,
reads the last 6 hours once per sensor reading (every 5 minutes, 20 s after the
next reading is due; if it is not there yet, again after 20 s, 30 s, 1, 2 and then every 3 min) and draws a 32×16 graph: one bar per column, and at the top a small face
and the current value. The face's skin-coloured mouth shows where the value is (a smile in
range, a straight mouth high, a frown low) and its eyes, blue, green or brown as you choose on
the settings page, look up while glucose rises and down while it falls. Everything turns grey when the newest value is older than 16 minutes. Behind the face and number
the graph shows through a dark panel; how much (40 % by default) is a setting on the settings page.
The curve is a bright edge over a fill that fades out downward. One row is about 0.7 mmol/L, so the
pixel above each bar glows by how far the value has come toward the next row. The curve is emerald in
range, amber above it and coral red below; the last 1 mmol/L (18 mg/dL) under the high limit it warms
in two steps toward amber. There is no such step toward low, so that red is unmistakable.
The digits have half-lit corners, which makes their edges smooth.
The leftmost column is a faint bar with a light tip that rises while the mug waits to
fetch the next value, and starts empty again after each fetch. The two rightmost columns are a
**forecast**: faint, near-black grey ghost bars with a light-grey top where glucose would be in
10 and 20 minutes if it kept the slope of the last 20 minutes. They blink by turns, one column at a
time every half second. Grey is no zone's colour, so the
forecast never looks like a measured value (it is only a guess, and left out when the value is
old or the data has gaps).

Each person can have a **backup source**: a Nightscout site the mug asks when the main source
does not answer (or has rejected the login). The countdown bar turns amber while the backup is
used, and the mug goes back to the main source as soon as it answers. The mug can also **follow
two people**: it takes turns showing them, one full round of views each, with each one's letter
(light grey for the first, mint for the second) in the top-left corner; it stays on the one who
is low while the other is not, and at night the clock shows both values side by side.

With **weather** switched on, every third short view shows the weather at a place you choose on
the settings page (search for a town, or use the phone's location): an animated sun with
shining rays, a moon with twinkling stars, drifting clouds, fog, drizzle, rain, snow or thunder,
and the temperature in °C or °F. The mug asks [Open-Meteo](https://open-meteo.com) (free, no
key or account) every 30 minutes, after any glucose fetch that is due and never while a phone is
connected; the view leaves the cycle when it has had no answer for 3 hours. Behind the picture is a
faint sky: blue by day, dark blue at night, grey under clouds, and a warm glow within 45 minutes of
sunrise and sunset, which the mug works out from the place.

With the **length of the day** switched on (it is off by default), the row under the time in range
shows by turns the clock, how long the day is at the same place (`6h05`, with a small sun) and how
much longer or shorter it is than yesterday in minutes and seconds: `+5:20` in amber, `-5:20` in
blue. It glitters on the day the light turns. That view then stays for 6 s instead of 4. The mug
works it out by itself, for any place in the world, and asks no one; it needs only the place, so the
weather can be off.

While there is a **warm drink** in the mug, one more short view shows a cup with rising steam
and the drink's temperature from the mug's own sensor: amber with three wisps above 55 °C (too
hot; 50–65 °C on the settings page), mint with two from 40 °C (just right), blue without steam below that. The cycle jumps to this
view once when a hot drink has become just right, and once more when it cools slowly below 40 °C, so
you see that your coffee got cold; a drink poured out (a fast fall) does not count. The sensor feels
the steel, not the drink, and reads 10–15 °C too low when the drink is very hot. The view comes from 30 °C and leaves below 28 °C, since an empty mug reads
about the room. It uses °F when the weather does. Nothing is sent anywhere. It needs firmware 142
or later: before that the firmware's `temp` module read the wrong pin and always gave 125 °C, and
then the view simply never shows. The numbers are what the mug shows; the drink itself is
warmer.

With the **tea timer** switched on (off by default; 3, 4 or 5 minutes), pouring a hot drink into a
cool mug starts a mint ring that fills clockwise around the edge of the display, from the top
middle, and the drink view shows the time left (`3:41`) instead of the clock. When the time is up
the ring blinks for two seconds and the drink view comes up once. Nothing beeps. Pouring the drink
out stops it, and so does a sleep (the power button). A drink already in the mug when the app
starts does not count. It needs the drink temperature, so firmware 142 or later.

The display is animated: the face blinks and glances around, sleeps (closed eyes, a rising "z")
when the value is old, and winks with a short sparkle when a new value brings glucose back into
range. A new value slides the curve into place and grows the newest bar from the bottom, the digits that
changed roll over like an odometer, and a faint light runs once along the curve; one view slides into the next over
half a second, and the newest top point breathes slowly. Every 30 s the graph gives
way for 4 s to a large number with a trend arrow and the time of day under it, or to the share of the graph's 6 hours spent
low, in range and high. Nothing flashes or looks like an alarm: the mug has no alarms.

In the playful style, every 4–8 minutes a small pink critter walks along the top of the curve, slowly uphill and
quickly downhill, and sometimes sits down for a rest; it takes about ten seconds and walks in
front of the face, behind the number. The first walk comes 20 seconds after the app starts. It takes a
run-up and jumps up steep steps, rides a sled down steep slopes, and waves to the face as it
passes, and the face winks back. On the day after a good day (at least 70 % of yesterday's
readings in range) a mint-green friend comes from the other side and they meet with a heart;
the mug counts the days itself, so after a restart that takes a full day again. After an hour
in range the face now and then hums a few rising notes, and after two hours it puts on
brown sunglasses for half a minute. In December a little snow falls now and then and settles on the
bars; on Christmas Eve the face wears a red hat and on Midsummer Eve a crown of flowers.

**New Year**, at midnight local time: the last ten seconds count down in digits as tall as the
display, each slamming in white with a shock wave behind it, over a fuse that burns down along the
bottom row throwing sparks; the colours climb from blue through mint and gold to red, and the last
three shake. At midnight the display flashes white, last year rolls over to the new one like an
odometer and a salvo goes off. For two minutes the new year stands in tall gold digits behind the
fireworks, lit up by each burst, with a glint sweeping across: rockets rise with a trail and burst
as peonies, rings, double rings, gold willows, crackles and palms, whose sparks slow down, fall and
fade. Then the graph is back, with rockets over it until 00:20. Night mode steps aside for it all.
The settings page has a button to try the show out now (in January with the year that has just
begun). Slept through it? On New Year's Day from 06:00 the first tap on the mug plays the show once
more, unless the value is low or old just then or the mug is in night mode; another tap ends it.

![The countdown, midnight and the new year behind fireworks](docs/images/newyear.gif)

**Taps and sand** (the mug's motion sensor): a tap on the mug, or on the table beside it, shows
the drink (while there is a warm one), the weather and the time in range by turns (only the time
in range without the others); these views show the time of day in small faint digits. Tip the mug to drink and the top of the curve turns into sand: it jumps up and
pours toward the low side while the face gapes, with the number still in front. When the mug has
stood upright for 1.5 seconds the sand goes and the bars grow back. Setting the mug down after a
drink does not count as a tap. **Night mode** (on by default, 22:00–07:00 at 40 % brightness; the
hours and the brightness are settings, 0 % turns the display dark) makes the light warmer and a little
weaker over the hour before it starts, then dims the display, slows the
face down and lets it yawn; in the morning it wakes with a yawn and a few rays of sun. With
**Clock at night** on (the default) the night shows a dimmed clock with the glucose value under
it, in its zone's colour, instead of the graph. The
settings page sends the phone's time zone with every save, and the mug follows summer time in
Europe and North America by itself, so save the form once after updating to 1.4.
Once it runs, no phone or computer has to stay on.

> **Not a medical device.** GlukosMugg is a hobby display. Do not use it for diagnosis or
> treatment, or to decide on insulin, food or other doses. Values can be late, missing or wrong,
> and the mug has no alarms: your CGM app or receiver and its alarms always come first.
> See [Safety, privacy and trademarks](#safety-privacy-and-trademarks).

## Parts

| Part | Where it runs | What it does |
| --- | --- | --- |
| `bot/` | Studio (or your server) | `/bindPixelMug`, `/installMPY` (also switches on auto-start), `/settings` (opens the settings page), `/autostart`, `/autostartOff` |
| `webapp/` | Bubble App on the phone | Sources and logins for one or two people, unit and range, sent to the mug over Bluetooth |
| `mpy/` | The mug (MicroPython) | `dexcom.py`, `libre.py`, `nightscout.py` clients, `graph.py` drawing, `sun.py` the length of the day, `__main__.py` loop + Bluetooth |

**Where the logins live.** The settings page sends them over Bluetooth (BLE app id
`GlukosMugg`, config `settings`) straight to the mug, which keeps them in its NVS flash
(`esp32.NVS`, namespace `GlukosMugg`; see `mpy/store.py`). They never go through the bot, Studio or any server, and they are not part of the
code. The page only ever gets a masked username or the site's host name back
(`to***@example.com`, `my.site.example`), never a password or token.

**The sources.** Dexcom Share and LibreLinkUp are the follower services of Dexcom's and Abbott's
apps, used the way those apps use them; both can change without notice. For LibreLinkUp, use a
follower account (invite it from the FreeStyle Libre app) and pick which of the people it follows
to show; its 15-minute history is filled in to the graph's 5-minute steps between neighbours.
For Nightscout, give the site's address and, unless anyone may read it, an access token
(`readable-…`, sent as `?token=`) or the API secret (sent as its SHA-1). The mug reads
`/api/v1/entries/sgv.txt` line by line straight from the connection and keeps one value per 5
minutes, so 1-minute sensors do not fill its memory.
The NVS flash survives a reboot, a reinstall of the app and Studio's device-code updates, so the
form only needs to be sent once. On firmware without `esp32.NVS` the mug falls back to
`settings.json`, which a reinstall may wipe; it then shows **SETUP** until you send the form again.
An older `settings.json` is moved into NVS the first time the new version starts.

## On the mug

| Screen | Meaning |
| --- | --- |
| `SETUP` | No login yet: open `/settings` |
| `LOGIN` | Logging in |
| graph + number | Working |
| `LOGIN?` (red) | The source rejected the login or token. The mug stops asking it (repeated wrong passwords lock the account) until new settings are saved; a login that has worked since the start first gets three more tries over 100 minutes. A backup source is still asked |
| `ERROR` (red) | The source could not be reached; retries after 15 s, 30 s, 1 min and then every 2 min |
| amber countdown bar | The values come from the backup source |
| blue top-left pixel | A phone is connected over Bluetooth |

**After the screen has been off** (the power button) the firmware has paused the app and Wi-Fi. The
mug notices that the clock has moved on, turns a value older than 16 minutes grey at once and asks
for a new one after 3 seconds, then every 10 seconds for a minute if Wi-Fi is not back yet.

For the first three minutes after a phone has connected the mug only polls Bluetooth (an HTTPS call
blocks for a few seconds), except for one immediate test login when new settings arrive, so the page
can say whether they work. After that it asks for values again, also with the page still open.

**The contact with the source:** the settings page shows, under the current value, how it has been
since the app started: answers, failures and their kind, the longest wait for a new value (from
8 minutes also when it was and how many times the mug asked during it: many times means the source had
nothing new, few that the mug did not ask), the Wi-Fi signal, and whether the mug's own clock is off. The mug takes the time from the source's
answers, so a clock that is off neither greys nor delays the values.

## Run in Studio

1. Open this folder in PixelMug Studio. Bot entry `bot/index.js`, a bot with its token set in
   **My Bubble**. Studio needs `npm` on its PATH; if it was installed with Homebrew, start Studio as
   `PATH=/opt/homebrew/bin:$PATH "/Applications/PixelMug Studio.app/Contents/MacOS/PixelMug Studio"`.
2. **Start agent**. Keep the computer, the phone and the mug on the same network.
3. In the Bubble chat with the bot: `/bindPixelMug` (once), then `/installMPY`. The mug shows `SETUP`.
4. `/settings` → **Connect to the mug** → choose the source and enter its login → **Save on the mug**.

**The settings page is served from GitHub Pages**
(`https://tommyeneroth.github.io/pixelmug-glucose-bot/settings/`), not from Studio: it has to open
while the computer is off, and Bubble on Android 17 cannot open pages on the local network. After
changing `webapp/`, run `scripts/publish-settings-page.sh`. Set `GLUKOSMUGG_SETTINGS_URL` to use
another address. The page hides **Install app on the mug** during a Studio test run, where an install
from the page would stop the running code.

Every **Update and run device code** in Studio wipes the mug's files. The saved login is in NVS
and stays (from 1.13.0; before that it was in `settings.json` and had to be sent again).

Studio's test run lasts while the agent runs; stopping it restarts the mug. A permanent
install goes through **Deploy application** (bot + WebApp on a server, `mpy/` uploaded as an
MPS package). The settings are created on the mug at runtime and are never in `mpy/`.

## Run without a server

The mug app needs no server: Jeejio stores the uploaded MPS package, GitHub Pages serves the
settings page, and the page talks to the mug through the Bubble app and Bluetooth. The bot only
has to run once, to post an **Open settings** button that carries the mug's binding slot.

1. Register the MPS once: send `/newMPS` to **BubbleBot** in the Bubble app (`/myMPS` lists them).
   GlukosMugg uses MPS ID `8808590337`; set `GLUKOSMUGG_MPS_ID` to use another.
2. Upload `mpy/`: `node scripts/upload-mps.mjs`. It asks for the MPS secret key with hidden
   input (or reads `GLUKOSMUGG_MPS_KEY` or a git-ignored `.mps-key`) and never prints it. In
   Bubble, tap the grey box after "Secret Key:" to copy only the key. Bump `version` in
   `mpy/mps.json` before each new upload, then publish the page again so it asks for that version.
3. Start the bot once (Studio with **Run device code automatically on start** turned off), send
   `/settings`, then stop it. That button now works with the bot and the computer off.
4. In that page: **Install or start the app on the mug**, then **Connect to the mug** and save the
   login.

**After a power cut** the mug starts GlukosMugg by itself on firmware 142 or later (Bubble app →
the mug → OTA). `/installMPY` and the page's install button switch this on with the firmware's
`talEnableMPSAutoStart` call, for every version of the MPS ID, so it survives the next update.
`/autostartOff` in the bot, or **Start GlukosMugg when the mug is switched on: No** on the page,
switches it off, and `/autostart` on again. The app may come up before Wi-Fi and the clock: until
the first fetch works it shows the start picture, a curve that becomes a small mug, and tries again
every 10 seconds; only after two minutes without a value does it show a cloud and **ERROR**.

On older firmware, or with auto-start off, the mug shows its clock: the installed MPS stays on the
mug but does not start. Start it again in either of two ways; the stored copy starts and the saved
login is still there:

- **On the mug, no phone needed:** swipe across the touch area below the display until the
  Python icon appears, with a small blinking triangle pointing down beneath it. Press and hold
  the touch area below the triangle until GlukosMugg starts.
- **From the phone:** open the same **Open settings** button and tap **Install or start the app
  on the mug**. Close the page afterwards: for the first three minutes after a phone has
  connected over Bluetooth the mug pauses its glucose checks.

The mug holds one MPS at a time, so installing another app replaces GlukosMugg.

## Use your own MPS ID and settings page

Out of the box the bot and the settings page point at the author's uploaded package (MPS ID
`8808590337`) and the settings page on GitHub Pages, so a cloned copy works without any setup
beyond a bot token. To run your own copy end to end:

1. Register an MPS with BubbleBot `/newMPS` and upload `mpy/` with
   `GLUKOSMUGG_MPS_ID=<your id> npm run upload-mps`.
2. Publish the settings page from your fork: `npm run publish-settings` (publishes to the `gh-pages`
   branch of `origin`, or of `GLUKOSMUGG_PAGES_REMOTE` if set; needs a GitHub remote
   named `origin`; turn on GitHub Pages for the `gh-pages` branch).
3. Start the bot with `GLUKOSMUGG_MPS_ID=<your id>` and
   `GLUKOSMUGG_SETTINGS_URL=https://<you>.github.io/<repo>/settings/`.

## Project layout

```
bot/index.js                  Bubble bot: /bindPixelMug, /installMPY, /settings (en, sv, zh-CN)
mpy/__main__.py               main loop, BLE settings service, which person to show
mpy/config.py                 checks the settings from the page (people, sources, display)
mpy/feeds.py                  one person's source, backup, readings and polling
mpy/cgm.py                    what the sources share: errors, the servers' time and the 5-minute grid
mpy/dexcom.py                 Dexcom Share client (MicroPython)
mpy/libre.py                  LibreLinkUp client
mpy/nightscout.py             Nightscout client (reads the text list line by line)
mpy/graph.py                  32×16 graph, face, number and animations
mpy/forecast.py               the ghost-bar forecast in the two rightmost columns
mpy/weather.py                Open-Meteo weather and its animated view
mpy/drink.py                  the drink's temperature from the mug's sensor and its cup view
mpy/store.py                  keeps the settings in NVS (settings.json as a fallback)
mpy/motion.py                 taps and pouring sand (g_sensor, pixel_dust)
mpy/clock.py                  local time and summer time for night mode and the calendar
mpy/critter.py                the critter's walk, jumps, sled, wave and friend
mpy/extras.py                 snow, hat, flowers and the humming notes
mpy/newyear.py                the New Year countdown, the year and the fireworks (loaded only then)
mpy/steep.py                  the tea timer's ring
mpy/look.py                   the digits, the value rolling over, the slide between views, shaded pictures
mpy/theme.py                  every colour, the see-through panel, the evening's and the night's light
mpy/splash.py                 the start picture and the pictures for SETUP, LOGIN? and ERROR
mpy/views.py                  large number with the time, time in range, night clock, letter
mpy/mps.json                  MPS manifest (name, version)
webapp/                       settings page (Vite), served from GitHub Pages
scripts/upload-mps.mjs        package mpy/ and upload it to an MPS ID
scripts/publish-settings-page.sh  build webapp/ and publish it to gh-pages
scripts/render_mockups.py     draw the pictures in docs/images from mpy/ (needs Pillow)
docs/images/                  mockups of the display and clips of the real mug
```

## Check on a computer

```
npm test
```

runs `tests/test_mug.py` under CPython with the stand-ins in `tests/stubs/` for `micropyxel`,
`requests`, `maopaoBleApp`, `esp32` and `temp` (no network, no mug), then checks that every text of the settings
page exists in English, Swedish and Chinese. The tests cover what matters most for a glucose
display:

- passwords and tokens are stored only in the mug's NVS (or `settings.json` without NVS), survive
  a reinstall, and never appear in what the
  mug reports back, and empty fields keep the stored login;
- invalid settings are rejected and leave the saved ones unchanged;
- a rejected login or token stops all further calls to that source until new settings arrive;
- Nightscout tokens and API secrets, LibreLinkUp's region redirect and account-id, and the
  thinning and filling of readings to the graph's 5-minute steps;
- the backup source takes over when the main one fails, and hands back when it answers;
- two people take turns on the display, it stays on the one who is low, and the state the page
  reads stays under the Bluetooth limit;
- the forecast follows the slope and is left out for old values and gaps;
- the weather place is rounded to about 1 km and is the only thing sent to Open-Meteo, the
  weather waits for glucose, and every kind of weather draws inside the display;
- the drink view stays away on firmware that gives 125 °C, ignores odd readings, shows a cold
  drink once but not one poured out, and reads the sensor every 5 seconds;
- the mug asks once per sensor reading, sooner again only when one is late, and pauses for at most
  three minutes for a connected phone;
- every reading is on the display soon, wherever in the five minutes the mug starts, however late
  the readings are and however wrong its clock is; lost Wi-Fi costs no new login;
- old values turn grey after 16 minutes, also when the mug's clock is not set yet;
- the see-through panel follows its setting.

## Languages

The settings page and the bot are in English, Swedish and Simplified Chinese.

- **Settings page:** Chinese when Bubble runs in Chinese; Swedish when Bubble or the phone is set
  to Swedish (Bubble itself has no Swedish, so a Swedish phone usually runs it in English);
  English otherwise. Add `?lang=en`, `?lang=sv` or `?lang=zh` to the page address to test one.
- **Bot replies:** follow the chat language Bubble reports. The command menu has English and
  Chinese descriptions only, because Bubble's command menu supports just `en`, `zh-CN` and `ja`.
- **Mug screen:** the status words `SETUP`, `LOGIN`, `LOGIN?` and `ERROR` stay in English, because
  the mug's built-in pixel font has Latin letters only. The settings page explains each state in the
  user's language.

## Safety, privacy and trademarks

**Not a medical device.** GlukosMugg is not a medical device and has not been evaluated or
approved by any regulator. Do not use it for diagnosis or treatment, or to decide on insulin, food
or other doses. Your CGM app or receiver and its alarms always come first.

**Values can be late, missing or wrong.** The sources upload readings with a delay, the forecast is
only a straight line through the last 20 minutes, and the mug depends on Wi-Fi and on the
sources' servers. The mug shows a grey face and number when the newest
value is older than 16 minutes. It ages values by their own timestamp, or, while the time is not known yet (for example right
after a power cut), by the time since that value came, on its own timer, so a value
that is not being refreshed still turns grey. It has no alarms and does not warn about highs or lows.

**Privacy.** The logins and tokens go from the settings page to the mug over Bluetooth and are
stored on the mug, unencrypted, in its NVS flash (or `settings.json` on firmware without NVS). The mug talks directly to the sources; the
logins and the glucose values never pass through the bot, Studio, GitHub or any other server. The
settings page only ever gets a masked username or host name back, never a password or token.
Remove the logins (the settings page's "Remove the logins from the mug") before giving the mug
away. With weather on, the mug sends Open-Meteo the chosen place's latitude and longitude,
rounded to two decimals (about 1 km), every 30 minutes, and nothing else; the place search on
the settings page sends what you type to Open-Meteo's geocoding, and the place's name is kept
only in the phone's browser storage. Weather data by [Open-Meteo.com](https://open-meteo.com),
CC BY 4.0.

**Trademarks.** GlukosMugg is not made by, affiliated with or endorsed by Dexcom, Inc., Abbott or
the Nightscout project. Dexcom and Dexcom Share are trademarks of Dexcom, Inc.; FreeStyle Libre
and LibreLinkUp are trademarks of Abbott. The mug uses their follower services, which can change or
stop working at any time. PixelMug is a product of Jeejio.

**No warranty.** Provided as is under the MIT License (see `LICENSE`), without
warranty of any kind. Use at your own risk.
