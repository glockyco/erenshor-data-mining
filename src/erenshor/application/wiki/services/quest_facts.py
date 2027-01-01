"""Read the clean facts needed to research and write a quest article."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.parse import urlencode

from .storage import wiki_page_filename

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterable, Sequence
    from pathlib import Path

    from erenshor.domain.value_objects.progression import ProgressionPrerequisite
    from erenshor.infrastructure.database.repositories.progression import ProgressionRepository


_ENTITY_TABLES = {
    "character": "characters",
    "faction": "factions",
    "item": "items",
    "quest": "quests",
    "spell": "spells",
    "zone": "zones",
}


def _inline(text: str) -> str:
    return " ".join(text.split())


def _quote(lines: list[str], text: str, indent: str = "") -> None:
    lines.extend(f"{indent}> {line.strip()}" for line in text.strip().splitlines())


def _chance(source: sqlite3.Row) -> str:
    low, high = source["probability_min"], source["probability_max"]
    if low is None or high is None:
        kind: str = source["probability_kind"]
        return kind.replace("_", " ")
    chance = f"{low:g}%" if low == high else f"{low:g}% to {high:g}%"
    basis = source["probability_basis"]
    return f"{chance} ({basis.replace('_', ' ')})" if basis else chance


class QuestFacts:
    """Format canonical routes, item sources, and the game text behind their article."""

    def __init__(
        self, connection: sqlite3.Connection, progression: ProgressionRepository, wiki_dir: Path, wiki_api_url: str
    ) -> None:
        self._db = connection
        self._progression = progression
        self._wiki_dir = wiki_dir
        self._article_url = wiki_api_url.rsplit("/", 1)[0] + "/index.php"
        self._labels: dict[str, str] = {}
        self._representatives: dict[str, str] | None = None

    def render(self, selectors: Sequence[str]) -> str:
        """Resolve each key or page title, then write one dossier per distinct quest."""
        quests: dict[str, sqlite3.Row] = {}
        for selector in selectors:
            matches = self._db.execute(
                "SELECT * FROM quests WHERE stable_key = ? OR wiki_page_name = ? COLLATE NOCASE ORDER BY stable_key",
                (selector, selector.replace("_", " ")),
            ).fetchall()
            if not matches:
                raise ValueError(f"No quest has stable key or wiki page title {selector!r}")
            quests.update((row["stable_key"], row) for row in matches)
        sections = [self._quest(row) for row in quests.values()]
        return "# Quest facts\n\n" + "\n\n".join(sections)

    def _representative(self, key: str) -> str:
        """The copy of a character that its page and the link catalog use."""
        if self._representatives is None:
            self._representatives = dict(
                self._db.execute(
                    "WITH reps AS (SELECT group_key, MIN(member_stable_key) AS representative "
                    "FROM character_deduplications WHERE is_wiki_generated = 1 GROUP BY group_key) "
                    "SELECT d.member_stable_key, r.representative FROM character_deduplications d "
                    "JOIN reps r ON r.group_key = d.group_key"
                ).fetchall()
            )
        return self._representatives.get(key, key)

    def _label(self, key: str | None) -> str:
        if key is None:
            return "Not specified"
        if key not in self._labels:
            table = _ENTITY_TABLES.get(key.partition(":")[0])
            record = (
                self._db.execute(f"SELECT display_name FROM {table} WHERE stable_key = ?", (key,)).fetchone()
                if table
                else None
            )
            # A step names a character by the key of its page. Dialogue stays with the copy that says it.
            representative = self._representative(key) if table == "characters" else key
            keys = f"`{key}`" if representative == key else f"`{representative}`, copy `{key}`"
            self._labels[key] = f"{record[0]} ({keys})" if record else f"`{key}`"
        return self._labels[key]

    def _quest(self, quest: sqlite3.Row) -> str:
        key = quest["stable_key"]
        page = quest["wiki_page_name"]
        lines = [
            f"## {quest['display_name']} (`{key}`)",
            "",
            f"- Game database name: {quest['db_name'] or 'Not recorded'}",
            f"- Mapped display name: {quest['display_name']}",
        ]
        if page:
            url = self._article_url + "?" + urlencode({"title": page})
            lines.append(f"- Wiki page: [{page}]({url})")
            path = self._wiki_dir / "fetched" / wiki_page_filename(page)
            if path.is_file():
                lines.append(f"- Fetched page text: `{path}`")
        else:
            lines.append("- Wiki page: Not mapped")

        routes: list[sqlite3.Row] = self._db.execute(
            "SELECT * FROM quest_routes WHERE quest_stable_key = ? "
            "ORDER BY phase, method, source_stable_key, variant_resource_name, dialog_index",
            (key,),
        ).fetchall()
        variants = self._db.execute(
            "SELECT * FROM quest_variants WHERE quest_stable_key = ? ORDER BY resource_name", (key,)
        ).fetchall()
        self._before_and_after(lines, key)

        known_texts: set[str] = set()
        lines.extend(("", "### Start", ""))
        starts = [route for route in routes if route["phase"] == "start"]
        if not starts:
            lines.append("- No recorded start route.")
        for route in starts:
            self._start(lines, route, known_texts)

        completions = [route for route in routes if route["phase"] == "completion"]
        if not variants:
            lines.extend(("", "### Turn-in", ""))
            self._turnin(lines, completions, known_texts)
        for variant in variants:
            self._variant(lines, variant, completions, known_texts)
        self._events(lines, key)

        names = {
            name
            for route in routes
            if route["source_kind"] == "character"
            for row in self._db.execute(
                "SELECT npc_name, display_name FROM characters WHERE stable_key = ?", (route["source_stable_key"],)
            )
            for name in row
            if name
        }
        if names:
            self._research(lines, names, known_texts)
        return "\n".join(lines)

    def _events(self, lines: list[str], key: str) -> None:
        """The lines that scene scripts write to the chat for this quest, as the game prints them."""
        texts = self._db.execute(
            "SELECT t.* FROM scripted_texts t JOIN scripted_text_quests q ON q.text_key = t.text_key "
            "WHERE q.quest_stable_key = ? ORDER BY t.object_key, t.script, t.field, t.line_index",
            (key,),
        ).fetchall()
        if not texts:
            return
        lines.extend(("", "### Event texts", ""))
        group: tuple[str, str, str] | None = None
        for text in texts:
            current = (text["object_key"], text["script"], text["field"])
            if current != group:
                group = current
                where = self._label(text["zone_stable_key"]) if text["zone_stable_key"] else "Wherever it spawns"
                who = f", {self._label(text['character_stable_key'])}" if text["character_stable_key"] else ""
                pick = ", one line at random" if text["is_random"] else ""
                lines.append(f"- {text['way'].capitalize()} from {text['script']}.{text['field']}: {where}{who}{pick}")
            _quote(lines, (text["prefix"] or "") + text["text"], "  ")

    def _labels_list(self, keys: Iterable[str | None], default: str = "None recorded") -> str:
        return ", ".join(self._label(key) for key in dict.fromkeys(keys) if key) or default

    def _route(self, route: sqlite3.Row) -> str:
        source = route["source_stable_key"]
        detail = f"`{route['method']}`: {self._label(source)}"
        if route["source_kind"] == "character":
            zones = self._db.execute(
                "SELECT DISTINCT zone_stable_key FROM character_spawns WHERE character_stable_key = ? "
                "ORDER BY zone_stable_key",
                (source,),
            )
            detail += " | Zone: " + self._labels_list((row[0] for row in zones), "Not recorded")
        if route["note"]:
            detail += " | " + _inline(route["note"])
        return detail

    def _start(self, lines: list[str], route: sqlite3.Row, known_texts: set[str]) -> None:
        lines.append("- " + self._route(route))
        for gate, target in self._db.execute(
            "SELECT atom_kind, atom_stable_key FROM quest_route_conditions WHERE route_key = ? "
            "ORDER BY gate_key, group_index, atom_index",
            (route["route_key"],),
        ):
            lines.append(f"  - Condition `{gate}`: {self._label(target)}")
        source, entry = route["source_stable_key"], route["dialog_index"]
        if route["method"] == "dialog":
            for word, reply, hint, reference in self._db.execute(
                "SELECT keyword, reply, hint_text, hint_source_stable_key FROM quest_dialog_path_steps "
                "WHERE character_stable_key = ? AND assigning_dialog_index = ? ORDER BY step_index",
                (source, entry),
            ):
                action = f"Say `{word}`" if word else "Greet"
                lines.append(f"  - {action}: {_inline(reply) if reply else '(no reply)'}")
                if hint:
                    clue = hint.replace("{source}", self._label(reference)) if reference else hint
                    lines.append(f"    - Why you know this word: {clue}")
                known_texts.add(_inline(reply))
        elif route["method"] == "item_read":
            note = self._db.execute("SELECT lore FROM items WHERE stable_key = ?", (source,)).fetchone()
            if note and note[0]:
                lines.append("  - Note:")
                _quote(lines, note[0], "    ")
        if route["variant_resource_name"]:
            lines.append(f"  - Resource: `{route['variant_resource_name']}`")

    def _item_sources(self, lines: list[str], item: str) -> None:
        found = False
        for source in self._db.execute(
            "SELECT * FROM item_sources WHERE item_stable_key = ? ORDER BY kind, source_stable_key, source_key",
            (item,),
        ):
            found = True
            places = self._db.execute(
                "SELECT DISTINCT zone_stable_key FROM item_places WHERE place_set_key = ? ORDER BY zone_stable_key",
                (source["place_set_key"],),
            )
            zones = self._labels_list((row[0] for row in places), "Not recorded")
            key = source["source_stable_key"]
            copy = source["source_copy_stable_key"]
            label = self._label(key or copy)
            if key and copy and copy != key:
                label = self._label(copy) if self._representative(copy) == key else f"{label} via {self._label(copy)}"
            kind = source["kind"] + (f" ({source['variant_key']})" if source["variant_key"] else "")
            lines.append(f"  - `{kind}`: {label} | Zone: {zones} | Chance: {_chance(source)}")
        if not found:
            lines.append("  - No recorded sources.")

    def _turnin(self, lines: list[str], routes: Sequence[sqlite3.Row], known_texts: set[str]) -> None:
        if not routes:
            lines.append("- No recorded turn-in route.")
        for route in routes:
            lines.append("- " + self._route(route))
            if route["method"] == "talk" and route["dialog_index"] is not None:
                result = self._db.execute(
                    "SELECT dialog_text, give_item_stable_key FROM character_dialogs "
                    "WHERE character_stable_key = ? AND dialog_index = ?",
                    (route["source_stable_key"], route["dialog_index"]),
                ).fetchone()
                if result and result["dialog_text"]:
                    if route["keywords"]:
                        lines.append(f"  - Say `{route['keywords']}`.")
                    _quote(lines, result["dialog_text"], "  ")
                    known_texts.add(_inline(result["dialog_text"]))
                if result and result["give_item_stable_key"]:
                    lines.append(f"  - Dialog gift: {self._label(result['give_item_stable_key'])}")

    def _variant(
        self, lines: list[str], variant: sqlite3.Row, completions: Sequence[sqlite3.Row], known_texts: set[str]
    ) -> None:
        resource = variant["resource_name"]
        lines.extend(
            ("", f"### Resource: {resource}", "", f"- Game quest name: {variant['quest_name'] or 'Not recorded'}")
        )
        lines.append("- Repeatable: " + ("Yes" if variant["repeatable"] else "No"))
        lines.extend(("", "#### Journal", ""))
        if variant["quest_desc"]:
            _quote(lines, variant["quest_desc"])
        else:
            lines.append("No recorded journal text.")

        lines.extend(("", "#### Required items and sources", ""))
        required = self._db.execute(
            "SELECT item_stable_key, SUM(quantity) FROM quest_required_items WHERE quest_variant_resource_name = ? "
            "GROUP BY item_stable_key ORDER BY MIN(required_slot)",
            (resource,),
        ).fetchall()
        if not required:
            lines.append("- None recorded.")
        for item, quantity in required:
            lines.append(f"- {quantity} x {self._label(item)}")
            self._item_sources(lines, item)

        routes = [route for route in completions if route["variant_resource_name"] in (None, resource)]
        lines.extend(("", "#### Turn-in", ""))
        self._turnin(lines, routes, known_texts)
        for title, field in (("Success", "dialog_on_success"), ("Partial success", "dialog_on_partial_success")):
            if text := variant[field]:
                lines.extend(("", f"{title} dialogue:", ""))
                _quote(lines, text)
                known_texts.add(_inline(text))

        lines.extend(("", "#### Rewards", ""))
        if any(route["grants_resource_rewards"] for route in routes):
            lines.append(f"- {variant['xp_on_complete'] or 0} XP, {variant['gold_on_complete'] or 0} gold")
            if item := variant["item_on_complete_stable_key"]:
                lines.append(f"- {self._label(item)}")
            if unlock := variant["unlock_item_for_vendor_stable_key"]:
                lines.append(f"- Unlocks vendor stock: {self._label(unlock)}")
            for faction, amount in self._db.execute(
                "SELECT faction_stable_key, modifier_value FROM quest_faction_affects "
                "WHERE quest_variant_resource_name = ? ORDER BY faction_stable_key",
                (resource,),
            ):
                lines.append(f"- Faction: {self._label(faction)} ({amount:+d})")
        else:
            lines.append("- No resource rewards from the recorded completion routes.")

    def _before_and_after(self, lines: list[str], key: str) -> None:
        """What the pages show from the progression graph: prerequisites, what the quest opens, and its chain."""

        def entry(other: ProgressionPrerequisite) -> str:
            reasons = ", ".join(f"{link.relation} {self._label(link.via_stable_key)}" for link in other.links)
            return f"{self._label(other.stable_key)} ({reasons})"

        requires, opens = self._progression.requires(key), self._progression.opens(key)
        lines.extend(("", "### Before and after", ""))
        lines.append("- Requires: " + ("; ".join(entry(e) for e in requires if not e.alternative) or "None recorded"))
        # Entries with the same number are needed together, and one number is enough.
        options = [
            " and ".join(entry(e) for e in requires if e.alternative == number)
            for number in sorted({e.alternative for e in requires if e.alternative})
        ]
        if options:
            lines.append("- One of: " + "; or ".join(options))
        lines.append(
            "- Opens: "
            + ("; ".join(("one of: " if e.alternative else "") + entry(e) for e in opens) or "None recorded")
        )
        lines.append("- Chain: " + self._labels_list(self._progression.chain(key), "None"))

    def _research(self, lines: list[str], names: set[str], known_texts: set[str]) -> None:
        # A single word finds the character only when no other character's name has it, so
        # "Verono" is a term and "Braxon", "Captain" and "Ripper" are not.
        others = [
            set(re.findall(r"[\w']+", name.lower()))
            for row in self._db.execute("SELECT npc_name, display_name FROM characters")
            for name in dict.fromkeys(row)
            if name and name not in names
        ]
        terms = set(names)
        for name in names:
            words = re.findall(r"[\w']+", re.split(r"\s+the\s+", name, maxsplit=1, flags=re.IGNORECASE)[0])
            terms.update(
                word
                for word in (words[0], words[-1])
                if len(word) >= 3 and word.lower() != "the" and not any(word.lower() in other for other in others)
            )
        pattern = re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(terms))) + r")(?!\w)", re.IGNORECASE)
        lines.extend(("", "### Research leads", "", "Name matches in other game text:", ""))
        seen: set[tuple[str, str, str]] = set()
        for kind, source, text in self._db.execute(
            "SELECT 'Dialog', character_stable_key, dialog_text FROM character_dialogs WHERE dialog_text IS NOT NULL "
            "UNION ALL SELECT 'Turn-in', quest_stable_key, dialog_on_success FROM quest_variants "
            "WHERE dialog_on_success IS NOT NULL "
            "UNION ALL SELECT 'Partial turn-in', quest_stable_key, dialog_on_partial_success FROM quest_variants "
            "WHERE dialog_on_partial_success IS NOT NULL "
            "UNION ALL SELECT 'Item lore', stable_key, lore FROM items WHERE lore IS NOT NULL ORDER BY 1, 2, 3"
        ):
            if pattern.search(text):
                quote = _inline(text)
                lead = (kind, self._label(source), quote)
                if quote not in known_texts and lead not in seen:
                    seen.add(lead)
                    lines.append(f"- {lead[0]}, {lead[1]}: {lead[2]}")
        if not seen:
            lines.append("- None found.")
