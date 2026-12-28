"""Install missing preview maps from the main export and interactive map gallery without replacing uploads."""

import argparse
import hashlib
import json
from pathlib import Path

import httpx
from import_pages import csrf_token, login

ROOT = Path(__file__).resolve().parent


def seed(port: int) -> None:
    upload(port, map_files())


def map_files() -> dict[str, Path]:
    maps = json.loads((ROOT / "hubs/maps.json").read_text())
    textures = ROOT.parent / "variants/main/unity/ExportedProject/Assets/Texture2D"
    sources = {f"Erenshor {key} map.png": textures / (source + ".png") for key, source in maps.items()}
    # Zone photograph shows the overhead view of Detention, which has no photograph.
    sources["Erenshor Detention overview.jpg"] = ROOT.parent / "src/maps/static/maps/Detention.jpg"
    return sources


def missing_files(client: httpx.Client, endpoint: str, sources: dict[str, Path]) -> dict[str, Path]:
    """Check all sources and conflicts before uploading the first missing file."""
    missing = {}
    for name, path in sources.items():
        digest = hashlib.sha1(path.read_bytes(), usedforsecurity=False).hexdigest()
        response = client.get(
            endpoint,
            params={
                "action": "query",
                "titles": "File:" + name,
                "prop": "imageinfo",
                "iiprop": "sha1",
                "format": "json",
                "formatversion": 2,
            },
        )
        response.raise_for_status()
        info = response.json()["query"]["pages"][0]
        if info.get("missing"):
            missing[name] = path
        elif not info.get("imageinfo") or info["imageinfo"][0]["sha1"] != digest:
            raise RuntimeError(f"Different local file or existing description: {name}")
    return missing


def upload(port: int, sources: dict[str, Path], *, check_only: bool = False) -> None:
    endpoint = f"http://localhost:{port}/api.php"
    with httpx.Client(timeout=60, trust_env=False) as client:
        missing = missing_files(client, endpoint, sources)
        print(f"{len(sources)} checked, {len(missing)} missing")
        if check_only:
            if missing:
                raise SystemExit("\n".join(missing))
            return
        if not missing:
            return
        login(client, endpoint, "WikiSysop", "DevWikiPassword-2026")
        token = csrf_token(client, endpoint)
        for name, path in missing.items():
            with path.open("rb") as handle:
                response = client.post(
                    endpoint,
                    data={
                        "action": "upload",
                        "filename": name,
                        "comment": f"Local Erenshor preview from {path.name}",
                        "token": token,
                        "format": "json",
                    },
                    files={"file": (name, handle, "image/jpeg" if path.suffix == ".jpg" else "image/png")},
                )
            response.raise_for_status()
            result = response.json()
            if result.get("upload", {}).get("result") != "Success":
                raise RuntimeError(f"{name}: {result.get('error') or result['upload'].get('warnings')}")
            print("Uploaded", name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=8088, type=int)
    seed(parser.parse_args().port)
