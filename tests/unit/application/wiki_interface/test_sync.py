from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from tests.fakes.mediawiki import MediaWikiFake

from erenshor.application.wiki_interface.sync import (
    PLATFORM_STYLE_MODULES,
    MediaWikiInterfaceClient,
    MediaWikiInterfacePage,
    MissingInterfacePageError,
    gadget_source_titles,
    sync_interface_pages,
)
from erenshor.infrastructure.wiki.rate_limit import MediaWikiDownload, MediaWikiRequestor


def fixed_interface_pages(extra: dict[str, str]) -> dict[str, str]:
    pages = {
        "MediaWiki:Common.css": "",
        "MediaWiki:Vector.css": "",
        "MediaWiki:Common.js": "",
        "MediaWiki:Vector.js": "",
        "MediaWiki:Gadgets-definition": "",
        "MediaWiki:Sidebar": "* navigation\n",
        "MediaWiki:Mainpage": "Erenshor Wiki",
        "MediaWiki:Mainpage-description": "Main Page",
        "MediaWiki:Recentchanges": "Recent Changes",
        "MediaWiki:Randompage": "Random Page",
        "MediaWiki:Help-mediawiki": "MediaWiki Help",
    }
    pages.update(extra)
    return pages


def live_wiki(extra: dict[str, str]) -> MediaWikiFake:
    client = MediaWikiFake(module_css=dict.fromkeys(PLATFORM_STYLE_MODULES, "a { color: red; }\n"))
    for title, text in fixed_interface_pages(extra).items():
        client.put_page(title, text)
    return client


def test_interface_adapter_borrows_one_requestor_for_api_and_media() -> None:
    requestor = MagicMock(spec=MediaWikiRequestor)
    requestor.api_url = "https://erenshor.wiki.gg/api.php"
    requestor.get.return_value = {
        "query": {
            "pages": [
                {
                    "revisions": [
                        {"slots": {"main": {"content": "body {}"}}},
                    ]
                }
            ]
        }
    }
    requestor.download.return_value = MediaWikiDownload(200, "image/png", b"png")
    client = MediaWikiInterfaceClient(requestor)

    assert client.raw_page("MediaWiki:Common.css") == "body {}"
    assert client.media_file_by_path("/images/Site-logo.png") == b"png"
    requestor.get.assert_called_once()
    requestor.download.assert_called_once_with("https://erenshor.wiki.gg/images/Site-logo.png")


def test_gadget_source_titles_reads_definition_sources() -> None:
    definition = """
    * datatables[ResourceLoader|dependencies=jquery|default]|datatables-lib.js|datatables.css
    * disabled[ResourceLoader|hidden]|disabled.json|disabled.vue
    """

    assert gadget_source_titles(definition) == [
        "MediaWiki:Gadget-datatables-lib.js",
        "MediaWiki:Gadget-datatables.css",
        "MediaWiki:Gadget-disabled.json",
        "MediaWiki:Gadget-disabled.vue",
    ]


def test_sync_fetches_fixed_pages_and_referenced_gadget_sources(tmp_path: Path) -> None:
    client = live_wiki(
        {
            "MediaWiki:Common.css": "body { color: white; }\n",
            "MediaWiki:Vector.css": "#mw-page-base { background: black; }\n",
            "MediaWiki:Common.js": "window.erenshorCommon = true;\n",
            "MediaWiki:Vector.js": "window.erenshorVector = true;\n",
            "MediaWiki:Gadgets-definition": "* datatables[ResourceLoader|default]|datatables.js|datatables.css\n",
            "MediaWiki:Sidebar": "* navigation\n** mainpage|mainpage-description\n",
            "MediaWiki:Gadget-datatables.js": "window.datatables = true;\n",
            "MediaWiki:Gadget-datatables.css": ".datatable { width: 100%; }\n",
        }
    )

    result = sync_interface_pages(client=client, output_root=tmp_path, dry_run=False)

    assert [page.title for page in result.pages] == [
        "MediaWiki:Common.css",
        "MediaWiki:Vector.css",
        "MediaWiki:Common.js",
        "MediaWiki:Vector.js",
        "MediaWiki:Gadgets-definition",
        "MediaWiki:Sidebar",
        "MediaWiki:Mainpage",
        "MediaWiki:Mainpage-description",
        "MediaWiki:Recentchanges",
        "MediaWiki:Randompage",
        "MediaWiki:Help-mediawiki",
        "MediaWiki:Gadget-datatables.js",
        "MediaWiki:Gadget-datatables.css",
    ]
    assert (tmp_path / "MediaWiki" / "Common.css").read_text(encoding="utf-8") == "body { color: white; }"
    assert (tmp_path / "MediaWiki" / "Gadget-datatables.js").read_text(encoding="utf-8") == "window.datatables = true;"


