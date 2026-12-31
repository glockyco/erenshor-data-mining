"""Quest repository for specialized quest queries."""

from collections import defaultdict
from typing import Any

from loguru import logger

from erenshor.domain.entities.quest import Quest
from erenshor.domain.value_objects.faction import FactionModifier
from erenshor.domain.value_objects.item_public_view import PublicSource
from erenshor.infrastructure.database.connection import DatabaseConnection
from erenshor.infrastructure.database.repositories.item_public_view import ItemPublicViewRepository
from erenshor.infrastructure.database.repository import BaseRepository, RepositoryError


def _paragraphs(value: object) -> list[str]:
    return [line.strip() for line in str(value or "").splitlines() if line.strip()]


class QuestRepository(BaseRepository[Quest]):
    """Read quest entities and panels with canonical item acquisition and use facts."""

    def __init__(self, db: DatabaseConnection, *, public_view: ItemPublicViewRepository | None = None) -> None:
        super().__init__(db)
        self._public_view = public_view

    def get_quests_for_wiki_generation(self) -> list[Quest]:
        """Get all quests for local Lua data module generation."""
        query = """
            SELECT *
            FROM quests
            ORDER BY display_name COLLATE NOCASE
        """

        try:
            rows = self._execute_raw(query, ())
            quests = [Quest.model_validate(dict(row)) for row in rows]
            logger.debug(f"Retrieved {len(quests)} quests for wiki generation")
            return quests
        except Exception as e:
            raise RepositoryError(f"Failed to retrieve quests for wiki: {e}") from e

    def get_faction_changes_for_quests(self, stable_keys: list[str]) -> dict[str, list[FactionModifier]]:
        """Get display-ready faction changes for Lua quest data."""
        if not stable_keys:
            return {}

        placeholders = ",".join("?" for _ in stable_keys)
        query = f"""
            SELECT
                qv.quest_stable_key,
                qfa.faction_stable_key,
                qfa.modifier_value,
                f.display_name AS faction_display_name,
                f.wiki_page_name AS faction_wiki_page_name
            FROM quest_variants qv
            JOIN quest_faction_affects qfa ON qfa.quest_variant_resource_name = qv.resource_name
            JOIN factions f ON f.stable_key = qfa.faction_stable_key
            WHERE qv.quest_stable_key IN ({placeholders})
            ORDER BY qv.quest_stable_key, f.display_name COLLATE NOCASE
        """

        try:
            rows = self._execute_raw(query, tuple(stable_keys))
            changes: dict[str, list[FactionModifier]] = {stable_key: [] for stable_key in stable_keys}
            for row in rows:
                changes[str(row["quest_stable_key"])].append(
                    FactionModifier(
                        faction_stable_key=str(row["faction_stable_key"]),
                        modifier_value=int(row["modifier_value"]),
                        faction_display_name=str(row["faction_display_name"]),
                        faction_wiki_page_name=row["faction_wiki_page_name"],
                    )
                )
            return changes
        except Exception as e:
            raise RepositoryError(f"Failed to retrieve quest faction changes: {e}") from e

    def get_quest_routes(self) -> list[dict[str, Any]]:
        """Every way the game starts or finishes a quest, starts first."""
        return [
            dict(row)
            for row in self._execute_raw(
                "SELECT * FROM quest_routes ORDER BY phase DESC, quest_stable_key, method, "
                "source_stable_key, note, variant_resource_name, dialog_index",
                (),
            )
        ]

    def get_quest_route_conditions(self) -> dict[str, list[dict[str, Any]]]:
        """The conditions of each route that has any, all of which must hold."""
        conditions: dict[str, list[dict[str, Any]]] = {}
        for row in self._execute_raw(
            "SELECT * FROM quest_route_conditions ORDER BY route_key, gate_key, group_index, atom_index", ()
        ):
            if row["group_index"] != 0:
                raise RepositoryError(f"Quest route has alternative conditions: {dict(row)}")
            conditions.setdefault(str(row["route_key"]), []).append(dict(row))
        return conditions

    def get_variant_items(self) -> list[tuple[str, str, str]]:
        """The resource, quest and item of each quest resource with a reward item, paid or not."""
        return [
            (str(row["resource_name"]), str(row["quest_stable_key"]), str(row["item_on_complete_stable_key"]))
            for row in self._execute_raw(
                "SELECT resource_name, quest_stable_key, item_on_complete_stable_key FROM quest_variants"
                " WHERE item_on_complete_stable_key IS NOT NULL ORDER BY resource_name",
                (),
            )
        ]

    def get_quest_panel_rows(self) -> dict[str, list[dict[str, object]]]:
        """Present canonical quest routes and their item grants as wiki panel rows."""
        try:
            quests = self._execute_raw(
                "SELECT stable_key FROM quests WHERE wiki_page_name IS NOT NULL ORDER BY stable_key", ()
            )
            panels: dict[str, list[dict[str, object]]] = {str(row["stable_key"]): [] for row in quests}
            routes = self.get_quest_routes()
            reward_routes = {
                (row["quest_stable_key"], row["variant_resource_name"], row["source_stable_key"])
                for row in routes
                if row["grants_resource_rewards"]
            }
            rewarded_variants = {(quest, variant) for quest, variant, _ in reward_routes}
            # The game changes factions when a quest finishes, by whatever route. A variant that
            # no route finishes changes none. A route without a variant finishes every variant.
            finished = {
                (row["quest_stable_key"], row["variant_resource_name"])
                for row in routes
                if row["phase"] == "completion"
            }
            partial_variants = {
                (row["quest_stable_key"], row["variant_resource_name"])
                for row in routes
                if row["phase"] == "start" and row["method"] == "partial_turnin"
            }
            if self._public_view is None:
                self._public_view = ItemPublicViewRepository(self.db)
            public_view = self._public_view
            acquisitions = [fact for fact in public_view.sources() if fact.kind in {"quest_reward", "dialog"}]
            uses = [fact for fact in public_view.uses() if fact.kind == "quest_requirement"]
            rewards: dict[tuple[str, str], list[PublicSource]] = {}
            for fact in acquisitions:
                if (
                    fact.kind == "quest_reward"
                    and (fact.source_stable_key, fact.variant_key, fact.source_copy_stable_key) in reward_routes
                ):
                    rewards.setdefault((str(fact.source_stable_key), str(fact.variant_key)), []).append(fact)
            variants = [
                dict(row)
                for row in self._execute_raw(
                    "SELECT * FROM quest_variants ORDER BY resource_name",
                    (),
                )
            ]
            turnin_rows: dict[str, dict[str, object]] = {}
            # The variant row of each rewarded resource and the item that its reward adds.
            rewarded_rows: dict[str, tuple[dict[str, object], object]] = {}
            variant_quests = {str(row["resource_name"]): str(row["quest_stable_key"]) for row in variants}
            for variant in variants:
                quest_key = str(variant["quest_stable_key"])
                if quest_key not in panels:
                    continue
                grants_rewards = (quest_key, variant["resource_name"]) in rewarded_variants
                row: dict[str, object] = {
                    "type": "variant",
                    "variant": variant["resource_name"],
                    "experience": variant["xp_on_complete"] if grants_rewards else 0,
                    "gold": variant["gold_on_complete"] if grants_rewards else 0,
                    "repeatable": bool(variant["repeatable"]),
                    "oncePerSpawn": bool(grants_rewards and variant["once_per_spawn_instance"]),
                    "partialAssigns": bool(
                        grants_rewards and (quest_key, variant["resource_name"]) in partial_variants
                    ),
                    "killsHolder": bool(grants_rewards and variant["kill_turn_in_holder"]),
                    "dropsInvulnerability": bool(grants_rewards and variant["drop_invuln_on_holder"]),
                }
                if variant["quest_name"]:
                    row["resourceTitle"] = variant["quest_name"]
                if journal := _paragraphs(variant["quest_desc"]):
                    row["journal"] = journal
                if dialogue := _paragraphs(variant["dialog_on_success"]):
                    row["turninDialogue"] = dialogue
                    if grants_rewards:
                        turnin_rows[str(variant["resource_name"])] = row
                if grants_rewards:
                    row["rewardMethod"] = "item_turnin"
                    rewarded_rows[str(variant["resource_name"])] = (row, variant["item_on_complete_stable_key"])
                item_rewards = rewards.get((quest_key, str(variant["resource_name"])), [])
                if item_rewards:
                    outcomes = {(fact.item_stable_key, self._reward_quantity(fact)) for fact in item_rewards}
                    if len(outcomes) != 1:
                        raise RepositoryError(f"Conflicting canonical rewards for {variant['resource_name']}")
                    row["item"], row["quantity"] = next(iter(outcomes))
                for column, field in (
                    ("assign_new_quest_on_complete_stable_key", "nextQuest"),
                    ("unlock_item_for_vendor_stable_key", "unlocksItem"),
                ):
                    if variant[column]:
                        row[field] = variant[column]
                panels[quest_key].append(row)

            for query, row_type, fields in (
                (
                    "SELECT * FROM quest_faction_affects ORDER BY quest_variant_resource_name, faction_stable_key",
                    "faction",
                    {"faction_stable_key": "faction", "modifier_value": "amount"},
                ),
                (
                    "SELECT * FROM quest_complete_other_quests "
                    "ORDER BY quest_variant_resource_name, completed_quest_stable_key",
                    "completes",
                    {"completed_quest_stable_key": "quest"},
                ),
            ):
                for record in self._execute_raw(query, ()):
                    variant_key = str(record["quest_variant_resource_name"])
                    quest_key = variant_quests[variant_key]
                    if quest_key in panels:
                        if row_type == "completes" and (quest_key, variant_key) not in rewarded_variants:
                            continue
                        if row_type == "faction" and not {(quest_key, variant_key), (quest_key, None)} & finished:
                            continue
                        child: dict[str, object] = {"type": row_type, "variant": variant_key}
                        child.update({field: record[column] for column, field in fields.items()})
                        panels[quest_key].append(child)
            for record in self._execute_raw(
                "SELECT q.quest_stable_key, t.text, t.way, t.prefix, t.is_random FROM scripted_texts t "
                "JOIN scripted_text_quests q ON q.text_key = t.text_key "
                "ORDER BY q.quest_stable_key, t.object_key, t.script, t.field, t.line_index",
                (),
            ):
                if record["quest_stable_key"] in panels:
                    event: dict[str, object] = {"type": "event", "line": record["text"], "way": record["way"]}
                    if record["prefix"]:
                        event["prefix"] = record["prefix"]
                    if record["is_random"]:
                        event["random"] = True
                    panels[record["quest_stable_key"]].append(event)
            for use in sorted(
                uses,
                key=lambda fact: (
                    fact.variant_key or "",
                    -1 if fact.material_slot is None else fact.material_slot,
                    fact.item_stable_key,
                    fact.use_key,
                ),
            ):
                if use.target_stable_key is None or use.target_stable_key not in panels:
                    continue
                if (use.target_stable_key, use.variant_key) not in rewarded_variants:
                    continue
                if use.quantity_min != use.quantity_max or use.quantity_min is None:
                    raise RepositoryError(f"Quest requirement {use.use_key} has no exact quantity")
                panels[use.target_stable_key].append(
                    {
                        "type": "required",
                        "variant": use.variant_key,
                        "requiredSlot": use.material_slot,
                        "item": use.item_stable_key,
                        "quantity": int(use.quantity_min),
                    }
                )
                # The trade takes the required items and then adds ItemOnComplete, so an
                # item reward that the turn-in also asks for comes back to the player.
                rewarded, reward_item = rewarded_rows[str(use.variant_key)]
                if reward_item == use.item_stable_key:
                    rewarded["returnsItem"] = reward_item

            self._add_panel_sources(panels, routes, acquisitions, turnin_rows)
            return panels
        except Exception as e:
            raise RepositoryError(f"Failed to retrieve quest panels: {e}") from e

    @staticmethod
    def _reward_quantity(fact: PublicSource) -> int:
        if fact.quantity_min is None or fact.quantity_min != fact.quantity_max:
            raise RepositoryError(f"Quest item grant {fact.source_key} has no exact quantity")
        return int(fact.quantity_min)

    def _append_item_route(
        self,
        panels: dict[str, list[dict[str, object]]],
        quest_key: str,
        route: dict[str, object],
        fact: PublicSource,
    ) -> None:
        """Furniture is a property of the public grant's alternative placements."""
        assert self._public_view is not None
        condition_sets = [
            (*fact.conditions, *place.conditions) for place in self._public_view.places(fact.place_set_key)
        ] or [fact.conditions]
        alternatives = [
            [atom for atom in conditions if atom.predicate == "room_furnished"] for conditions in condition_sets
        ]
        if not alternatives or any(not atoms for atoms in alternatives):
            panels[quest_key].append(route)
            return
        seen: set[tuple[str | None, str | None]] = set()
        for atoms in alternatives:
            for atom in atoms:
                condition = (atom.reference_stable_key, atom.reference_slot)
                if condition not in seen:
                    seen.add(condition)
                    panels[quest_key].append(
                        route | {"furniture": atom.reference_stable_key, "room": atom.reference_slot}
                    )

    def _add_panel_sources(
        self,
        panels: dict[str, list[dict[str, object]]],
        routes: list[dict[str, object]],
        acquisitions: list[PublicSource],
        turnin_rows: dict[str, dict[str, object]],
    ) -> None:
        """Join route facts to wiki representatives and placement qualifiers."""
        conversations: dict[tuple[str, int], list[dict[str, object]]] = defaultdict(list)
        for step in self._execute_raw(
            "SELECT p.*, d.assign_quest_variant_resource_name FROM quest_dialog_path_steps p "
            "JOIN character_dialogs d ON d.character_stable_key = p.character_stable_key "
            "AND d.dialog_index = p.assigning_dialog_index "
            "ORDER BY p.character_stable_key, p.assigning_dialog_index, p.step_index",
            (),
        ):
            conversations[step["character_stable_key"], step["assigning_dialog_index"]].append(dict(step))
        notes = {
            str(item["stable_key"]): _paragraphs(item["lore"])
            for item in self._execute_raw(
                "SELECT stable_key, lore FROM items WHERE stable_key IN ("
                "SELECT source_stable_key FROM quest_routes WHERE phase = 'start' AND method = 'item_read')",
                (),
            )
        }
        speakers: dict[str, list[str]] = defaultdict(list)
        representatives = {
            str(row["group_key"]): row["stable_key"]
            for row in self._execute_raw(
                "SELECT group_key, MIN(member_stable_key) AS stable_key "
                "FROM character_deduplications WHERE is_wiki_generated = 1 GROUP BY group_key",
                (),
            )
        }
        placements: dict[str, list[dict[str, object]]] = {}
        for placement in self._execute_raw(
            "SELECT DISTINCT character_stable_key, furniture_item_stable_key, furniture_slot "
            "FROM character_spawns WHERE character_stable_key IN ("
            "SELECT source_stable_key FROM quest_routes WHERE source_kind = 'character') "
            "ORDER BY character_stable_key, furniture_item_stable_key, furniture_slot",
            (),
        ):
            qualifier = (
                {"furniture": placement["furniture_item_stable_key"], "room": placement["furniture_slot"]}
                if placement["furniture_item_stable_key"]
                else {}
            )
            placements.setdefault(str(placement["character_stable_key"]), []).append(qualifier)
        # Where each route's character copy stands, so a page can name the quest's zone.
        zones: dict[str, list[str]] = {}
        for placement in self._execute_raw(
            "SELECT DISTINCT character_stable_key, zone_stable_key FROM character_spawns "
            "WHERE zone_stable_key IS NOT NULL AND character_stable_key IN ("
            "SELECT source_stable_key FROM quest_routes WHERE source_kind = 'character') "
            "ORDER BY character_stable_key, zone_stable_key",
            (),
        ):
            zones.setdefault(str(placement["character_stable_key"]), []).append(str(placement["zone_stable_key"]))
        conditions: dict[str, dict[str, object]] = {}
        fields = {
            "quest_done": "prerequisites",
            "quest_not_done": "blockedByQuest",
            "item_not_owned": "notOwnedItem",
            "item_held": "requiredItem",
        }
        for atom in (atom for atoms in self.get_quest_route_conditions().values() for atom in atoms):
            if atom["atom_kind"] not in fields:
                raise RepositoryError(f"Cannot present quest route condition {dict(atom)}")
            target = conditions.setdefault(str(atom["route_key"]), {})
            field = fields[atom["atom_kind"]]
            if field == "prerequisites":
                # A route needs every quest of its one condition group.
                quests = target.setdefault(field, [])
                if isinstance(quests, list) and atom["atom_stable_key"] not in quests:
                    quests.append(atom["atom_stable_key"])
                continue
            if field in target and target[field] != atom["atom_stable_key"]:
                raise RepositoryError(f"Cannot present multiple {field} conditions for route {atom['route_key']}")
            target[field] = atom["atom_stable_key"]
        trade_rewards: dict[tuple[str | None, str | None, str | None], list[PublicSource]] = {}
        dialog_rewards: dict[tuple[str | None, str | None], PublicSource] = {}
        for fact in acquisitions:
            if fact.kind == "quest_reward":
                trade_rewards.setdefault(
                    (fact.source_stable_key, fact.source_copy_stable_key, fact.variant_key), []
                ).append(fact)
            else:
                dialog_rewards[(fact.source_copy_stable_key, fact.variant_key)] = fact
        rewarded_sources = {
            (route["quest_stable_key"], route["source_stable_key"])
            for route in routes
            if route["grants_resource_rewards"]
            and (route["quest_stable_key"], route["source_stable_key"], route["variant_resource_name"]) in trade_rewards
        }
        generic_rows: set[tuple[object, ...]] = set()
        grants: list[tuple[str, dict[str, object], PublicSource]] = []
        for route in routes:
            quest = str(route["quest_stable_key"])
            if quest not in panels:
                continue
            row: dict[str, object] = {
                "type": "acquisition" if route["phase"] == "start" else "completion",
                "method": route["method"],
            }
            source = str(route["source_stable_key"]) if route["source_stable_key"] is not None else None
            resource = str(route["variant_resource_name"]) if route["variant_resource_name"] is not None else None
            group = route["source_group_key"]
            rewards = trade_rewards.get((quest, source, resource), []) if route["grants_resource_rewards"] else []
            if route["source_kind"] == "character":
                representative = representatives.get(str(group))
                if not representative and not rewards:
                    continue
                row.update(sourceCopy=source, source=representative or group, sourceKind="character")
                if zones.get(str(source)):
                    row["zones"] = zones[str(source)]
            elif source:
                row.update(source=source, sourceKind=route["source_kind"])
            if route["phase"] == "start" and source:
                if route["method"] == "dialog" and isinstance(route["dialog_index"], int):
                    dialogue = conversations[source, route["dialog_index"]]
                    if not dialogue:
                        raise RepositoryError(
                            f"Missing quest {quest} conversation for {source} dialog {route['dialog_index']}"
                        )
                    row["startKeywords"] = [step["keyword"] for step in dialogue]
                    row["startReplies"] = [step["reply"] for step in dialogue]
                    if (dialog_variant := dialogue[0]["assign_quest_variant_resource_name"]) is not None:
                        row["dialogVariant"] = dialog_variant
                    for step in dialogue:
                        if step["hint_text"] is not None:
                            row["startHint"] = step["hint_text"]
                            if step["hint_source_stable_key"] is not None:
                                row["startHintSource"] = step["hint_source_stable_key"]
                            break
                elif route["method"] == "item_read" and notes.get(source):
                    row["noteText"] = notes[source]
            if route["grants_resource_rewards"] and resource is not None and resource in turnin_rows:
                speaker = str(row["source"])
                if speaker not in speakers[resource]:
                    speakers[resource].append(speaker)
            for column, field in (("dialog_index", "dialogIndex"), ("keywords", "keywords"), ("note", "note")):
                if route[column] is not None:
                    row[field] = route[column]
            row.update(conditions.get(str(route["route_key"]), {}))
            if resource is not None and not route["grants_resource_rewards"]:
                row["sourceVariant" if route["method"] == "quest_chain" else "variant"] = resource
            if rewards:
                for fact in rewards:
                    grants.append(
                        (
                            quest,
                            {
                                "type": "completion",
                                "method": route["method"],
                                "variant": resource,
                                "source": row["source"],
                                "sourceKind": "character",
                                "sourceCopy": source,
                                "mechanic": fact.mechanic,
                                "acquisitionKey": fact.source_key,
                                "item": fact.item_stable_key,
                                "quantity": self._reward_quantity(fact),
                                **({"zones": zones[str(source)]} if zones.get(str(source)) else {}),
                            },
                            fact,
                        )
                    )
                continue
            if route["grants_resource_rewards"]:
                # The panel collapses resource variants without item grants to one source row.
                if (quest, source) in rewarded_sources:
                    continue
                identity = (
                    quest,
                    *sorted(
                        (field, tuple(value) if isinstance(value, list) else value) for field, value in row.items()
                    ),
                )
                if identity in generic_rows:
                    continue
                generic_rows.add(identity)
            gift = dialog_rewards.get((source, str(route["dialog_index"])))
            if route["phase"] == "completion" and gift is not None:
                row.update(
                    item=gift.item_stable_key, quantity=self._reward_quantity(gift), acquisitionKey=gift.source_key
                )
                self._append_item_route(panels, quest, row, gift)
                continue
            qualifiers = placements.get(str(source), [{}])
            if {} in qualifiers:
                panels[quest].append(row)
            else:
                panels[quest].extend(row | qualifier for qualifier in qualifiers)
        for quest, row, fact in sorted(grants, key=lambda grant: (grant[2].item_stable_key, grant[2].source_key)):
            self._append_item_route(panels, quest, row, fact)
        for resource, sources in speakers.items():
            turnin_rows[resource]["turninSpeakers"] = sources
