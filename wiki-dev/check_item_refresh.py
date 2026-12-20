"""Rehearse a changed item export in the local MediaWiki parser without saving a revision."""

import re

import httpx
from preview_hubs import call


def source(client, title):
    [page] = call(client, "query", titles=title, prop="revisions", rvprop="content|ids", rvslots="main")["pages"]
    [rev] = page["revisions"]
    return rev["revid"], rev["slots"]["main"]["content"]


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"Review changed or ambiguous input: {before}")
    return text.replace(before, after)


def rehearse(client):
    title = "Old Church Key"
    index = "Module:Erenshor/Data/ItemsV2"
    article_rev, article = source(client, title)
    keys = re.findall(r"\{\{Item profile\|(?:view=tooltip\|)?stablekey=([^|}]+)", article)
    if len(keys) != 2 or len(set(keys)) != 1 or article.count("view=tooltip") != 1:
        raise ValueError("Check the profile and tooltip identities")
    index_rev, parts = source(client, index)
    [part] = re.findall(r'\["' + re.escape(keys[0]) + r'"\]\s*=\s*"([a-f0-9]+)"', parts)
    module = index + "/" + part
    data_rev, data = source(client, module)
    original = "Decorated in fading Sivakayan runes"
    changed = "Rehearsal item description"
    edited = replace_once(article, "== Getting the key ==", "== Getting the key ==\nRehearsal directions.")
    next_data = replace_once(data, original, changed)

    def render(payload):
        html = call(
            client,
            "parse",
            title=title,
            text=edited,
            prop="text",
            contentmodel="wikitext",
            templatesandboxtitle=module,
            templatesandboxtext=payload,
            templatesandboxcontentmodel="Scribunto",
        )["text"]
        if "Rehearsal directions." not in html or 'class="error"' in html:
            raise ValueError("Editorial content lost or parser error")
        return html

    before = render(data)
    updated = render(next_data)
    if original not in before or changed not in updated or original in updated:
        raise ValueError("The tooltip did not follow the item export")
    restored = render(data)
    if original not in restored or changed in restored:
        raise ValueError("Reversal did not restore the tooltip")
    for name, rev in [(title, article_rev), (index, index_rev), (module, data_rev)]:
        if source(client, name)[0] != rev:
            raise ValueError(f"{name} changed during review. Reconcile and retry.")
    print("PASS item description refresh and reversal with independent directions")


if __name__ == "__main__":
    with httpx.Client(base_url="http://localhost:8088", trust_env=False, timeout=60) as client:
        rehearse(client)
