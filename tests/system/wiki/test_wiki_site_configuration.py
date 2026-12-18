"""The local reader and editor surfaces should match the public Erenshor wiki."""

from __future__ import annotations

import os

import httpx
import pytest

API_URL = os.environ.get("ERENSHOR_WIKI_BASE_URL", "http://localhost:8088") + "/api.php"


def test_anonymous_site_configuration() -> None:
    try:
        response = httpx.get(
            API_URL,
            params={
                "action": "query",
                "format": "json",
                "formatversion": 2,
                "meta": "siteinfo|userinfo",
                "siprop": "general|namespaces|extensiontags",
                "uiprop": "rights|options",
            },
            timeout=10,
        )
    except httpx.ConnectError:
        pytest.skip("wiki-dev is offline")
    response.raise_for_status()
    site = response.json()["query"]
    general = site["general"]
    assert general["mainpage"] == "Erenshor Wiki"
    assert general["maxuploadsize"] == 15 * 1024 * 1024
    assert general["thumblimits"] == {"0": 160, "1": 240, "2": 320}
    assert site["namespaces"]["4"]["name"] == "Erenshor Wiki"
    assert site["namespaces"]["5"]["name"] == "Erenshor Wiki talk"
    assert all(site["namespaces"][key]["subpages"] for key in ("0", "6", "14"))
    assert {"<syntaxhighlight>", "<categorytree>", "<imagemap>", "<poem>"} <= set(site["extensiontags"])
    reader = site["userinfo"]
    assert "read" in reader["rights"]
    assert "edit" not in reader["rights"]
    assert reader["options"]["thumbsize"] == 2
    assert reader["options"]["usecodemirror"] == 1
