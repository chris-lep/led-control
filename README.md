# LED Control

A small GTK 4 app for the LEDs the Linux kernel exposes in `/sys/class/leds`: for example
the mute and mic-mute key LEDs, keyboard backlight and lock keys, and on ThinkPads also
the power button LED and the lid logo dot.

![LED Control: Caps Lock, mic mute, speaker mute and keyboard backlight LEDs with their triggers](docs/screenshot.png)

For every LED you can set:

- the **trigger** (what drives the LED: `none`, `audio-mute`, `disk-activity`, `timer`, …)
- the **brightness** (switch for on/off LEDs, slider for dimmable ones)
- **trigger-specific options**, which appear when the trigger provides them
  (e.g. `delay_on` / `delay_off` for `timer`)

and **reset** one LED or all of them to their defaults.

The **search field** filters the list by title or kernel name, e.g. `mute` or `tpacpi`
(Ctrl+F jumps to it, Esc clears it). **Reset all** still resets every LED, including the
ones the search hides.

**Identify** blinks an LED a few times and then restores its previous state. Drivers
often list LEDs the hardware doesn't have (e.g. Num Lock or ThinkLight on laptops without those lamps), and
software can't tell which ones exist, so this lets you check by looking.

**All changes are temporary.** They are written to sysfs only and are gone after a reboot.

## Running

```sh
bin/led-control          # straight from the repo, or after installing:
led-control              # or "LED Control" in your desktop's app menu
```

The app asks for your password once (polkit) and then runs a small root helper
for the rest of the session. If you cancel, it opens read-only; click **Unlock** to retry.

Requirements:

- `/usr/bin/python3` (3.12 or newer) with PyGObject and GTK 4.12 or newer.
  Package names: `python3-gi gir1.2-gtk-4.0` (Debian/Ubuntu/Mint),
  `python3-gobject gtk4` (Fedora), `python-gobject gtk4` (Arch).
- polkit's `pkexec` and a polkit authentication agent, which every common desktop
  environment runs.

The launcher always uses the system Python, because the Python of a virtual environment
usually has no GTK bindings.

## Install / uninstall (menu entry)

```sh
make install      # per user, into ~/.local; no root needed
make uninstall
```

`make install` creates:

| File | What |
|---|---|
| `~/.local/bin/led-control` | Symlink to `bin/led-control` in this repo |
| `~/.local/share/applications/io.github.chris_lep.LedControl.desktop` | Menu entry, generated from `data/*.desktop.in` |
| `~/.local/share/icons/hicolor/scalable/apps/io.github.chris_lep.LedControl.svg` | Icon |

It then refreshes the desktop database and the user icon cache (the latter only if
`icon-theme.cache` already exists). Because the launcher is a symlink, code changes take
effect without reinstalling. After moving the repo, run `make install` again. Use
`make install PREFIX=/some/dir` to install somewhere else.

To do it by hand:

```sh
mkdir -p ~/.local/bin ~/.local/share/applications ~/.local/share/icons/hicolor/scalable/apps
ln -sfn "$PWD/bin/led-control" ~/.local/bin/led-control
sed "s|@BIN@|$HOME/.local/bin/led-control|" data/io.github.chris_lep.LedControl.desktop.in \
  > ~/.local/share/applications/io.github.chris_lep.LedControl.desktop        # mode 644
install -m 644 data/io.github.chris_lep.LedControl.svg ~/.local/share/icons/hicolor/scalable/apps/
update-desktop-database ~/.local/share/applications
gtk-update-icon-cache -t -f ~/.local/share/icons/hicolor            # if icon-theme.cache exists
```

To remove: delete those three files and run the two update commands again.

## How "defaults" work

The kernel has no "default" setting. So the first time the app runs after a boot, it
records every LED's trigger and brightness in
`~/.cache/led-control/defaults-v2-<boot_id>.json`, and **Reset** returns to that state.
Snapshots from earlier boots are deleted automatically.

If you changed LEDs by hand before opening the app, use the menu entry
**Use current state as defaults** after fixing them, or delete the snapshot file and
reopen the app.

Resetting writes the trigger first, then the brightness, and the brightness only when
the trigger is `none` (any other trigger drives the brightness itself).

### ThinkPad firmware LEDs