def test_sync_mirrors_css_referenced_wiki_image_assets(tmp_path: Path) -> None:
    client = live_wiki(
        {
            "MediaWiki:Common.css": ".box { background: url(/images/8/80/Site-background.jpg); }\n",
            "MediaWiki:Vector.css": ".border { border-image-source: url('images/d/d8/Tooltip_border_top.png'); }\n",
        }
    )
    for title, data in {
        "File:Site-logo.png": b"site-logo",
        "File:Site-favicon.ico": b"site-favicon",
        "File:Site-background.jpg": b"site-background",
        "File:Tooltip_border_top.png": b"tooltip-border",
    }.items():
        client.put_file(title, data)
    image_root = tmp_path / "images"

    result = sync_interface_pages(
        client=client, output_root=tmp_path / "interface", image_root=image_root, dry_run=False
    )

    assert [asset.title for asset in result.assets][-2:] == [
        "File:Site-background.jpg",
        "File:Tooltip_border_top.png",
    ]
    assert (image_root / "8" / "80" / "Site-background.jpg").read_bytes() == b"site-background"
    assert (image_root / "d" / "d8" / "Tooltip_border_top.png").read_bytes() == b"tooltip-border"


def test_sync_mirrors_fixed_live_skin_assets(tmp_path: Path) -> None:
    client = live_wiki({})
    client.direct_media = {
        "/images/Site-logo.png": b"site-logo",
        "/images/Site-favicon.ico": b"site-favicon",
    }
    image_root = tmp_path / "images"

    result = sync_interface_pages(
        client=client, output_root=tmp_path / "interface", image_root=image_root, dry_run=False
    )

    assert [asset.path for asset in result.assets] == [
        image_root / "Site-logo.png",
        image_root / "Site-favicon.ico",
    ]
    assert (image_root / "Site-logo.png").read_bytes() == b"site-logo"
    assert (image_root / "Site-favicon.ico").read_bytes() == b"site-favicon"


def test_sync_reports_unresolvable_live_css_assets_without_blocking(tmp_path: Path) -> None:
    client = live_wiki(
        {
            "MediaWiki:Common.css": ".box { background: url(/images/e/e0/MP_banner.jpg); }\n",
        }
    )
    for title, data in {
        "File:Site-logo.png": b"site-logo",
        "File:Site-favicon.ico": b"site-favicon",
    }.items():
        client.put_file(title, data)

    result = sync_interface_pages(
        client=client, output_root=tmp_path / "interface", image_root=tmp_path / "images", dry_run=False
    )

    assert [asset.title for asset in result.assets] == ["File:Site-logo.png", "File:Site-favicon.ico"]
    assert [asset.source_path for asset in result.missing_assets] == ["/images/e/e0/MP_banner.jpg"]


