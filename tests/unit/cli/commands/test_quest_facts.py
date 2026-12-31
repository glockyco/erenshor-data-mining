from __future__ import annotations

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

from typer.testing import CliRunner

from erenshor.application.processor.quest_dialog_paths import DialogHint, process_quest_dialog_paths
from erenshor.application.wiki.services.storage import WikiStorage
from erenshor.cli.commands import wiki
from erenshor.domain.value_objects.progression import PROGRESSION_SCHEMA_VERSION

if TYPE_CHECKING:
    from erenshor.cli.context import CLIContext


def test_quest_facts_combines_routes_sources_and_research_leads(cli_context: CLIContext) -> None:
    variant = cli_context.config.variants[cli_context.variant]
    path = variant.resolved_database(cli_context.repo_root)
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            INSERT INTO quests (stable_key, db_name, display_name, wiki_page_name, image_name) VALUES
                ('quest:kio''s papers', 'Kio''s Papers', 'Kio''s Papers', 'Kio''s Papers', 'Kio''s Papers'),
                ('quest:mathersdemise', 'MathersDemise', 'The Mathers'' Demise', 'The Mathers'' Demise', 'Mathers'),
                ('quest:mathersdemise2', 'MathersDemise2', 'Part Two', 'The Mathers'' Demise', 'Mathers');
            INSERT INTO quests (stable_key, display_name, image_name) VALUES
                ('quest:wendyl', 'Wendyl''s Registration', 'Wendyl');
            INSERT INTO quest_variants
                (resource_name, quest_stable_key, quest_name, quest_desc, xp_on_complete, item_on_complete_stable_key,
                 assign_new_quest_on_complete_stable_key, dialog_on_success, repeatable) VALUES
                ('Kio The Lightkeeper', 'quest:kio''s papers', 'Kio''s Papers', 'Deliver the papers.', 10,
                 'item:gatekey', NULL, 'Take this wretched key.', 0),
                ('The Mathers Treasure', 'quest:mathersdemise', 'The Mathers'' Demise', 'Find his brother.', 55,
                 NULL, 'quest:mathersdemise2', 'Here is the key I kept safe.', 0);
            INSERT INTO characters
                (stable_key, npc_name, display_name, image_name, encounter_tier, level_scales_with_player) VALUES
                ('character:slate', 'Corporal Slate', 'Corporal Slate', 'Slate', 'npc', 0),
                ('character:yarren', 'Yarren Mathers', 'Yarren Mathers', 'Yarren', 'npc', 0);
            INSERT INTO character_dialogs
                (character_stable_key, dialog_index, keywords, dialog_text, assign_quest_stable_key) VALUES
                ('character:slate', 0, NULL, 'Whatcha want?', NULL),
                ('character:slate', 1, 'registered', 'Do me a favor.', NULL),
                ('character:slate', 2, 'favor', 'Deliver the papers to Kio.', 'quest:kio''s papers');
            INSERT INTO zones (stable_key, scene_name, zone_name, display_name, image_name, zone_type) VALUES
                ('zone:watch', 'Watch', 'Watch', 'Vitheo''s Watch', 'Watch', 'Outdoor');
            INSERT INTO character_spawns (character_stable_key, zone_stable_key)
                VALUES ('character:yarren', 'zone:watch');
            INSERT INTO items (stable_key, display_name, image_name, lore) VALUES
                ('item:papers', 'Leave Order', 'Papers', NULL),
                ('item:note', 'The Mathers Note', 'Letter', 'Find my brother Yarren in Goodsoil.'),
                ('item:gatekey', 'Stowaway Gate Key', 'Key', NULL);
            INSERT INTO spells (stable_key, display_name, image_name) VALUES ('spell:note', 'Reveal Note', 'Reveal');
            INSERT INTO quest_routes
                (route_key, quest_stable_key, phase, method, source_kind, source_stable_key,
                 variant_resource_name, dialog_index, grants_resource_rewards) VALUES
                ('route:a', 'quest:kio''s papers', 'start', 'dialog', 'character', 'character:slate', NULL, 2, 0),
                ('route:b', 'quest:kio''s papers', 'completion', 'item_turnin', 'character', 'character:slate',
                 'Kio The Lightkeeper', NULL, 1),
                ('route:c', 'quest:mathersdemise', 'start', 'item_read', 'item', 'item:note', NULL, NULL, 0),
                ('route:d', 'quest:mathersdemise', 'completion', 'item_turnin', 'character', 'character:yarren',
                 'The Mathers Treasure', NULL, 1);
            INSERT INTO quest_required_items VALUES ('Kio The Lightkeeper', 0, 'item:papers', 1),
                ('The Mathers Treasure', 0, 'item:note', 1);
            INSERT INTO item_places (place_set_key, place_key, relation, zone_stable_key)
                VALUES ('places:note', 'place:watch', 'source', 'zone:watch');
            INSERT INTO item_sources
                (source_key, item_stable_key, kind, source_stable_key, source_copy_stable_key,
                 probability_kind, probability_min, probability_max, quantity_kind, guaranteed, place_set_key) VALUES
                ('source:a', 'item:papers', 'dialog', 'character:slate', 'character:slate',
                 'not_applicable', NULL, NULL, 'exact', 1, NULL),
                ('source:b', 'item:note', 'spell_created', 'spell:note', 'spell:note', 'bounded', 5, 10, 'exact', 0,
                 'places:note'),
                ('source:c', 'item:papers', 'auction_house', NULL, NULL, 'unknown', NULL, NULL, 'unknown', 0, NULL);
            UPDATE item_sources SET variant_key = 'direct' WHERE source_key = 'source:c';
            INSERT INTO characters
                (stable_key, npc_name, display_name, image_name, encounter_tier, level_scales_with_player) VALUES
                ('character:brice', 'Brice Mathers', 'Brice Mathers', 'Brice', 'npc', 0);
            INSERT INTO items (stable_key, display_name, image_name, lore) VALUES
                ('item:ledger', 'Ledger', 'Ledger', 'The Mathers family owes the bank.');
            INSERT INTO progression_nodes (stable_key, kind, is_milestone) VALUES
                ('quest:mathersdemise', 'quest', 0), ('quest:mathersdemise2', 'quest', 0),
                ('quest:kio''s papers', 'quest', 0), ('quest:wendyl', 'quest', 0);
            INSERT INTO progression_prerequisites VALUES ('quest:mathersdemise2', 0, 'quest:mathersdemise'),
                ('quest:wendyl', 1, 'quest:kio''s papers'),
                ('quest:wendyl', 2, 'quest:mathersdemise'), ('quest:wendyl', 2, 'quest:mathersdemise2');
            INSERT INTO progression_prerequisite_links VALUES
                ('quest:mathersdemise2', 'quest:mathersdemise', 'after', 'quest:mathersdemise');
            INSERT INTO progression_quest_chains VALUES
                ('quest:mathersdemise', 0, 'quest:mathersdemise', 0),
                ('quest:mathersdemise', 1, 'quest:mathersdemise2', 0),
                ('quest:mathersdemise2', 0, 'quest:mathersdemise', 0),
                ('quest:mathersdemise2', 1, 'quest:mathersdemise2', 0);
            INSERT INTO scripted_texts
                (text_key, object_key, script, field, line_index, way, speaker, prefix, text, is_random,
                 character_stable_key, zone_stable_key) VALUES
                ('text:2', 'object:watch:grave', 'AngelScript', 'Shouts', 1, 'shout', NULL, NULL,
                 'Brice: Rest now.', 0, NULL, 'zone:watch'),
                ('text:1', 'object:watch:grave', 'AngelScript', 'Shouts', 0, 'shout', NULL, NULL,
                 'Yarren shouts: Brother!', 0, NULL, 'zone:watch'),
                ('text:3', 'prefab-object:yarren', 'NPCShoutListener', 'Responses', 0, 'shout', 'Yarren Mathers',
                 'Yarren Mathers shouts: ', 'Who goes there?', 1, 'character:yarren', NULL);
            INSERT INTO scripted_text_quests VALUES
                ('text:1', 'quest:mathersdemise'), ('text:2', 'quest:mathersdemise'), ('text:3', 'quest:mathersdemise');
            """)
        db.execute("INSERT INTO progression_meta VALUES (?, 'build-123')", (PROGRESSION_SCHEMA_VERSION,))
        process_quest_dialog_paths(db, [DialogHint("character:slate", "registered", "Read {source}.", "quest:wendyl")])
        db.commit()
    storage = WikiStorage(variant.resolved_wiki(cli_context.repo_root))
    storage.save_fetched_by_title("Kio's Papers", ["quest:kio's papers"], "Editor text.", 4)

    runner = CliRunner()
    result = runner.invoke(wiki.app, ["quest-facts", "quest:kio's papers", "quest:mathersdemise"], obj=cli_context)

    assert result.exit_code == 0, result.output
    kio, mathers = result.output.split("## The Mathers' Demise (`quest:mathersdemise`)")
    assert kio.index("Greet: Whatcha want?") < kio.index("Say `registered`") < kio.index("Read Wendyl's Registration")
    assert "Say `favor`: Deliver the papers to Kio." in kio
    assert "`dialog`: Corporal Slate (`character:slate`)" in kio
    assert "Stowaway Gate Key (`item:gatekey`)" in kio
    assert "`auction_house (direct)`" in kio
    assert "- Requires: None recorded\n- Opens: one of: Wendyl's Registration (`quest:wendyl`)" in kio
    assert "Take this wretched key." in kio
    assert "/fetched/Kio%27s%20Papers.txt`" in kio
    assert (
        "`spell_created`: Reveal Note (`spell:note`) | Zone: Vitheo's Watch (`zone:watch`) | Chance: 5% to 10%"
        in mathers
    )
    assert "`item_turnin`: Yarren Mathers (`character:yarren`) | Zone: Vitheo's Watch" in mathers
    assert "Item lore, The Mathers Note (`item:note`): Find my brother Yarren in Goodsoil." in mathers
    # Two characters are called Mathers, so the word alone is no lead to Yarren.
    assert "The Mathers family owes the bank." not in mathers
    assert "- Opens: Part Two (`quest:mathersdemise2`) (after The Mathers' Demise (`quest:mathersdemise`))" in mathers
    wendyl = runner.invoke(wiki.app, ["quest-facts", "quest:wendyl"], obj=cli_context)
    assert (
        "- One of: Kio's Papers (`quest:kio's papers`) (); "
        "or The Mathers' Demise (`quest:mathersdemise`) () and Part Two (`quest:mathersdemise2`) ()\n"
    ) in wendyl.output
    assert "- Chain: The Mathers' Demise (`quest:mathersdemise`), Part Two (`quest:mathersdemise2`)" in mathers
    assert (
        "### Event texts\n\n"
        "- Shout from AngelScript.Shouts: Vitheo's Watch (`zone:watch`)\n"
        "  > Yarren shouts: Brother!\n"
        "  > Brice: Rest now.\n"
        "- Shout from NPCShoutListener.Responses: Wherever it spawns, Yarren Mathers (`character:yarren`),"
        " one line at random\n"
        "  > Yarren Mathers shouts: Who goes there?\n"
    ) in mathers
    assert "### Event texts" not in kio

    shared = runner.invoke(wiki.app, ["quest-facts", "The Mathers' Demise"], obj=cli_context)
    assert shared.exit_code == 0, shared.output
    assert "## Part Two (`quest:mathersdemise2`)" in shared.output
    assert "- Requires: The Mathers' Demise (`quest:mathersdemise`) (after " in shared.output
