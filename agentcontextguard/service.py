"""Install a user unit for a stable AppImage, without starting a watcher."""

import os
from pathlib import Path
import shlex

from . import Refusal, require
from .setup import save


UNIT = "agent-context-guard.service"
DESTINATION = "~/.local/bin/AgentContextGuard-x86_64.AppImage"


def unsafe_roots(config_home):
    home = Path.home()
    yield from (Path("/tmp"), Path("/var/tmp"), Path("/run"), Path("/dev/shm"),
                home / "Downloads")
    for key in ("TMPDIR", "TMP", "TEMP", "XDG_RUNTIME_DIR", "XDG_DOWNLOAD_DIR"):
        value = os.environ.get(key)
        if value and Path(value).is_absolute():
            yield Path(value)
    # Read the standard quoted XDG path without sourcing shell code.
    try:
        lines = (config_home / "user-dirs.dirs").read_text().splitlines()
    except FileNotFoundError:
        return
    for line in lines:
        if line.startswith("XDG_DOWNLOAD_DIR="):
            parts = shlex.split(line.partition("=")[2], comments=True)
            if len(parts) == 1:
                raw = parts[0]
                path = home / raw[6:] if raw.startswith("$HOME/") else Path(raw)
                if path.is_absolute() and path != home:
                    yield path


def image_path(config_home):
    raw = os.environ.get("APPIMAGE")
    require(raw and Path(raw).is_absolute() and os.environ.get("APPDIR"),
            "install-service must be run from the AgentContextGuard AppImage")
    path = Path(raw).resolve(strict=True)
    for root in unsafe_roots(config_home):
        # Check both the launch path and the actual file behind any links.
        if (Path(os.path.abspath(raw)).is_relative_to(root)
                or path.is_relative_to(root.resolve())):
            raise Refusal("refusing a temporary or download location. Move the AppImage to "
                          f"{DESTINATION} and run it there with install-service")
    require(path.is_file() and os.access(path, os.X_OK), "expected an executable AppImage")
    require(str(path).isprintable() and not any(c in str(path) for c in '"\\$%'),
            f"unsupported path characters. Move the AppImage to {DESTINATION}")
    with path.open("rb") as stream:
        header = stream.read(11)
    require(header[:4] == b"\x7fELF" and header[8:] == b"AI\x02",
            "expected a type 2 AppImage")
    return path


def install(config_home):
    image = image_path(config_home)
    unit = config_home / "systemd" / "user" / UNIT
    text = f"""[Unit]
Description=AgentContextGuard context monitor

[Service]
ExecStart="{image}" watch
Restart=on-failure
RestartPreventExitStatus=2
RestartSec=15
UMask=0077

[Install]
WantedBy=default.target
"""
    try:
        save(unit, text)
    except FileExistsError:
        raise Refusal(f"{unit} already exists. Review it before replacing it.") from None
    print(f"Installed {unit}. No watcher started. Keep the AppImage at {image}.")
    print("After setup and dry-run, enable monitoring with:")
    print("systemctl --user daemon-reload")
    print(f"systemctl --user enable --now {UNIT}")
    return 0