`tpacpi::power`, `tpacpi::lid_logo_dot`, `tpacpi::standby`, `tpacpi::thinkvantage` and
similar are driven by the embedded controller, and `thinkpad_acpi` can't read them back.
After boot the kernel reports brightness 0, even though the power LED and the lid dot are
on. The app therefore assumes those two are **on** at boot, and only trusts the reported
value once it has written to the LED itself (recorded in the snapshot as `touched`).
The firmware also switches these two back on when the computer wakes from suspend or
hibernation, while the kernel keeps reporting the last value written. So after every
wake-up the app again assumes they are on, until you change them in the app.
If you change one of these LEDs from a shell, the app can show it wrong.

These LEDs only know on and off (and blink, via the `timer` trigger), although they report
`max_brightness=255`, so the app shows a switch for them.

Other indicators, such as an FnLock LED, a charging LED or the power LED's colour, are
often handled entirely by the firmware. If they don't appear in `/sys/class/leds`, they
can't be controlled from Linux.

## Doing the same by hand

Everything the app does is a plain write to sysfs. LED names vary by machine;
`ls /sys/class/leds` lists yours.

```sh
cat /sys/class/leds/platform::mute/trigger              # [active] trigger is in brackets
echo none | sudo tee /sys/class/leds/platform::mute/trigger
echo 0    | sudo tee /sys/class/leds/platform::mute/brightness
echo audio-mute | sudo tee /sys/class/leds/platform::mute/trigger   # back to default
```

## Layout

| Path | Purpose |
|---|---|
| `src/ledcontrol/sysfs.py` | Read LEDs, triggers and trigger options (no privileges) |
| `src/ledcontrol/helper.py` | Root helper: JSON lines on stdin/stdout, validates every write. Stdlib only, run with `python3 -I` |
| `src/ledcontrol/privileged.py` | Starts the helper via `pkexec` and talks to it |
| `src/ledcontrol/defaults.py` | Per-boot default snapshot and reset logic |
| `src/ledcontrol/names.py` | Readable titles for LEDs and triggers |
| `src/ledcontrol/quirks.py` | Hardware facts sysfs doesn't report (ThinkPad firmware LEDs) |
| `src/ledcontrol/service.py` | GUI-independent operations (set, reset, reset all) |
| `src/ledcontrol/gui.py` | GTK 4 interface |
| `bin/led-control` | Launcher |
| `data/` | Desktop entry template and icon |
| `Makefile` | install / uninstall / test / lint |

The helper only writes regular, writable files located directly in
`/sys/class/leds/<led>/`. It rejects path separators, symlinked attributes, `uevent`,
`max_brightness` and multi-line values.

## Development

The only dev dependencies are pytest and ruff (`[dependency-groups] dev` in
`pyproject.toml`). Activate any Python environment that has them, then:

```sh
make test        # pytest
make test-all    # also the GUI tests, with the system Python (see below)
make lint        # ruff check + format check
```

Or use a specific interpreter without activating anything: `make test PYTHON=/path/to/python`.

For example, with a venv that can see the system's GTK bindings:

```sh
/usr/bin/python3 -m venv --system-site-packages .venv   # Debian/Ubuntu: needs python3-venv
. .venv/bin/activate
pip install pytest ruff                                  # or, with pip 25.1+: pip install --group dev
```

The GUI tests need the system's PyGObject/GTK 4. In an environment whose Python can't
import them, `make test` skips the GUI tests. `make test-all` runs them with the
system Python, borrowing pytest from your environment. This works only if both Python
versions are the same.

All tests use a fake LED tree in a temp directory. None of them touch the real
`/sys/class/leds` or need root.

CI runs lint and all tests, including the GUI tests on a virtual display, on every push
([.github/workflows/ci.yml](.github/workflows/ci.yml)). Changes per version are listed in
[CHANGELOG.md](CHANGELOG.md), and the version lives in `pyproject.toml`.

To release: set the version in `pyproject.toml`, move the changelog entries from
*Unreleased* into a new version section with the date, update the links at the bottom of
the changelog, commit, then tag and push:

```sh
git tag -a v0.2.0 -m "LED Control 0.2.0"
git push origin main v0.2.0
```

The release workflow ([.github/workflows/release.yml](.github/workflows/release.yml)) checks
that the tag matches `pyproject.toml` and runs lint and all tests. Then it creates the GitHub
release, with that version's changelog section as the release notes.

## Security

To report a vulnerability, see [SECURITY.md](SECURITY.md).

## License

MIT. See [LICENSE](LICENSE).
