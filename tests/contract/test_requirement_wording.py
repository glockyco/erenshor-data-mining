"""The wiki words every relation that the prerequisites dataset may carry, and no other."""

from __future__ import annotations

import re
from pathlib import Path

from erenshor.application.wiki_lua.item_lists import ITEM_USE_RELATIONS
from erenshor.application.wiki_lua.prerequisites import REASON_RELATIONS

MODULE = Path(__file__).parents[2] / "wiki/modules/Erenshor/Requirement.lua"


def test_the_module_words_exactly_the_relations_that_generation_accepts() -> None:
    table = MODULE.read_text(encoding="utf-8").split("local REASONS = {", 1)[1].split("\n}", 1)[0]
    assert set(re.findall(r'^\t\["([^"]+)"\] = ', table, flags=re.MULTILINE)) == REASON_RELATIONS


def test_the_module_words_exactly_the_item_uses_that_generation_accepts() -> None:
    table = MODULE.read_text(encoding="utf-8").split("local ITEM_USES = {", 1)[1].split("\n}", 1)[0]
    assert set(re.findall(r'^\t\["([^"]+)"\] = ', table, flags=re.MULTILINE)) == ITEM_USE_RELATIONS
