"""Select a local mirror for the reader browser checks."""

import os


def reader_origin():
    port = int(os.environ.get("WIKI_READER_PORT", "8088"))
    if not 1024 <= port <= 65535:
        raise ValueError("Choose a local wiki port")
    return f"http://localhost:{port}"
