"""The separate copy of the game that every capture runs in.

A capture session creates characters, changes quests and stops the clock. In the
Steam bottle that would touch the player's saves, settings and Steam Cloud, and
other mods would draw into the pictures. ``set_up`` therefore builds a CrossOver
bottle of its own: a clone of the installed game with only the capture mods, no
Steam client and no links to personal folders. Its saves are disposable.

The clone shares unchanged blocks with the installed game (APFS), so it takes
little space. It is stale once Steam updates the installed game, so ``ready``
compares the builds and a capture refuses a stale copy.
"""

from __future__ import annotations

import json
import re
import shutil
import socket
import subprocess
import tempfile
import zipfile
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from erenshor.application.mods.local_workflow import CROSSOVER_START, activate_loader, bepinex_plugins_dir
from erenshor.application.process_session import ProcessIdentity, read_process_identity, terminate_processes
from erenshor.infrastructure.steam.installation import (
    CROSSOVER_BOTTLES_ROOT,
    GameInstallation,
    read_manifest_fields,
)

__all__ = [
    "BOTTLE",
    "MARKER",
    "CaptureGame",
    "CaptureGameError",
    "busy_ports",
    "end_background_processes",
    "launch_command",
    "mod_installed",
    "ready",
    "remove",
    "set_up",
]

BOTTLE = "Erenshor Capture"
# Written into the bottle before anything else and into the game folder at the end.
# The first proves that this module made the bottle, so remove() may delete it. The
# second tells the capture mod that it may create characters and change the world.
MARKER = "erenshor-capture.json"
SAVE_FOLDER = Path("drive_c/users/crossover/AppData/LocalLow/Burgee Media/Erenshor")
HOTREPL_PORT = 18590
CAPTURE_PORT = 18587
# Smaller than any display in use, because macOS shrinks a window that does not fit.
# A picture can have more pixels than this on a display with another scale. Pictures
# were only taken on the built-in display, so compare sizes before using another one.
WINDOW = (1600, 900)
# Some of the game's buttons use Arial, and a new bottle lacks it, so their labels would be blank.
ARIAL = Path("/System/Library/Fonts/Supplemental/Arial.ttf")
# The line of CrossOver's Mac settings that the one for sharp windows follows.
_MAC_DRIVER = '"AllowSetGamma"=dword:00000000'
# How ps shows a program that runs in Wine.
WINDOWS_COMMAND = re.compile(r"[A-Za-z]:\\")

Runner = Callable[[Sequence[str]], None]


class CaptureGameError(ValueError):
    """The capture copy is absent, stale, or not ours to change."""


@dataclass(frozen=True, slots=True)
class CaptureGame:
    """A usable capture copy of one variant."""

    bottle_dir: Path
    path: Path
    build: str

    @property
    def saves(self) -> Path:
        return self.bottle_dir / SAVE_FOLDER


def _run(command: Sequence[str]) -> None:
    result = subprocess.run(list(command), check=False, capture_output=True, text=True)
    if result.returncode != 0:
        raise CaptureGameError(f"{Path(command[0]).name} failed: {result.stderr.strip() or result.stdout.strip()}")


def _installed_build(installation: GameInstallation) -> str:
    build = read_manifest_fields(installation.manifest, {"buildid"}).get("buildid")
    if not build:
        raise CaptureGameError(f"Steam app manifest has no buildid: {installation.manifest}")
    return build


def _game_dir(bottle_dir: Path, variant: str) -> Path:
    return bottle_dir / "drive_c" / "Games" / variant / "Erenshor"


def _require_ours(bottle_dir: Path) -> None:
    if not (bottle_dir / MARKER).is_file():
        raise CaptureGameError(
            f"{bottle_dir} was not created by `erenshor capture setup`. "
            "Rename or delete that bottle in CrossOver first."
        )


def _remove_personal_links(bottle_dir: Path) -> None:
    """Replace the links that CrossOver makes to the Mac's personal folders with empty folders.

    The Z: drive stays, because the game writes its pictures through it.
    """
    for user in (bottle_dir / "drive_c" / "users").iterdir():
        for folder in (*user.iterdir(), *(user / "Desktop").glob("*")):
            if folder.is_symlink():
                folder.unlink()
                folder.mkdir()
    (bottle_dir / "dosdevices" / "y:").unlink(missing_ok=True)


