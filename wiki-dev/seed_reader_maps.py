"""Install missing preview maps from the local main game export without replacing uploads."""

import argparse
import hashlib
import json
from pathlib import Path

import httpx
from import_pages import csrf_token, login

ROOT = Path(__file__).resolve().parent


def seed(port: int) -> None:
    maps = json.loads((ROOT / "hubs/maps.json").read_text())
    textures = ROOT.parent / "variants/main/unity/ExportedProject/Assets/Texture2D"
    endpoint = f"http://localhost:{port}/api.php"
    with httpx.Client(timeout=60, trust_env=False) as client:
        login(client, endpoint, "WikiSysop", "DevWikiPassword-2026")
        token = csrf_token(client, endpoint)
        for key, source in maps.items():
            name = f"Erenshor {key} map.png"
            path = textures / (source + ".png")
            info = client.get(
                endpoint,
                params={
                    "action": "query",
                    "titles": "File:" + name,
                    "prop": "imageinfo",
                    "iiprop": "sha1",
                    "format": "json",
                    "formatversion": 2,
                },
            ).json()["query"]["pages"][0]
            if info.get("imageinfo"):
                if info["imageinfo"][0]["sha1"] != hashlib.sha1(path.read_bytes(), usedforsecurity=False).hexdigest():
                    raise RuntimeError(f"Different local file: {name}")
                continue
            with path.open("rb") as handle:
                response = client.post(
                    endpoint,
                    data={
                        "action": "upload",
                        "filename": name,
                        "comment": f"Local Erenshor game export, Texture2D/{path.name}",
                        "token": token,
                        "format": "json",
                    },
                    files={"file": (name, handle, "image/png")},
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
