"""Human-readable titles for LED device names.

LED names follow ``devicename:color:function`` (any part may be empty), e.g.
``tpacpi::lid_logo_dot`` or ``input3::capslock``. The device part is often
numbered differently per boot or machine, so most rules match the function.
"""

from __future__ import annotations

import re

_EXACT = {
    "tpacpi::power": "Power button",
    "tpacpi::lid_logo_dot": "Lid logo dot (the “i” in ThinkPad)",
    "tpacpi::kbd_backlight": "Keyboard backlight",
    "tpacpi::thinklight": "ThinkLight",
    "tpacpi::thinkvantage": "ThinkVantage button",
    "tpacpi::standby": "Standby",
    "tpacpi:orange:batt": "Battery (orange)",
    "tpacpi:green:batt": "Battery (green)",
}

_FUNCTION = {
    "mute": "Speaker mute key",
    "micmute": "Microphone mute key",
    "capslock": "Caps Lock",
    "numlock": "Num Lock",
    "scrolllock": "Scroll Lock",
    "compose": "Compose",
    "kana": "Kana",
    "kbd_backlight": "Keyboard backlight",
    "charging": "Charging",
}

_WIFI = re.compile(r"^phy\d+-led$")


def title(name: str) -> str:
    if name in _EXACT:
        return _EXACT[name]
    if _WIFI.match(name):
        return "Wi-Fi"
    parts = name.split(":")
    function = parts[-1]
    color = parts[1] if len(parts) == 3 else ""
    label = _FUNCTION.get(function) or function.replace("_", " ").replace("-", " ").strip()
    if not label:
        return name
    label = label[0].upper() + label[1:]
    return f"{label} ({color})" if color else label


def matches(name: str, query: str) -> bool:
    """Whether every word of ``query`` occurs in the LED's title or raw name."""
    text = f"{title(name)}\n{name}".casefold()
    return all(word in text for word in query.casefold().split())


# --- triggers -----------------------------------------------------------------

_TRIGGERS = {
    "none": "Manual control",
    "default": "Driver's default",
    "default-on": "Always on",
    "timer": "Blink",
    "oneshot": "Blink once per event",
    "heartbeat": "Heartbeat",
    "pattern": "Custom pattern",
    "activity": "CPU activity, all cores",
    "transient": "Switch on for a while",
    "netdev": "Network device activity",
    "input-events": "Any input activity",
    "backlight": "Follows display backlight",
    "panic": "Kernel panic",
    "audio-mute": "Speaker muted",
    "audio-micmute": "Microphone muted",
    "disk-activity": "Disk activity",
    "disk-read": "Disk reads",
    "disk-write": "Disk writes",
    "mtd": "Flash memory activity",
    "nand-disk": "NAND flash activity",
    "cpu": "CPU activity, any core",
    "usb-gadget": "USB gadget activity",
    "usb-host": "USB host activity",
    "rfkill-any": "Any radio enabled",
    "rfkill-none": "All radios disabled",
    "bluetooth-power": "Bluetooth on",
    "rc-feedback": "Infrared remote received",
    "AC-online": "Power adapter connected",
}

_KBD = {
    "capslock": "Caps Lock",
    "numlock": "Num Lock",
    "scrolllock": "Scroll Lock",
    "kanalock": "Kana Lock",
    "shiftlock": "Shift held",
    "altgrlock": "AltGr held",
    "ctrllock": "Ctrl held",
    "altlock": "Alt held",
    "shiftllock": "Left Shift held",
    "shiftrlock": "Right Shift held",
    "ctrlllock": "Left Ctrl held",
    "ctrlrlock": "Right Ctrl held",
}

_BATTERY = {
    "charging-or-full": "charging or full",
    "charging": "charging",
    "full": "full",
    "charging-blink-full-solid": "blink while charging, steady when full",
    "charging-orange-full-green": "orange while charging, green when full",
}

_WIFI_TRIGGER = {
    "rx": "Wi-Fi receiving",
    "tx": "Wi-Fi sending",
    "assoc": "Wi-Fi connected",
    "radio": "Wi-Fi radio on",
    "tpt": "Wi-Fi throughput",
}

_RADIO_KIND = {"wlan": "Wi-Fi", "bluetooth": "Bluetooth", "wwan": "Mobile broadband"}

_PATTERNS = [
    (re.compile(r"^cpu(\d+)$"), lambda m: f"CPU core {m[1]} activity"),
    (re.compile(r"^kbd-(\w+)$"), lambda m: _KBD.get(m[1]) and f"Keyboard: {_KBD[m[1]]}"),
    (
        re.compile(r"^BAT(\d+)-(.+)$"),
        lambda m: _BATTERY.get(m[2]) and f"Battery {m[1]}: {_BATTERY[m[2]]}",
    ),
    (re.compile(r"^phy\d+(rx|tx|assoc|radio|tpt)$"), lambda m: _WIFI_TRIGGER[m[1]]),
    (re.compile(r"^hci\d+-power$"), lambda m: "Bluetooth adapter on"),
    (re.compile(r"^mmc\d+$"), lambda m: "Memory card activity"),
    (
        re.compile(r"^ucsi-source-psy-\w+:0*(\d+)-online$"),
        lambda m: f"USB-C port {m[1]}: power source connected",
    ),
    (re.compile(r"^.+-online$"), lambda m: "Power supply connected"),
]


def trigger_info(name: str, radios: dict[str, tuple[str, str]] | None = None) -> tuple[str, str]:
    """(label, detail) for a trigger.

    The label is plain language; the detail is the raw kernel name (for rfkill
    triggers also the radio's device name). Unknown triggers get their raw name
    as label and no detail.

    ``radios`` maps rfkill devices (``rfkill0``) to their (type, name), as read
    from /sys/class/rfkill.
    """
    if name in _TRIGGERS:
        return _TRIGGERS[name], name
    if re.fullmatch(r"rfkill\d+", name):
        kind, dev = (radios or {}).get(name, ("", ""))
        if kind:
            return f"{_RADIO_KIND.get(kind, kind)} radio enabled", f"{name} · {dev}"
        return "Radio enabled", name
    for pattern, make in _PATTERNS:
        if (match := pattern.match(name)) and (label := make(match)):
            return label, name
    return name, ""