def test_sync_reports_diff_before_overwriting_existing_snapshot(tmp_path: Path) -> None:
    snapshot = tmp_path / "MediaWiki" / "Common.css"
    snapshot.parent.mkdir(parents=True)
    snapshot.write_text("body { color: red; }\n", encoding="utf-8")
    client = live_wiki({"MediaWiki:Common.css": "body { color: white; }\n"})

    result = sync_interface_pages(client=client, output_root=tmp_path, dry_run=False)

    common_css = next(page for page in result.pages if page.title == "MediaWiki:Common.css")
    assert common_css.diff.startswith("--- wiki-dev/interface/MediaWiki/Common.css")
    assert "-body { color: red; }" in common_css.diff
    assert "+body { color: white; }" in common_css.diff
    assert snapshot.read_text(encoding="utf-8") == "body { color: white; }"


def test_sync_dry_run_does_not_overwrite_existing_snapshot(tmp_path: Path) -> None:
    snapshot = tmp_path / "MediaWiki" / "Common.css"
    snapshot.parent.mkdir(parents=True)
    snapshot.write_text("body { color: red; }\n", encoding="utf-8")
    client = live_wiki({"MediaWiki:Common.css": "body { color: white; }\n"})

    result = sync_interface_pages(client=client, output_root=tmp_path, dry_run=True)

    assert result.pages[0] == MediaWikiInterfacePage(
        title="MediaWiki:Common.css",
        path=tmp_path / "MediaWiki" / "Common.css",
        content="body { color: white; }",
        diff=result.pages[0].diff,
        changed=True,
    )
    assert snapshot.read_text(encoding="utf-8") == "body { color: red; }\n"


def test_sync_fails_loudly_on_missing_interface_page(tmp_path: Path) -> None:
    client = MediaWikiFake()
    client.put_page("MediaWiki:Common.css", "")

    with pytest.raises(MissingInterfacePageError, match=r"MediaWiki:Vector\.css"):
        sync_interface_pages(client=client, output_root=tmp_path, dry_run=False)


def test_sync_mirrors_platform_styles_with_local_image_paths(tmp_path: Path) -> None:
    client = live_wiki({})
    client.module_css["skins.vector.styles.legacy"] = (
        "a { background: url(/mw-1.43/skins/Vector/a.svg?1); }\nb { background: url('/images/Site-logo.png'); }\n"
    )

    result = sync_interface_pages(client=client, output_root=tmp_path, dry_run=False)

    assert {path.stem for path in (tmp_path / "platform").iterdir()} == set(PLATFORM_STYLE_MODULES)
    assert (tmp_path / "platform" / "skins.vector.styles.legacy.css").read_text(encoding="utf-8") == (
        "a { background: url(/skins/Vector/a.svg?1); }\nb { background: url('/images/Site-logo.png'); }\n"
    )
    assert len(result.changed_styles) == len(PLATFORM_STYLE_MODULES)
    assert sync_interface_pages(client=client, output_root=tmp_path, dry_run=True).changed_styles == []


def test_sync_fails_when_live_serves_no_styles_for_a_module(tmp_path: Path) -> None:
    client = live_wiki({})
    del client.module_css["ext.PortableInfobox.styles"]

    with pytest.raises(MissingInterfacePageError, match=r"ext\.PortableInfobox\.styles"):
        sync_interface_pages(client=client, output_root=tmp_path, dry_run=False)

    assert not (tmp_path / "MediaWiki").exists()


@pytest.mark.parametrize(
    ("status", "content_type", "body", "expected"),
    [
        (200, "text/css; charset=utf-8", b"a { color: red; }", "a { color: red; }"),
        (200, "text/css; charset=utf-8", b"/* Problematic modules */", None),
        (403, "text/html", b"<p>{</p>", None),
    ],
)
def test_module_styles_rejects_answers_without_a_stylesheet(
    status: int, content_type: str, body: bytes, expected: str | None
) -> None:
    requestor = MagicMock(spec=MediaWikiRequestor)
    requestor.api_url = "https://erenshor.wiki.gg/api.php"
    requestor.download.return_value = MediaWikiDownload(status, content_type, body)

    assert MediaWikiInterfaceClient(requestor).module_styles("some.module") == expected
