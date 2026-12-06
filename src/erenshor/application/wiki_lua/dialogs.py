"""Generate dialogue rows for characters in the wiki link catalog."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Protocol

from erenshor.application.wiki_lua.views import DataView, ViewField, native_reference, view_module_text

DIALOGS = DataView(
    module="Dialogs",
    description="Character dialogue in game order. A line with no keywords is a greeting.",
    entity="character",
    fields=(
        ViewField("index", "integer", "Index of the line in the character's dialogue."),
        ViewField("keywords", "texts", "Words or phrases that elicit the reply.", allow_empty=True),
        ViewField("text", "texts", "Paragraphs of the reply."),
        ViewField("giveItem", "reference", "Item given by this line.", optional=True),
        ViewField("assignQuest", "reference", "Quest assigned by this line.", optional=True),
        ViewField("completeQuest", "reference", "Quest completed by this line.", optional=True),
        ViewField("requiredQuest", "reference", "Quest that must be completed to elicit this reply.", optional=True),
        ViewField("classes", "texts", "Classes a greeting answers. Absent when it answers every class.", optional=True),
        ViewField(
            "rejection", "text", "What the character says to the other classes instead of the greeting.", optional=True
        ),
    ),
)

_REFERENCES = (
    ("giveItem", "give_item_stable_key", "item"),
    ("assignQuest", "assign_quest_stable_key", "quest"),
    ("completeQuest", "complete_quest_stable_key", "quest"),
    ("requiredQuest", "required_quest_stable_key", "quest"),
)


class CharacterDialogRepository(Protocol):
    def get_character_dialogs(self) -> list[dict[str, object]]: ...

    def get_wiki_character_copies(self) -> dict[str, str]: ...


def write_dialogs_module(
    repo: CharacterDialogRepository,
    known_keys: Collection[str],
    output_root: Path,
    *,
    native_catalog: Mapping[str, Mapping[str, object]],
) -> Path:
    """Write dialogue of every copy of the characters whose articles the wiki generates.

    A page shows one copy of a character, but other copies can say other things, such as the
    Shady Fisherman who sails you out from Port Azure. A quest step names the copy it means.
    """
    copies = repo.get_wiki_character_copies()
    rows: defaultdict[str, list[dict[str, object]]] = defaultdict(list)
    for dialog in repo.get_character_dialogs():
        character = str(dialog["character_stable_key"])
        if copies.get(character) not in known_keys:
            continue
        row: dict[str, object] = {
            "index": dialog["dialog_index"],
            "keywords": [word.strip() for word in str(dialog["keywords"] or "").split(",") if word.strip()],
            "text": [line.strip() for line in str(dialog["dialog_text"] or "").splitlines() if line.strip()],
        }
        # Only the greeting checks the class. Keywords answer every class.
        if not row["keywords"] and (classes := dialog.get("greeting_classes")):
            row["classes"] = [name.strip() for name in str(classes).split(",") if name.strip()]
            if rejection := dialog.get("greeting_rejection"):
                row["rejection"] = str(rejection)
        for field, column, kind in _REFERENCES:
            if (key := dialog.get(column)) is not None:
                row[field] = native_reference(str(key), native_catalog, kind=kind)
        rows[character].append(row)
    text = view_module_text(DIALOGS, rows, known_keys, reference_catalog=native_catalog, entity_keys=copies)
    path = output_root / "Erenshor" / "Data" / "Dialogs.lua"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path
