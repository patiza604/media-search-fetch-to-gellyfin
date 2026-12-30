# Fire TV "Media" app: change it, rebuild it, put it on the TV

Written 2026-12-25 by Claude (session on Patrick's phone). Read `NOTES.md` (same folder) for what the web app does and why the
sort/filters are what they are. This file is only about the Android app that shows the web app on a TV, and how to get it
onto a TV. Self-contained: you do not need the phone's files to follow it. Do not print `config.py` (tracker cookie, PIN,
music API key) or `~/movies-firetv/wireguard-firestick.conf` (a VPN profile, never inspected or needed so far).

## The pieces

- **Web app** (this folder): `main.py`, user service `movies-app.service`, port 8090, PIN-protected. Public path
  `https://le4-0-104-233mehtalainen.pulsedmedia.com/public-pat604/movies/`. Change `main.py`, then
  `systemctl --user restart movies-app.service` (this forgets PIN sessions, the app asks for the PIN again). Any change here shows
  up on every TV at once; **no APK rebuild is needed** for web-app changes.
- **Android app** (`~/movies-firetv`): a WebView that loads one URL. Package `com.media.hackerfiretv` (was `com.media.firetv`; renamed 2026-12-26 so Projectivy would refresh the tile art), label "Media", debug-signed,
  about 18 KB. Source: `app/src/main/java/com/media/hackerfiretv/MainActivity.java`. The address is the constant `APP_URL`
  (line ~16; the offline/error page button also uses it). **Rebuild only when that URL or the app itself changes.**
- On 2026-12-25 `APP_URL` was changed from the old host `le4-0-105-206moros.pulsedmedia.com` (box migrated 2026-09-23) to
  `le4-0-104-233mehtalainen.pulsedmedia.com`. If the box moves again, that is the one line to change. Backup of the old source:
  `~/movies-firetv/MainActivity.java.bak-oldhost`.

## Rebuild

    cd ~/movies-firetv && ./build.sh        # prints "APK: .../app-debug.apk" at the end

First run downloads JDK 17, Android SDK platform 33 / build-tools and Gradle 7.6.3 into `~/.local` (about 800 MB, took ~10 min on
2026-12-25; the SDK also auto-installs build-tools 30.0.3). Later builds are fast. Run it detached (`nohup ./build.sh > build.log 2>&1 &`)
and read `build.log`; the Gradle step prints nothing for minutes while it downloads. Output:
`~/movies-firetv/app/build/outputs/apk/debug/app-debug.apk`. The APK is split over two dex files: check the host with
`unzip -p app-debug.apk classes2.dex | grep -aoE 'le4-0-[0-9]+-[0-9]+[a-z]+'` (not `classes.dex`).
After a good build copy it to `~/movies-app/static/media-firetv.apk` (served by the web app; the previous copy, with the old host, is
kept as `media-firetv.apk.bak-oldhost`).

## Install on a TV

