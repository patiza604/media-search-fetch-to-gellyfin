# Fire TV setup (192.168.1.39:5555)

Amazon Fire TV, model AFTCIBFBD1 (`coyote`), MediaTek mt5896, Fire OS 7 (Android 11), 32-bit userspace
(`armeabi-v7a`). Reached over adb from the phone: `adb -s 192.168.1.39:5555 ...` (the phone's own adb is
`127.0.0.1:5555`, so always pass `-s`). Set up 2026-12-25.

## What is installed / configured
- **Projectivy Launcher** (`com.spocky.projengmenu`): onboarding done; notification access and its accessibility
  service (`.services.ProjectivyAccessibilityService`) enabled. Notification access was granted with
  `cmd notification allow_listener com.spocky.projengmenu/com.spocky.projengmenu.services.notification.NotificationListener`.
- **Home on Fire** (`io.github.toolicious.homeonfire`): accessibility service `HijackService` enabled, target =
  Projectivy (picked in its own picker). Fire OS ignores the HOME role (`cmd role add-role-holder` is accepted but
  the Home press still goes to Amazon), so Home on Fire's redirect is what makes Home open Projectivy.
  Accessibility is set with `settings put secure enabled_accessibility_services a/b:c/d` (colon-separated, keep both).
- **Jellyfin** (`org.jellyfin.androidtv`): installed (not yet confirmed connected to the user's server).
- APKs used: home-on-fire (latest), Projectivy 4.74, all from GitHub. SmartTube was installed and then uninstalled
  at the user's request: do not reinstall it.

## Projectivy menu (home row "TV Apps")
Order: Jellyfin, YouTube (Amazon's `com.amazon.firetv.youtube`), then the rest. Hidden (still installed): Disney+,
AirPlay, Alexa Smart Home, Amazon Luna, HD+, Pluto TV, Early Access, and from "Mobile Apps": Amazon Kids, miniTV,
Photos, Silk, Ambient Experience, Calman Ready. Files, Fire TV Profile UI, Gallery, Home also hidden. Appstore stays visible. Uninstalled for real: SmartTube, Weekend (`com.volleygames.phoenix`).
Hidden apps come back through Projectivy "All apps". AirPlay/Alexa/Early Access are system apps: only
`pm uninstall --user 0 <pkg>` could remove them; the user has not asked for that.

## How to drive Projectivy over adb (what worked)
- `input keyevent --longpress` does NOT open the app menu (it launches the app). A touch long-press does:
  `input swipe X Y X Y 1500` on the tile centre (get bounds from `uiautomator dump`), then scroll the side panel with
  `input swipe 1500 900 1500 300 400`, tap "Hide" / "Reorder" at the bounds from the dump. In reorder mode DPAD_LEFT/RIGHT
  move the tile; BACK leaves it (Select launches the app).
- A swipe that starts on the home screen scrolls the whole page; check `dumpsys window | grep mCurrentFocus` first.
- Package names contain `+` (HD+): escape it in grep patterns.
- Helper scripts lived in the Claude scratchpad (`hide.sh`, `hide2.sh`) and are not kept; rewrite if needed.

## Gotchas
- Restarting the phone's adb server dropped the TV's authorization (`unauthorized`, "failed to authenticate"). Fix: on the
  TV, Settings > My Fire TV > Developer Options, toggle ADB debugging off/on, reconnect with `adb connect`, accept the
  popup with "Always allow". Do not run `adb kill-server`/start a new server casually.
- Idle TV goes to Fire TV ambient (`com.amazon.tv.ftvambient`); `KEYCODE_WAKEUP` first. `KEYCODE_SLEEP` turns it off.

## Open
- User asked to "add my Jellyfin" (media for movies, TV shows, music): sign in on the TV to their Jellyfin server.
  Server address/credentials not known to Claude; do not guess them. See also the seed-box `movies-app` notes in
  PHONE-SETUP.md (that targets the separate Hisense 75U6SF).
- Movies/TV/music download app = the seed-box `movies-app` (service `movies-app.service`, port 8090, PIN-protected;
  site `https://le4-0-104-233mehtalainen.pulsedmedia.com/public-pat604/movies/`). Notes: seed box `~/movies-app/NOTES.md`,
  DECISIONS.md "Movie and TV download order". The Fire TV app is a WebView APK (source `~/movies-firetv`, built APK
  `~/movies-app/static/media-firetv.apk`) whose compiled-in `APP_URL` still points at the OLD seed-box host
  (`le4-0-105-206moros...`, box migrated 2026-09-23), so it must be rebuilt with the new host (`build.sh`, ~800 MB
  first run) before installing it on this TV. Not yet done. Never print `config.py` or `wireguard-firestick.conf`.
- 2026-12-25: rebuilt that APK on the seed box with the new host (source backup `~/movies-firetv/MainActivity.java.bak-oldhost`,
  output `~/movies-firetv/app/build/outputs/apk/debug/app-debug.apk`, package `com.media.firetv`, debug-signed, 18 KB; copy on the
  phone in the Claude scratchpad `moviesapk/movies-app.apk`, may be gone: re-`scp seedbox:movies-firetv/app/build/outputs/apk/debug/app-debug.apk`).
  NOT installed yet because the TV's adb is `unauthorized`. Install: `adb -s 192.168.1.39:5555 install -r app-debug.apk`.
  The old copy `~/movies-app/static/media-firetv.apk` still has the old host.
- 2026-12-25 later: adb re-authorized (the TV had been on a different Wi-Fi than the phone: `No route to host`; a subnet scan for
  port 5555 also found 192.168.1.83 = the phone itself and 192.168.1.43 `ac8257_demo` = unknown device, left alone). Rebuilt movies
  APK installed on the TV (`com.media.firetv`, tile label "Media"); it loads the site and shows the PIN keypad (PIN not known to
  Claude). The Media tile landed first in Projectivy's TV Apps row, ahead of Jellyfin/YouTube: ask Patrick where he wants it.
- 2026-12-25 end of session: Patrick confirmed Jellyfin works and a TV episode downloaded through the Media (movies-app) tile. Nothing open except where the Media tile sits in the row.
- 2026-12-25: a self-contained runbook for rebuilding the Media APK and installing it on a TV is on the seed box at `~/movies-app/FIRETV.md` (linked from `~/CLAUDE.md` and `~/movies-app/NOTES.md`), with a copy of this file as `~/movies-app/TV-SETUP-phone-copy.md`. `static/media-firetv.apk` there now has the new host (old one kept as `.bak-oldhost`). Keep both in step with this file.
- 2026-12-25: Media tile moved to third (Jellyfin, YouTube, Media, Amazon Music, ...) at Patrick's request. No open items.
- 2026-12-26: Projectivy's Appstore tile does nothing. `am start -n com.amazon.venezia/.grid.AppsGridLauncherActivity` starts it but focus returns to Projectivy within ~1 s, also with Home on Fire's service switched off (restored afterwards), so it is not the redirect: the Amazon Appstore apparently hands off to Amazon's launcher, which Projectivy now owns as HOME. Not fixed. Installing apps: sideload with `adb -s 192.168.1.39:5555 install -r <apk>` (Patrick asks Claude for the APK or link).
- 2026-12-26: DAKboard app built (no official APK exists; none was sideloaded from mirrors). Own WebView app, package `com.pat.dakboardtv` (was `com.pat.dakboard`),
  label "DAKboard", source on the seed box `~/dakboard-firetv` (copy of the Media app project; build with `./build.sh` there, ~3 min
  first time). Behaviour: first launch loads `https://dakboard.com/link` (shows a pairing code; enter it in Patrick's DAKboard account),
  JS + DOM storage + persistent cookies, after linking it remembers the page it landed on (kept in the app's private storage on the TV)
  and reopens it, full screen, screen kept on, auto-reload when the network drops, leanback launcher entry + banner. Optional
  `PRIVATE_URL` constant in `MainActivity.java` (empty): only Patrick fills it in if linking does not persist. Never write his private
  screen URL or a pairing code into notes, logs or a repo. TV: Fire OS 11 (sdk 30), Amazon WebView 150 (Chromium 150): not too old.
  Installed with `adb -s 192.168.1.39:5555 install -r app-debug.apk`; APK copy on the phone is in the Claude scratchpad only.
- 2026-12-26: DAKboard app now uses DAKboard's own logos (tile icon + 16:9 banner built from the logo files on static.dakboard.com, composed with PIL on the seed box; sources `app/src/main/res/drawable/banner.png`, `ic_launcher_dak.png`). Projectivy order: Jellyfin, YouTube, DAKboard, Media, Amazon Music, ... The link is for Patrick's wife's DAKboard account; she will enter the pairing code later. A reinstall with `install -r` keeps the app's cookies and saved link. `adb exec-out screencap` is slow on this TV (>30 s); `uiautomator dump` is faster for reading the screen.
- 2026-12-26: Projectivy kept showing the OLD tile art for `com.pat.dakboard` even after `install -r`, a reinstall and a Projectivy restart (it caches per package name; `pm clear` on Projectivy would wipe the whole setup, so don't). Fix that worked: rebuild under a new package id (`com.pat.dakboardtv`, java dir `com/pat/dakboardtv`), uninstall the old one, install, reorder (new tile lands first). Same trick for any app whose icon needs to change.
- 2026-12-26: Media app (movies-app WebView) now uses Patrick's green graffiti "HACKER" banner/icon (`/sdcard/Download/hacker-banner-1280x720.png` on the phone). Same Projectivy-cache fix: package renamed `com.media.firetv` -> `com.media.hackerfiretv`, old one uninstalled. Row: Jellyfin, YouTube, DAKboard, Media, Amazon Music, ... Seed-box source backup `~/movies-firetv-src-backup-20261226.tgz`; `~/movies-app/static/media-firetv.apk` updated. Any older note saying `com.media.firetv` means this app under its old name.
- 2026-12-26: BUG "Media app: ENTER / remote does nothing". Cause: the provider's front proxy serves every `/public-pat604/...` page with
  `Content-Security-Policy: sandbox allow-scripts allow-forms ...` (no `allow-same-origin`), so `sessionStorage` throws SecurityError on the
  page's first script line, the rest of the script never runs (`let pinVal` stays uninitialised) and ENTER's `showPin()` fails. Probably new
  on the migrated host. The remote itself was fine (key and click events reached the page). Found by attaching to the WebView over
  devtools (`adb forward tcp:9333 localabstract:webview_devtools_remote_<pid>`; the debug APK exposes it) and calling `showPin()` in a try/catch.
  Fixes on the seed box (backups `*.bak-20261226`): `static/index.html` now wraps storage in try/catch (`store.get/set/del`) and has a
  D-pad navigation script (arrow keys move focus between buttons, focuses the first button on load); `main.py` has `CORSMiddleware`
  (`*`, GET/POST/OPTIONS, Authorization+Content-Type) because a sandboxed page has an opaque origin, so its API calls are cross-origin
  (auth is a bearer token, no cookies). Verified on the TV: Select opens the keypad, arrows move 1>2>5>8>7>4. The same fix is needed for any
  new page served under `/public-...`. After changing the page, clear the TV app's cached copy: `adb shell pm clear com.media.hackerfiretv`.
- 2026-12-26: Patrick asked for NO ENTER screen and NO PIN in the movies-app (TV app, and the same page in Chrome on his phone). Done on the seed
  box: `main.py` has `REQUIRE_PIN = False` (any caller is accepted; the page invents a random bearer value so each device keeps its own
  search results) and `static/index.html` has `OPEN_ACCESS = true` (starts on the search screen). To bring the PIN back: set `REQUIRE_PIN = True`
  and `OPEN_ACCESS = false`, restart `movies-app.service`. Backups: `main.py.bak-before-openaccess`, `static/index.html.bak-before-openaccess`.
  Trade-off told to Patrick: anyone who finds the public URL can search the tracker with his account cookie and start downloads on the box.
  Verified on the TV: opens straight on MOVIES / TV SHOWS / MUSIC search.
- 2026-12-26 (SUPERSEDES the "no PIN" entry above): Patrick wanted no ENTER screen but the PIN asked ONCE per device, then remembered (kids' phones, his
  phone, the TV). Implemented on the seed box: `main.py` `REQUIRE_PIN = True` again, plus device memory: a correct PIN returns a random device token
  stored in `~/movies-app/devices.json` (mode 600) and in cookie `movies_dev` (1 year, HttpOnly, Secure, SameSite=None); `GET /api/me` returns the
  token for a known cookie; the page starts with `/api/me`, goes straight to search if known, else shows the PIN keypad (landing/ENTER skipped).
  Wrong PINs are throttled (8 per 15 min per IP, then HTTP 429). To forget all devices: delete `devices.json`, restart `movies-app.service`.
  GOTCHAS found: (1) the provider proxy rewrites a cookie `Path=/` to `/movies/`, which never matches `/public-pat604/movies/...`, so the cookie
  is set WITHOUT Path (`path=None`) and the browser's default path (`.../movies/api`) works for both `/api/auth` and `/api/me`; (2) the sandboxed page
  counts as third-party, so the Android WebView needs `CookieManager.setAcceptThirdPartyCookies(webView, true)` and `flush()` on pause: the Media
  APK was rebuilt with that (same package `com.media.hackerfiretv`, `adb install -r`, tile unchanged); (3) a phone browser that blocks third-party
  cookies (strict settings, incognito, maybe iOS Safari) will simply ask for the PIN every time. Verified on the TV: PIN keypad first (no ENTER), PIN
  typed once with the remote (Claude typed it from the server config without printing it), force-stop and relaunch opened straight on search.
  Backups: `main.py.bak-before-devices`, `static/index.html.bak-before-devices`, `MainActivity.java.bak-before-cookies`.
- 2026-12-26: ENTER no longer flashes on reload: `#screen-landing` starts without `active` (page is blank until `/api/me` answers). `main.py` also sends `Cache-Control: no-cache` for non-API paths so page edits reach TVs/phones at once (before, the TV WebView kept a cached `index.html` until `pm clear`). Backups `static/index.html.bak-before-noenter`, `main.py.bak-before-nocache`.
- 2026-12-26: Plex installed (`com.plexapp.android` 2026.24.0, versionCode 971050640, minSdk 24, `armeabi-v7a` only). Source: Plex publishes no Fire TV APK itself
  (forum: "Plex does not offer it to Download"; the Amazon Appstore tile does not open on this TV); Patrick downloaded the "Amazon Appstore Fire TV and Tablet
  version" from APKMirror on his phone (APKMirror returns 403 to scripts, do not try to scrape it). The phone's browser left it as a hidden
  `/sdcard/Download/.pending-...plexapp...apkmirror.com.apk` (complete, valid zip, 89.7 MB), copied to the scratchpad and installed with `adb install -r`. Launches
  to the welcome screen (Sign In / Skip Sign Up / Sign Up); Claude did not sign in (Patrick's own account). Tile "Plex" landed first in Projectivy's TV Apps row
  (Plex, Jellyfin, YouTube, DAKboard, Media, ...): position not decided yet. Alternative if it misbehaves: Plezy (open-source Plex client, GitHub releases).

