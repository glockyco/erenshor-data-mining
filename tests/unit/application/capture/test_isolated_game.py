"""The capture copy must never be stale, half built, or somebody else's bottle."""

from __future__ import annotations

import shutil
import socket
from collections.abc import Sequence
from pathlib import Path

import pytest

from erenshor.application.capture import isolated_game
from erenshor.application.capture.isolated_game import BOTTLE, CaptureGameError, busy_ports, ready, remove, set_up
from erenshor.application.process_session import ProcessIdentity
from erenshor.infrastructure.steam.installation import GameInstallation


@pytest.fixture
def installed(tmp_path: Path) -> GameInstallation:
    game = tmp_path / "steam" / "Erenshor"
    for file in (
        "Erenshor.exe",
        "winhttp.dll",
        "winhttp.bepinex.dll",
        "winhttp.lunaris.dll",
        "BepInEx/plugins/HotRepl/HotRepl.dll",
        "BepInEx/plugins/JusticeForF7/JusticeForF7.dll",
        "plugins/AdventureGuide.dll",
    ):
        (game / file).parent.mkdir(parents=True, exist_ok=True)
        (game / file).write_text("lunaris" if file in ("winhttp.dll", "winhttp.lunaris.dll") else file)
    manifest = tmp_path / "steam" / "appmanifest.acf"
    manifest.write_text('"AppState"\n{\n\t"buildid"\t\t"100"\n}\n')
    return GameInstallation(game, manifest, "Steam")


@pytest.fixture(autouse=True)
def font(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    arial = tmp_path / "Arial.ttf"
    arial.write_text("font")
    monkeypatch.setattr(isolated_game, "ARIAL", arial)


@pytest.fixture
def mod(tmp_path: Path) -> Path:
    dll = tmp_path / "MapTileCapture.dll"
    dll.write_text("mod")
    return dll


class Tools:
    """Stands in for cxbottle and cp, and can fail while it copies the game."""

    def __init__(self, bottles: Path, personal: Path, *, fail_copy: bool = False) -> None:
        self.bottles, self.personal, self.fail_copy = bottles, personal, fail_copy

    def __call__(self, command: Sequence[str]) -> None:
        if command[0] == "/bin/cp":
            shutil.copytree(command[2], command[3])
            if self.fail_copy:
                raise CaptureGameError("disk full")
            return
        user = self.bottles / BOTTLE / "drive_c/users/crossover"
        (user / "Desktop").mkdir(parents=True)
        (user / "Documents").symlink_to(self.personal)
        (user / "Desktop" / "My Mac Desktop").symlink_to(self.personal)
        devices = self.bottles / BOTTLE / "dosdevices"
        devices.mkdir()
        (devices / "y:").symlink_to(self.personal)
        (devices / "z:").symlink_to("/")


def test_setup_leaves_out_other_mods_and_personal_folders(
    tmp_path: Path, installed: GameInstallation, mod: Path
) -> None:
    personal = tmp_path / "home"
    personal.mkdir()
    (personal / "letter.txt").write_text("mine")
    bottles = tmp_path / "bottles"

    game = set_up(installed, "main", mod, bottles_root=bottles, run=Tools(bottles, personal))

    plugins = sorted(p.relative_to(game.path).as_posix() for p in game.path.rglob("*.dll") if "lugins" in p.as_posix())
    assert plugins == ["BepInEx/plugins/HotRepl/HotRepl.dll", "BepInEx/plugins/MapTileCapture.dll"]
    assert (game.path / "winhttp.dll").read_text() == "winhttp.bepinex.dll"
    links = [p.name for p in (bottles / BOTTLE).rglob("*") if p.is_symlink()]
    assert links == ["z:"]
    assert (bottles / BOTTLE / "drive_c/windows/Fonts/arial.ttf").read_text() == "font"
    assert (personal / "letter.txt").read_text() == "mine"
    assert ready(installed, "main", bottles_root=bottles) == game


def test_a_copy_of_an_older_build_is_refused(tmp_path: Path, installed: GameInstallation, mod: Path) -> None:
    bottles = tmp_path / "bottles"
    set_up(installed, "main", mod, bottles_root=bottles, run=Tools(bottles, tmp_path))
    installed.manifest.write_text('"AppState"\n{\n\t"buildid"\t\t"101"\n}\n')

    with pytest.raises(CaptureGameError, match=r"build 100.*build 101"):
        ready(installed, "main", bottles_root=bottles)


def test_a_failed_first_setup_leaves_no_bottle(tmp_path: Path, installed: GameInstallation, mod: Path) -> None:
    bottles = tmp_path / "bottles"
    with pytest.raises(CaptureGameError, match="disk full"):
        set_up(installed, "main", mod, bottles_root=bottles, run=Tools(bottles, tmp_path, fail_copy=True))
    assert not (bottles / BOTTLE).exists()


def test_a_failed_refresh_keeps_the_previous_copy(tmp_path: Path, installed: GameInstallation, mod: Path) -> None:
    bottles = tmp_path / "bottles"
    game = set_up(installed, "main", mod, bottles_root=bottles, run=Tools(bottles, tmp_path))
    with pytest.raises(CaptureGameError, match="disk full"):
        set_up(installed, "main", mod, bottles_root=bottles, run=Tools(bottles, tmp_path, fail_copy=True))
    assert ready(installed, "main", bottles_root=bottles) == game
    assert not game.path.with_name("Erenshor.new").exists()


def test_a_bottle_that_setup_did_not_make_is_left_alone(tmp_path: Path, installed: GameInstallation, mod: Path) -> None:
    bottles = tmp_path / "bottles"
    keep = bottles / BOTTLE / "save.txt"
    keep.parent.mkdir(parents=True)
    keep.write_text("precious")
    with pytest.raises(CaptureGameError, match="was not created by"):
        set_up(installed, "main", mod, bottles_root=bottles, run=Tools(bottles, tmp_path))
    with pytest.raises(CaptureGameError, match="was not created by"):
        remove(bottles_root=bottles)
    assert keep.read_text() == "precious"


def test_a_port_that_another_game_holds_is_reported() -> None:
    with socket.create_server(("127.0.0.1", 0)) as server:
        port = server.getsockname()[1]
        assert busy_ports([port]) == [port]
    assert busy_ports([port]) == []


def test_the_window_has_a_fixed_size(tmp_path: Path) -> None:
    game = isolated_game.CaptureGame(tmp_path, tmp_path / "Erenshor", "100")
    command = isolated_game.launch_command(game)
    assert command[command.index("--bottle") + 1] == BOTTLE
    assert command[-4:] == ("-screen-width", "1600", "-screen-height", "900")


@pytest.mark.parametrize(
    ("commands", "ended"),
    [
        (["C:\\windows\\system32\\services.exe", "C:\\windows\\system32\\rpcss.exe"], 2),
        (["C:\\windows\\system32\\services.exe", "C:\\Games\\main\\Erenshor\\Erenshor.exe"], 0),
        ([], 0),
    ],
)
def test_wine_services_end_only_after_the_game(tmp_path: Path, commands: list[str], ended: int) -> None:
    running = [ProcessIdentity(pid, pid, "start", command) for pid, command in enumerate(commands, 1)]
    terminated: list[ProcessIdentity] = []

    count = isolated_game.end_background_processes(
        bottles_root=tmp_path, processes=lambda _bottle: running, terminate=terminated.extend
    )

    assert count == ended
    assert terminated == running[:ended]