def set_up(
    installation: GameInstallation,
    variant: str,
    capture_mod: Path,
    *,
    bottles_root: Path = CROSSOVER_BOTTLES_ROOT,
    run: Runner = _run,
) -> CaptureGame:
    """Create or refresh the capture copy of ``variant``.

    The new clone replaces the previous one only when it is complete, and an
    unfinished bottle is deleted, so an interruption never leaves a copy that
    ``ready`` accepts.
    """
    build = _installed_build(installation)
    hotrepl = bepinex_plugins_dir(installation.path) / "HotRepl"
    for required, name in ((capture_mod, "MapTileCapture build"), (hotrepl, "HotRepl plugin")):
        if not required.exists():
            raise CaptureGameError(f"{name} not found: {required}")

    bottle_dir = bottles_root / BOTTLE
    created = not bottle_dir.exists()
    if not created:
        _require_ours(bottle_dir)
    staged = _game_dir(bottle_dir, variant).with_name("Erenshor.new")
    try:
        if created:
            run(
                (
                    str(CROSSOVER_START.with_name("cxbottle")),
                    "--bottle",
                    BOTTLE,
                    "--create",
                    "--template",
                    "win10_64",
                    "--description",
                    "Erenshor for wiki captures. Disposable: erenshor capture setup rebuilds it.",
                )
            )
            (bottle_dir / MARKER).write_text(json.dumps({"createdBy": "erenshor capture setup"}) + "\n")
        _remove_personal_links(bottle_dir)
        fonts = bottle_dir / "drive_c" / "windows" / "Fonts"
        fonts.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ARIAL, fonts / "arial.ttf")
        shutil.rmtree(staged, ignore_errors=True)
        staged.parent.mkdir(parents=True, exist_ok=True)
        # The development shell puts GNU cp first, which cannot make an APFS clone.
        run(("/bin/cp", "-cRp", str(installation.path), str(staged)))
        shutil.rmtree(staged / "plugins", ignore_errors=True)
        plugins = bepinex_plugins_dir(staged)
        shutil.rmtree(plugins, ignore_errors=True)
        plugins.mkdir(parents=True)
        shutil.copytree(hotrepl, plugins / "HotRepl")
        shutil.copy2(capture_mod, plugins / capture_mod.name)
        activate_loader(staged, "bepinex")
        (staged / MARKER).write_text(json.dumps({"variant": variant, "build": build}) + "\n")
    except BaseException:
        shutil.rmtree(bottle_dir if created else staged, ignore_errors=True)
        raise
    game = _game_dir(bottle_dir, variant)
    shutil.rmtree(game, ignore_errors=True)
    staged.rename(game)
    return CaptureGame(bottle_dir, game, build)


def ready(installation: GameInstallation, variant: str, *, bottles_root: Path = CROSSOVER_BOTTLES_ROOT) -> CaptureGame:
    """Return the capture copy, or raise when it is missing or older than the installed game."""
    bottle_dir = bottles_root / BOTTLE
    game = _game_dir(bottle_dir, variant)
    marker = game / MARKER
    if not marker.is_file():
        raise CaptureGameError(f"No capture copy of {variant}. Run `erenshor capture setup`.")
    build = str(json.loads(marker.read_text())["build"])
    installed = _installed_build(installation)
    if build != installed:
        raise CaptureGameError(
            f"The capture copy has build {build}, and Steam installed build {installed}. Run `erenshor capture setup`."
        )
    return CaptureGame(bottle_dir, game, build)


def remove(*, bottles_root: Path = CROSSOVER_BOTTLES_ROOT) -> bool:
    """Delete the capture bottle. Returns False when there is none."""
    bottle_dir = bottles_root / BOTTLE
    if not bottle_dir.exists():
        return False
    _require_ours(bottle_dir)
    shutil.rmtree(bottle_dir)
    return True


