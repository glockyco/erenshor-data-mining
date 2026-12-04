from __future__ import annotations

import pytest

from erenshor.application.wiki_lua.datasets import key_hash
from erenshor.application.wiki_lua.lua_writer import module_text
from erenshor.application.wiki_lua.prerequisites import prerequisite_modules
from erenshor.domain.value_objects.progression import ProgressionLink, ProgressionNode, ProgressionPrerequisite

from .fakes import FakeProgressionRepository


def _node(key: str, name: str, tier: int) -> ProgressionNode:
    return ProgressionNode(key, key.partition(":")[0], name, True, tier, "way")


NODES = (
    _node("quest:first", "First Steps", 1),
    _node("quest:second", "Second Steps", 3),
    _node("quest:side", "A Side Errand", 2),
    _node("zone:locked", "Locked Vale", 2),
    _node("door:gate", "Gate of the Vale", 1),
    _node("item:stone", "Offering Stone", 1),
)
KNOWN = {"quest:first", "quest:second", "quest:side", "zone:locked", "item:stone"}


def _repository(**prerequisites: tuple[ProgressionPrerequisite, ...]) -> FakeProgressionRepository:
    return FakeProgressionRepository(NODES, {}, {key.replace("_", ":"): value for key, value in prerequisites.items()})


def _records(modules: dict[str, str]) -> dict[str, str]:
    return {path: text for path, text in modules.items() if "/" in path}


def test_a_record_lists_what_it_requires_and_opens_in_playthrough_order() -> None:
    stone = (ProgressionLink("required item", "item:stone"),)
    gate = (ProgressionLink("barrier", "door:gate"),)
    modules = prerequisite_modules(
        _repository(
            quest_second=(
                ProgressionPrerequisite("zone:locked", 0, gate),
                ProgressionPrerequisite("quest:first", 0, stone),
            ),
            zone_locked=(ProgressionPrerequisite("quest:first", 0, gate),),
        ),
        KNOWN,
        part_budget=100_000,
    )
    part = f"Prerequisites/{key_hash('quest:second')[0]}.lua"
    expected_second = {
        "requires": [
            {"key": "quest:first", "reasons": [{"relation": "required item", "key": "item:stone"}]},
            {"key": "zone:locked", "reasons": [{"relation": "barrier", "key": "door:gate"}]},
        ]
    }
    expected = "".join(module_text(expected_second).split()).removeprefix("return{").removesuffix("}")
    assert expected in "".join(modules[part].split())
    first = modules[f"Prerequisites/{key_hash('quest:first')[0]}.lua"]
    assert first.index('"zone:locked"') < first.index('"quest:second"')
    assert '["requires"]' not in first.split('["quest:first"] = {', 1)[1].split('["opens"]', 1)[0]


def test_alternatives_are_lists_of_which_one_is_enough_and_mark_what_they_open() -> None:
    link = (ProgressionLink("started", "quest:second"),)
    modules = prerequisite_modules(
        _repository(
            quest_second=(
                ProgressionPrerequisite("quest:first", 1, link),
                ProgressionPrerequisite("quest:side", 2, link),
                ProgressionPrerequisite("zone:locked", 2, link),
            )
        ),
        KNOWN,
        part_budget=100_000,
    )
    second = modules[f"Prerequisites/{key_hash('quest:second')[0]}.lua"]
    one_of = second.split('["oneOf"] = {', 1)[1]
    assert one_of.index('"quest:first"') < one_of.index('"quest:side"') < one_of.index('"zone:locked"')
    assert '["requires"]' not in second
    opened = modules[f"Prerequisites/{key_hash('quest:side')[0]}.lua"]
    assert '["choice"] = true' in opened.split('["quest:side"] = {', 1)[1]


def test_a_part_names_only_the_keys_without_a_page() -> None:
    modules = prerequisite_modules(
        _repository(
            zone_locked=(ProgressionPrerequisite("quest:first", 0, (ProgressionLink("barrier", "door:gate"),)),)
        ),
        KNOWN,
        part_budget=100_000,
    )
    names = [text.split('["names"] = {', 1)[1] for text in _records(modules).values()]
    assert all('["door:gate"] = "Gate of the Vale"' in text for text in names)
    assert not any("Locked Vale" in text or "First Steps" in text for text in names)


def test_a_step_without_prerequisites_and_openings_has_no_record() -> None:
    modules = prerequisite_modules(
        _repository(quest_second=(ProgressionPrerequisite("quest:first", 0, ()),)), KNOWN, part_budget=100_000
    )
    index = modules["Prerequisites.lua"]
    assert '"quest:first"' in index and '"quest:second"' in index
    assert '"quest:side"' not in index and '"zone:locked"' not in index


def test_changing_one_prerequisite_changes_only_the_parts_of_its_two_steps() -> None:
    nodes = tuple(_node(f"quest:{number}", f"Quest {number}", number) for number in range(60))
    known = {node.stable_key for node in nodes}
    pairs = {f"quest:{number}": (ProgressionPrerequisite(f"quest:{number - 1}", 0, ()),) for number in range(1, 60, 2)}

    def generate() -> dict[str, str]:
        return prerequisite_modules(FakeProgressionRepository(nodes, {}, pairs), known, part_budget=5000)

    before = generate()
    pairs["quest:7"] = (ProgressionPrerequisite("quest:6", 0, (ProgressionLink("after", "quest:6"),)),)
    after = generate()

    assert len(_records(before)) > 3
    changed = {path for path in before if before[path] != after.get(path)}
    index = after["Prerequisites.lua"]
    assert changed == {
        "Prerequisites/" + index.split(f'["quest:{number}"] = "', 1)[1].split('"', 1)[0] + ".lua" for number in (6, 7)
    }
    assert set(before) == set(after)


def test_a_relation_without_a_wording_fails_generation() -> None:
    repository = _repository(
        quest_second=(ProgressionPrerequisite("quest:first", 0, (ProgressionLink("new", "item:stone"),)),)
    )
    with pytest.raises(ValueError, match=r"no wording for the relations \['new'\] of quest:"):
        prerequisite_modules(repository, KNOWN, part_budget=100_000)


def test_a_quest_lists_its_own_chain() -> None:
    chains = {"quest:first": ("quest:first", "quest:second"), "quest:second": ("quest:first", "quest:second")}
    repository = FakeProgressionRepository(
        NODES, {}, {"quest:second": (ProgressionPrerequisite("quest:first", 0, ()),)}, chains
    )
    modules = prerequisite_modules(repository, KNOWN, part_budget=100_000)
    for key in chains:
        record = modules[f"Prerequisites/{key_hash(key)[0]}.lua"].split(f'["{key}"] = {{', 1)[1]
        chain = "".join(record.split('["chain"] = {', 1)[1].split("}", 1)[0].split())
        assert chain == '"quest:first","quest:second",'


def test_a_quest_that_no_way_reaches_has_a_record_that_says_so() -> None:
    nodes = (*NODES, ProgressionNode("quest:stuck", "quest", "No Ending", True, None, None))
    modules = prerequisite_modules(FakeProgressionRepository(nodes, {}), KNOWN, part_budget=100_000)
    record = modules[f"Prerequisites/{key_hash('quest:stuck')[0]}.lua"].split('["quest:stuck"] = {', 1)[1]
    assert '["unreachable"] = true' in record.split("}", 1)[0]
    assert '"quest:first"' not in modules["Prerequisites.lua"]
