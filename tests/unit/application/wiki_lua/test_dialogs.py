from pathlib import Path

from erenshor.application.processor.writer import Writer
from erenshor.application.wiki_lua.dialogs import write_dialogs_module
from erenshor.application.wiki_lua.lua_writer import module_text
from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.characters import CharacterRepository


def test_dialogue_preserves_game_order_aliases_paragraphs_and_references(tmp_path: Path) -> None:
    db_path = tmp_path / "characters.sqlite"
    writer = Writer(db_path)
    writer.create_schema()
    character = "character:speaker"
    copy = "character:speaker:docks"
    item = "item:letter"
    assigned = "quest:delivery"
    completed = "quest:introduction"
    required = "quest:an old friend"
    writer.insert_character_dialogs(
        [
            {
                "character_stable_key": character,
                "dialog_index": 7,
                "dialog_text": "Your letter.\r\n\r\n  Take it to Hazel.\n",
                "keywords": "letter,  a message,  , Hazel  ",
                "give_item_stable_key": item,
                "assign_quest_stable_key": assigned,
                "complete_quest_stable_key": completed,
                "required_quest_stable_key": required,
            },
            {
                "character_stable_key": character,
                "dialog_index": 2,
                "dialog_text": "Hello, traveller.",
                "keywords": None,
                "give_item_stable_key": None,
                "assign_quest_stable_key": None,
                "complete_quest_stable_key": None,
                "required_quest_stable_key": None,
            },
            {
                "character_stable_key": copy,
                "dialog_index": 0,
                "dialog_text": "I sail from the docks.",
                "keywords": None,
                "give_item_stable_key": None,
                "assign_quest_stable_key": None,
                "complete_quest_stable_key": None,
                "required_quest_stable_key": None,
            },
            {
                "character_stable_key": "character:hidden",
                "dialog_index": 0,
                "dialog_text": "Nobody reads this.",
                "keywords": None,
                "give_item_stable_key": None,
                "assign_quest_stable_key": None,
                "complete_quest_stable_key": None,
                "required_quest_stable_key": None,
            },
        ]
    )
    # Another copy of the speaker says something else, and a character without a page is left out.
    writer.insert_character_deduplications(
        [
            {"group_key": character, "member_stable_key": character, "is_wiki_generated": 1, "is_map_visible": 1},
            {"group_key": character, "member_stable_key": copy, "is_wiki_generated": 1, "is_map_visible": 1},
            {
                "group_key": "character:hidden",
                "member_stable_key": "character:hidden",
                "is_wiki_generated": 0,
                "is_map_visible": 0,
            },
        ]
    )
    writer.conn.close()
    references = {
        item: {"key": item, "name": "Letter", "page": "Letter"},
        assigned: {"key": assigned, "name": "Delivery", "page": "Delivery"},
        completed: {"key": completed, "name": "Introduction", "page": "Introduction"},
        required: {"key": required, "name": "An Old Friend"},
    }
    db = DatabaseConnection(db_path, read_only=True)
    try:
        output = write_dialogs_module(
            CharacterRepository(db),
            {character, item, assigned, completed},
            tmp_path,
            native_catalog=references,
        )
    finally:
        db.close()
    text = output.read_text(encoding="utf-8")
    assert text.startswith("-- Module:Erenshor/Data/Dialogs\n")
    assert text[text.index("return {") :] == module_text(
        {
            copy: [{"index": 0, "keywords": [], "text": ["I sail from the docks."]}],
            character: [
                {"index": 2, "keywords": [], "text": ["Hello, traveller."]},
                {
                    "index": 7,
                    "keywords": ["letter", "a message", "Hazel"],
                    "text": ["Your letter.", "Take it to Hazel."],
                    "giveItem": references[item],
                    "assignQuest": references[assigned],
                    "completeQuest": references[completed],
                    "requiredQuest": references[required],
                },
            ],
        }
    )


def test_only_the_greeting_carries_the_classes_it_answers(tmp_path: Path) -> None:
    db_path = tmp_path / "characters.sqlite"
    writer = Writer(db_path)
    writer.create_schema()
    character = "character:priest"
    writer.conn.execute(
        """INSERT INTO characters (stable_key, display_name, image_name, encounter_tier,
           level_scales_with_player, greeting_classes, greeting_rejection)
           VALUES (?, 'Priest', 'Priest', 'npc', 0, 'Paladin, Druid', 'Not now.')""",
        (character,),
    )
    writer.insert_character_dialogs(
        [
            {
                "character_stable_key": character,
                "dialog_index": index,
                "dialog_text": text,
                "keywords": keywords,
                "give_item_stable_key": None,
                "assign_quest_stable_key": None,
                "complete_quest_stable_key": None,
                "required_quest_stable_key": None,
            }
            for index, text, keywords in ((0, "Welcome, brother.", None), (1, "The blade is lost.", "blade"))
        ]
    )
    writer.insert_character_deduplications(
        [{"group_key": character, "member_stable_key": character, "is_wiki_generated": 1, "is_map_visible": 1}]
    )
    writer.conn.commit()
    writer.conn.close()
    db = DatabaseConnection(db_path, read_only=True)
    try:
        output = write_dialogs_module(CharacterRepository(db), {character}, tmp_path, native_catalog={})
    finally:
        db.close()
    text = output.read_text(encoding="utf-8")
    assert text[text.index("return {") :] == module_text(
        {
            character: [
                {
                    "index": 0,
                    "keywords": [],
                    "text": ["Welcome, brother."],
                    "classes": ["Paladin", "Druid"],
                    "rejection": "Not now.",
                },
                {"index": 1, "keywords": ["blade"], "text": ["The blade is lost."]},
            ]
        }
    )