The seed box cannot reach the TV (home LAN). Do it from any device on the **same Wi-Fi as the TV** that has `adb`
(Patrick's phone has it in Termux/Debian):

    scp seedbox:movies-firetv/app/build/outputs/apk/debug/app-debug.apk .
    adb connect <TV-IP>:5555
    adb -s <TV-IP>:5555 install -r app-debug.apk
    adb -s <TV-IP>:5555 shell am start -n com.media.hackerfiretv/.MainActivity     # should show a PIN keypad

TV prerequisites (Settings > My Fire TV > Developer Options; if hidden: About, select the device name 7 times): **ADB debugging ON**
and **Install unknown apps ON**. Then accept the "Allow USB debugging?" popup on the TV with "Always allow".
Known TVs: Amazon Fire TV `AFTCIBFBD1` at 192.168.1.39 (armeabi-v7a, Fire OS 7 / Android 11), and the Hisense 75U6SF (Fire OS 8.1).
The same APK works on both.

Failure modes seen: `unauthorized` / `failed to authenticate` = popup not accepted, or the adb server was restarted (the TV forgot
the key): toggle ADB debugging off and on, reconnect, accept. `No route to host` = TV asleep, or on a different Wi-Fi/band than the
phone (that was the cause on 2026-12-25). Do not `adb kill-server` casually. A scan for open port 5555 on 192.168.1.0/24 found only
the phone (.83), the TV (.39) and an unidentified `ac8257_demo` at .43 that already trusted the phone; it was left alone.

## The Fire TV's launcher (Projectivy), for context

The TV at 192.168.1.39 runs Projectivy Launcher (`com.spocky.projengmenu`) made the Home target by Home on Fire
(`io.github.toolicious.homeonfire`, accessibility service `HijackService`; Fire OS ignores the normal HOME role). Menu order:
Jellyfin, YouTube, then the rest; the "Media" tile is this app. Most Amazon system tiles are hidden (not uninstalled);
SmartTube and Weekend were uninstalled at Patrick's request, so do not reinstall them. Home on Fire also catches the Fire TV
Settings screens (so "Android settings" bounces to Projectivy); use Projectivy's own System/About shortcut rows, or turn off its
"Replace Home button" for a minute. The full details and the adb tricks for driving Projectivy (touch long-press via
`input swipe X Y X Y 1500` opens an app's menu, Hide/Reorder inside) are in `TV-SETUP-phone-copy.md` next to this file.

## Done and open

Done 2026-12-25: APK rebuilt with the new host, installed on the Fire TV, loads the site and shows the PIN keypad; Patrick confirmed
a TV episode downloaded through it and Jellyfin works. Media tile now third (after Jellyfin and YouTube), moved 2026-12-25 at his request. (Old note: it was first, he may
want it third).

## DAKboard app (2026-12-26)

A second WebView app lives in `~/dakboard-firetv` (package `com.pat.dakboardtv`, label "DAKboard"), built the same way as the Media app:
`cd ~/dakboard-firetv && ./build.sh`, then install from a device on the TV's Wi-Fi with `adb install -r`. First launch opens
https://dakboard.com/link (a pairing code to enter in the owner's DAKboard account); it then remembers the screen it lands on. The
optional `PRIVATE_URL` constant in `MainActivity.java` is empty on purpose: the owner fills it in himself if linking does not persist;
never put that URL or a pairing code in notes, logs or a repo. Details: `TV-SETUP-phone-copy.md`.

Media app art (2026-12-26): banner and icon are Patrick's green graffiti "HACKER" image (from the phone's Downloads folder, `hacker-banner-1280x720.png`), put in `app/src/main/res/drawable/banner.png` (640x360) and `ic_launcher_hacker.png` (512x512). Source backup before this change: `~/movies-firetv-src-backup-20261226.tgz`. `static/media-firetv.apk` is the new build.

## Sandbox gotcha (2026-12-26): page loads but buttons do nothing

The provider's front proxy adds `Content-Security-Policy: sandbox allow-scripts allow-forms ...` (no allow-same-origin) to everything under
`/public-pat604/`. In a sandboxed page `sessionStorage`/`localStorage` throw, which used to kill the whole script (ENTER did nothing).
Fixed in `static/index.html` (storage wrapped in try/catch, D-pad focus navigation added) and `main.py` (CORSMiddleware, because a sandboxed
page's API calls are cross-origin). Backups: `static/index.html.bak-20261226`, `main.py.bak-20261226`. Keep storage access wrapped and keep CORS on if you
change either file. To debug a TV WebView: the debug APK exposes devtools: `adb forward tcp:9333 localabstract:webview_devtools_remote_<pid>`, then
use the Chrome DevTools Protocol on 127.0.0.1:9333 (`/json` lists the page). After a page change run `adb shell pm clear <package>` on the TV to drop its cached copy.

## No PIN, no ENTER screen (2026-12-26)

At Patrick's request the web app opens straight on the search screen and the API accepts any caller. `main.py`: `REQUIRE_PIN = False`.
`static/index.html`: `OPEN_ACCESS = true`. Flip both back (and restart `movies-app.service`) to restore the PIN. Backups:
`main.py.bak-before-openaccess`, `static/index.html.bak-before-openaccess`. Risk accepted by Patrick: the public URL can search the tracker with his
cookie and queue downloads without a login. The PIN, `/api/auth` and the PIN screens are still in the code, just not used.

## PIN once per device (2026-12-26): supersedes "No PIN, no ENTER screen" above

Now: no ENTER screen; the PIN is asked once per device and remembered. `main.py`: `REQUIRE_PIN = True`, device tokens in `devices.json` (mode 600) and
cookie `movies_dev` (1 year, SameSite=None; Secure; set WITHOUT Path because the provider proxy rewrites Path=/ to /movies/, which never matches
/public-pat604/movies/). `/api/me` recognises a known device; `/api/auth` is throttled (8 wrong PINs per 15 min per IP). The page (`static/index.html`)
starts with `/api/me`, else shows the keypad. Forget all devices: delete `devices.json`, restart `movies-app.service`. The Android WebView must accept
third-party cookies (the sandboxed page counts as third-party) and flush them on pause: done in `MainActivity.java`, APK rebuilt (same package).
Browsers that block third-party cookies will ask for the PIN every time. Backups: `*.bak-before-devices`, `MainActivity.java.bak-before-cookies`.

**2026-12-30:** box moved to le3-3-102zion.pulsedmedia.com (replaces the le4-0-104-233 address above); APP_URL rebuilt and installed, previous files kept as *.bak-le4. TV is now at 192.168.1.101.