def _bottle_processes(bottle_dir: Path) -> list[ProcessIdentity]:
    """Return the Windows processes whose current folder is in the bottle.

    macOS hides the environment of Wine processes, so WINEPREFIX cannot identify them.
    """
    listing = subprocess.run(
        ["/usr/sbin/lsof", "-w", "-d", "cwd", "-F", "pn"], check=False, capture_output=True, text=True
    )
    pid = 0
    found = []
    for line in listing.stdout.splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and Path(line[1:]).is_relative_to(bottle_dir):
            identity = read_process_identity(pid)
            if identity is not None and WINDOWS_COMMAND.match(identity.command):
                found.append(identity)
    return found


def end_background_processes(
    *,
    bottles_root: Path = CROSSOVER_BOTTLES_ROOT,
    processes: Callable[[Path], list[ProcessIdentity]] = _bottle_processes,
    terminate: Callable[[list[ProcessIdentity]], None] = terminate_processes,
) -> int:
    """End the Wine services that a stopped game leaves in the capture bottle, and return their number.

    Wine starts them in process groups of their own, so stopping the game's group
    ends their server and leaves them running. While a program still runs in the
    bottle, they are in use and stay.
    """
    running = processes(bottles_root / BOTTLE)
    if not running or any(not process.command.lower().startswith("c:\\windows\\") for process in running):
        return 0
    terminate(running)
    return len(running)


def busy_ports(ports: Sequence[int] = (HOTREPL_PORT, CAPTURE_PORT)) -> list[int]:
    """Return the capture ports that a program holds, such as a modded game that someone is playing."""
    busy = []
    for port in ports:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.settimeout(1)
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                busy.append(port)
    return busy


def launch_command(game: CaptureGame) -> tuple[str, ...]:
    """Start the copy in a window of a fixed size and without sound."""
    width, height = WINDOW
    return (
        str(CROSSOVER_START),
        "--bottle",
        BOTTLE,
        "--dll",
        "winhttp=n,b;winecoreaudio.drv=d",
        "--wait-children",
        "--workdir",
        str(game.path),
        str(game.path / "Erenshor.exe"),
        "-screen-fullscreen",
        "0",
        "-screen-width",
        str(width),
        "-screen-height",
        str(height),
    )


@contextmanager
def mod_installed(game: CaptureGame, package: Path, config_names: Sequence[str]) -> Iterator[None]:
    """Put a mod with its default settings into the capture copy for the block, and remove it afterwards.

    The window also gets the display's full number of pixels. Without that, macOS
    limits it to about 1800 x 1000, and a mod's text would be too coarse for a picture.
    """
    bepinex = game.path / "BepInEx"
    registry = game.bottle_dir / "user.reg"
    before = registry.read_text(encoding="utf-8")
    sharp = before.replace(_MAC_DRIVER, f'{_MAC_DRIVER}\n"RetinaMode"="y"', 1)
    if sharp == before:
        raise CaptureGameError(f"{registry} has no setting {_MAC_DRIVER}.")
    with zipfile.ZipFile(package) as archive:
        members = [name for name in archive.namelist() if name.startswith("plugins/") and not name.endswith("/")]
        folders = {name.split("/")[1] for name in members}
        if not members or any((bepinex / "plugins" / folder).exists() for folder in folders):
            raise CaptureGameError(f"{package.name} has no plugins, or the capture copy still has the mod.")
        with tempfile.TemporaryDirectory() as kept:
            shutil.copytree(bepinex / "config", kept, dirs_exist_ok=True)
            try:
                for name in config_names:
                    _delete(bepinex / "config" / name)
                archive.extractall(bepinex, members)
                registry.write_text(sharp, encoding="utf-8")
                yield
            finally:
                for folder in folders:
                    _delete(bepinex / "plugins" / folder)
                shutil.rmtree(bepinex / "config")
                shutil.copytree(kept, bepinex / "config")
                after = registry.read_text(encoding="utf-8")
                registry.write_text(after.replace('"RetinaMode"="y"\n', ""), encoding="utf-8")


def _delete(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)
