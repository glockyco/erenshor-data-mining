using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.Navigation;
using AdventureGuide.Patches;
using AdventureGuide.State;
using AdventureGuide.UI;
using UnityEngine;

namespace AdventureGuide.Tests;

/// <summary>
/// Changes after which the guide once kept an old answer. The random changes of
/// GuideWalkTests meet some of them rarely or never, such as a script that
/// switches a character off, or need quests that today's data doesn't have.
/// </summary>
[Collection("Game state")]
public sealed class OldAnswersTests
{
    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);

    private static TestPlayer At(string scene, int level, params string[] tracked) =>
        new("player", level, scene, [], [], [], [], [], false, tracked);

    /// <summary>Two seconds, after which the tracker has looked at everything again.</summary>
    private const int AWhile = 130;

    private static void Play(
        GuideData data,
        TestPlayer player,
        string[] pages,
        Action<TestGame, TestGuide> test
    )
    {
        using var game = new TestGame(data, player);
        using var guide = new TestGuide(data, game, pages.Select(name => data.GetByDBName(name)!));
        guide.Connect();
        game.Enter(player.Scene);
        foreach (string name in player.Tracked)
            guide.Tracker.Track(name);
        guide.Run(AWhile);
        test(game, guide);
    }

    private static void ShowsTheSameAsANewGuide(TestGuide guide, string answer)
    {
        using var fresh = guide.Fresh();
        string kept = guide.Answers()[answer];
        string right = fresh.Answers()[answer];
        Assert.True(kept == right, $"kept: {kept}\nright: {right}");
    }

    // The places of the arrow also rest on the level, which changes without
    // changing the plan. The same goes for standings and routes.
    [Fact]
    public void After_a_level_up_the_arrow_leads_to_enemies_in_reach() =>
        Play(Guide, At("Abyssal", 5), [], (_, guide) =>
        {
            guide.Follow("ANGLERRING");
            guide.Run(AWhile);
            GameData.PlayerStats!.Level = 34;
            guide.Run(AWhile);

            using var fresh = guide.Fresh();
            Assert.Equal(fresh.Nav.Target!.DisplayName, guide.Nav.Target!.DisplayName);
        });

    [Fact]
    public void A_locked_way_names_only_what_is_still_missing() =>
        Play(Guide, At("BloomingSepulcher", 30), [], (game, guide) =>
        {
            game.Hunt("VitheosEnd");
            guide.Run(AWhile);
            game.Finish("PORTALTOVITHEOSREST");
            guide.Run(AWhile);

            string finished = Guide.GetByDBName("PORTALTOVITHEOSREST")!.DisplayName;
            Assert.DoesNotContain(finished, guide.Nav.ZoneLineWaypoint!.DisplayName);
        });

    // An offering brings the first one, a won fight and events the others. All of them
    // can walk away from where they appear.
    [Theory]
    [InlineData("SivakayanOre", "Braxonian", "character:candlekeeper", "Candlekeeper")]
    [InlineData("ArenaToken", "PlaneOfSoluna", "character:zenithchest", "Solunarian Chest")]
    [InlineData("ArenaToken", "PlaneOfBrax", "character:braxbridgechest", "Braxonian Chest")]
    [InlineData(null, "Soluna", "character:freed spirit of raval", "Freed Spirit")]
    public void A_character_that_a_script_brings_has_a_marker_while_it_lives(
        string? quest,
        string scene,
        string key,
        string name
    ) =>
        Play(
            Guide,
            At(scene, 30) with
            {
                Active = quest == null ? [] : [quest],
                Completed = ["CLAIMRELIQUARY"],
                Claimed = true,
            },
            [],
            (game, guide) =>
            {
                foreach (var gate in Guide.GateItems.Values)
                    if (gate.GameId != null)
                        GameData.Keyring!.Add(gate.GameId);
                guide.Run(AWhile);
                int before = Count(guide, name);
                var npc = game.Appear(key);
                guide.Run(2);
                Assert.Equal(before + 1, Count(guide, name));

                npc.transform.position = new Vector3(5f, 0f, 5f);
                game.Kill(NPCTable.LiveNPCs[0]);
                guide.Run(2);
                Assert.Equal(before + 1, Count(guide, name));

                game.Vanish(npc);
                guide.Run(2);
                Assert.Equal(before, Count(guide, name));
            }
        );

    private static int Count(TestGuide guide, string name) =>
        guide.Answers()["markers"].Split('\n').Count(line => line.Contains(name));

    // FernallaFightEvent and others stop a spawn point while their fight runs.
    [Fact]
    public void A_spawn_point_that_a_script_stops_shows_no_respawn() =>
        Play(
            Guide,
            At("Ripper", 30, "RipperBadges") with
            {
                Active = ["RipperBadges"],
            },
            [],
            (game, guide) =>
            {
                var soldier = NPCTable.LiveNPCs.First(npc => npc.NPCName == "Ripper Soldier");
                var point = game.Points.First(point => point.SpawnedNPC == soldier);
                game.Kill(soldier);
                guide.Run(AWhile);
                Assert.Contains("DeadSpawn", guide.Answers()["markers"]);
                point.canSpawn = false;
                guide.Run(2);
                Assert.DoesNotContain("DeadSpawn", guide.Answers()["markers"]);

                point.canSpawn = true;
                guide.Run(2);
                Assert.Contains("DeadSpawn", guide.Answers()["markers"]);
            }
        );

    [Fact]
    public void A_corpse_of_a_placed_character_counts_as_dead() =>
        Play(Guide, At("Azure", 10), [], (game, guide) =>
        {
            const string key = "character:isaac salaman:azure:124.92:26.25:350.89";
            var spawn = Guide.CharacterSpawns[key][0];
            var bridge = new SpawnPointBridge();
            bridge.Rebuild();
            SpawnPointBridge.SpawnState Now() =>
                bridge.GetState(spawn.X, spawn.Y, spawn.Z, key, "Isaac Salaman").State;
            Assert.Equal(SpawnPointBridge.SpawnState.Alive, Now());

            var at = new Vector3(spawn.X, spawn.Y, spawn.Z);
            game.Kill(
                UnityEngine
                    .Object.FindObjectsOfType<NPC>()
                    .First(npc => npc.transform.position == at)
            );

            Assert.Equal(SpawnPointBridge.SpawnState.DirectlyPlacedDead, Now());
        });

    [Fact]
    public void The_arrow_passes_over_a_character_that_is_switched_off() =>
        Play(Guide, At("Ripper", 30), [], (_, guide) =>
        {
            guide.Follow("RipperBadges");
            guide.Run(AWhile);
            var nearest = NPCTable.LiveNPCs.First(npc =>
                npc.transform.position == guide.Nav.Target!.Position
            );
            nearest.gameObject.activeInHierarchy = false;
            guide.Run(AWhile);

            Assert.NotEqual(nearest.transform.position, guide.Nav.Target!.Position);
        });

    [Fact]
    public void A_character_that_a_script_switches_off_has_no_marker_until_it_is_back() =>
        Play(Guide, At("Azure", 10), [], (game, guide) =>
        {
            const string marker = "QuestGiver | Shady Fisherman |";
            const string respawn = "Re-enter zone to respawn";
            var giver = UnityEngine
                .Object.FindObjectsOfType<NPC>()
                .First(npc => npc.NPCName == "Shady Fisherman");
            Assert.Contains(marker, guide.Answers()["markers"]);

            // It isn't dead, so entering the zone again wouldn't bring it back.
            game.Switch(giver.gameObject, on: false);
            guide.Run(2);
            Assert.DoesNotContain("Shady Fisherman", guide.Answers()["markers"]);
            ShowsTheSameAsANewGuide(guide, "markers");

            game.Switch(giver.gameObject, on: true);
            guide.Run(2);
            Assert.Contains(marker, guide.Answers()["markers"]);

            game.Kill(giver);
            guide.Run(2);
            Assert.Contains(respawn, guide.Answers()["markers"]);
        });

    [Fact]
    public void The_page_shows_the_way_that_is_nearest_now() =>
        Play(Guide, At("Azure", 10), ["BreadedIslandFinMade"], (game, guide) =>
        {
            var spawn = Guide.CharacterSpawns["character:isaac salaman:azure:124.92:26.25:350.89"][
                0
            ];
            game.StandAt(new Vector3(spawn.X, spawn.Y, spawn.Z));
            guide.Run(AWhile);

            ShowsTheSameAsANewGuide(guide, "page of BreadedIslandFinMade");
        });

    [Fact]
    public void After_a_treasure_hunt_the_arrow_explains_the_step_again() =>
        Play(Guide, At("Azure", 30), [], (game, guide) =>
        {
            guide.Follow("ShardsToStones1");
            game.Hunt("Brake");
            guide.Run(AWhile);
            game.Hunt("");
            guide.Run(AWhile);

            ShowsTheSameAsANewGuide(guide, "arrow");
        });

    // The quest page is drawn before the tracker, so a click there comes between
    // the guide's update and the tracker.
    [Fact]
    public void After_a_click_on_NAV_the_tracker_shows_the_distance_soon() =>
        Play(Guide, At("Stowaway", 1, "Alice Hewer's Necklace"), [], (_, guide) =>
        {
            guide.Tick();
            guide.Follow("Alice Hewer's Necklace");
            guide.Draw();
            guide.Run(60);

            ShowsTheSameAsANewGuide(guide, "row of Alice Hewer's Necklace");
        });

    // The row stood at the old way until the tracker's next look after 2 s.
    [Fact]
    public void After_a_click_on_another_way_of_the_same_step_the_row_follows_at_once() =>
        Play(Guide, At("Stowaway", 10, "BearMeat"), [], (game, guide) =>
        {
            guide.Follow("BearMeat");
            guide.Run(AWhile);
            var (quest, step) = (guide.Nav.OriginQuest!, guide.Nav.OriginStep!);
            int rows = 0;
            foreach (var way in SourceChoice.ForSources(ItemSourcePolicy.SourcesFor(quest, step)!))
            {
                guide.Tick();
                Assert.True(guide.Nav.NavigateToSource(way, step, quest, game.Scene));
                guide.Draw();
                string? shown = guide.Rows.RowOf(quest, quest.DBName).Distance;
                guide.Run(AWhile);
                Assert.Equal(guide.Rows.RowOf(quest, quest.DBName).Distance, shown);
                rows++;
            }
            Assert.True(rows > 1);
        });

    // Moving the thorn in the bag makes its step the current one for a moment.
    [Fact]
    public void A_chosen_way_survives_an_item_on_the_cursor()
    {
        static int WithWays(List<QuestStep> steps, QuestEntry quest) =>
            steps.FindIndex(1, step =>
                step.TargetType == "item"
                && SourceChoice.ForSources(ItemSourcePolicy.SourcesFor(quest, step) ?? []).Count > 1
            );
        var ownWays = 0;
        foreach (
            var quest in Guide.All.Where(quest =>
                quest is { Flags: not { Repeatable: true }, Steps.Count: > 1 }
                && WithWays(quest.Steps, quest) is var found and > 0
                && quest.Steps.Take(found).All(step => step.TargetType == "item")
            )
        )
        {
            var steps = quest.Steps!;
            int at = WithWays(steps, quest);
            var player = At("Azure", 30) with
            {
                Active = [quest.DBName],
                Bags = steps
                    .Take(at)
                    .DistinctBy(step => step.TargetKey)
                    .ToDictionary(step => step.TargetKey!, step => step.Quantity ?? 1),
            };
            Play(Guide, player, [], (game, guide) =>
            {
                guide.Follow(quest.DBName);
                guide.Run(AWhile);
                if (guide.Nav.OriginStep!.Order != steps[at].Order)
                    return;
                string guides = guide.Answers()["arrow"];
                var sources = ItemSourcePolicy.SourcesFor(quest, steps[at])!;
                foreach (var way in SourceChoice.ForSources(sources).Take(3))
                {
                    Assert.True(guide.Nav.NavigateToSource(way, steps[at], quest, game.Scene));
                    guide.Run(AWhile);
                    string chosen = guide.Answers()["arrow"];
                    ownWays += chosen == guides ? 0 : 1;

                    game.Move(steps[0].TargetKey!);
                    guide.Run(AWhile);
                    game.Move(steps[0].TargetKey!);
                    guide.Run(AWhile);
                    Assert.Equal(chosen, guide.Answers()["arrow"]);
                }
            });
        }
        Assert.True(ownWays > 0);
    }

    [Fact]
    public void A_chosen_way_survives_a_treasure_hunt() =>
        Play(Guide, At("Stowaway", 10), [], (game, guide) =>
        {
            guide.Follow("BearMeat");
            var (quest, step) = (guide.Nav.OriginQuest!, guide.Nav.OriginStep!);
            foreach (var way in SourceChoice.ForSources(ItemSourcePolicy.SourcesFor(quest, step)!))
            {
                Assert.True(guide.Nav.NavigateToSource(way, step, quest, game.Scene));
                guide.Run(AWhile);
                string chosen = guide.Answers()["arrow"];
                game.Hunt("Brake");
                guide.Run(AWhile);
                Assert.Null(guide.Nav.OriginQuest);
                game.Hunt("");
                guide.Run(AWhile);
                Assert.Equal(chosen, guide.Answers()["arrow"]);
            }
        });

    [Fact]
    public void A_repeatable_quest_that_is_handed_in_during_a_hunt_is_not_followed_after_it()
    {
        var quest = Guide.All.First(quest => quest is { Flags.Repeatable: true, HasSteps: true });
        Play(Guide, At("Azure", 10), [], (game, guide) =>
        {
            guide.Follow(quest.DBName);
            guide.Run(AWhile);
            game.Hunt("Brake");
            guide.Run(AWhile);
            game.Finish(quest.DBName);
            guide.Run(AWhile);
            Assert.Equal("Brake", guide.Nav.Target?.Scene);

            game.Hunt("");
            guide.Run(AWhile);
            Assert.Null(guide.Nav.OriginQuest);
            Assert.Null(guide.Nav.Target);
        });
    }

    // The factions are read after the quests and the items, and the game creates them
    // later than the player.
    [Fact]
    public void A_look_that_fails_halfway_loses_no_change() =>
        Play(Guide, At("Stowaway", 10, "BearMeat"), ["BearMeat"], (game, guide) =>
        {
            guide.Follow("BearMeat");
            guide.Run(AWhile);
            var factions = GlobalFactionManager.AllFactions;
            string item = guide.Nav.OriginStep!.TargetKey!;
            game.Loot(item, guide.Nav.OriginStep.Quantity ?? 1);
            GlobalFactionManager.AllFactions = null!;
            Assert.Equal(1, game.Failures(guide.Tick));

            GlobalFactionManager.AllFactions = factions;
            guide.Run(AWhile);
            using var fresh = guide.Fresh();
            Assert.Equal(fresh.State.CountItem(item), guide.State.CountItem(item));
            Assert.Equal(fresh.Nav.OriginStep?.Order, guide.Nav.OriginStep?.Order);
            ShowsTheSameAsANewGuide(guide, "page of BearMeat");
            ShowsTheSameAsANewGuide(guide, "row of BearMeat");
        });

    [Fact]
    public void A_note_that_fails_is_told_once_and_the_next_one_still() =>
        Play(Guide, At("Stowaway", 10, "BearMeat", "WoflMeat"), [], (game, guide) =>
        {
            var told = new List<string>();
            guide.Tracker.QuestCompleted += name =>
            {
                told.Add(name);
                if (told.Count == 1)
                    throw new InvalidOperationException();
            };
            game.Finish("BearMeat");
            game.Finish("WoflMeat");
            Assert.Equal(1, game.Failures(guide.Tick));
            guide.Run(AWhile);
            Assert.Equal(["BearMeat", "WoflMeat"], told);
        });

    [Fact]
    public void A_body_that_cannot_be_read_costs_only_itself() =>
        Play(Guide, At("Stowaway", 10, "BearMeat"), [], (game, guide) =>
        {
            guide.Follow("BearMeat");
            string meat = guide.Nav.OriginStep!.TargetKey!;
            var (unreadable, other, last) = (
                NPCTable.LiveNPCs[0],
                NPCTable.LiveNPCs[1],
                NPCTable.LiveNPCs[2]
            );
            unreadable.NPCName = "Unreadable";
            other.NPCName = "Other";
            game.Kill(unreadable, meat);
            game.Kill(other, meat);
            var loot = unreadable.GetComponent<LootTable>()!;
            var drops = loot.ActualDrops;
            loot.ActualDrops = null!;
            Assert.Equal(1, game.Failures(() => guide.Run(AWhile)));
            Assert.Contains("Other", guide.Answers()["needed loot"]);
            Assert.DoesNotContain("Unreadable", guide.Answers()["needed loot"]);

            // It isn't tried again in every frame, but with the next search.
            loot.ActualDrops = drops;
            guide.Run(2);
            Assert.DoesNotContain("Unreadable", guide.Answers()["needed loot"]);
            game.Kill(last);
            guide.Run(2);
            Assert.Contains("Unreadable", guide.Answers()["needed loot"]);
        });

    // An update of the game can make a part fail in every frame.
    [Fact]
    public void While_the_look_at_the_game_fails_the_rest_goes_on() =>
        Play(Guide, At("Stowaway", 10, "BearMeat"), [], (game, guide) =>
        {
            guide.Follow("BearMeat");
            guide.Run(AWhile);
            GlobalFactionManager.AllFactions = null!;
            int failures = game.Failures(() =>
            {
                game.Accept("LUNCHBAG");
                game.StandAt(guide.Nav.Target!.Position);
                guide.Run(AWhile);
                Assert.Equal(0f, guide.Nav.Distance, 0.1f);
                Assert.Contains("LUNCHBAG", guide.Tracker.TrackedQuests);

                int writes = guide.Writes;
                guide.Follow("ANGLERRING");
                guide.Run(AWhile);
                Assert.True(guide.Writes > writes);

                guide.Follow("BearMeat");
                game.Enter("Hidden");
                guide.Run(AWhile);
                Assert.Equal("Hidden", guide.State.CurrentZone);
                // The way starts in the new zone.
                Assert.Equal("Hidden", guide.Nav.ZoneLineWaypoint?.Scene);
            });
            Assert.Equal(1, failures);
        });

    // ShiverEvent writes to the list of completed quests itself.
    [Fact]
    public void A_quest_that_a_script_finishes_leaves_the_tracker() =>
        Play(Guide, At("Stowaway", 10, "LUNCHBAG", "BearMeat", "WoflMeat"), [], (game, guide) =>
        {
            int told = 0;
            guide.Tracker.QuestCompleted += _ => told++;
            game.FinishByScript("LUNCHBAG");
            guide.Run(AWhile);
            Assert.Equal(["BearMeat", "WoflMeat"], guide.Tracker.TrackedQuests);
            Assert.Equal(1, told);
        });

    // Nobody saw these deaths, so no respawn time leads the arrow.
    [Fact]
    public void The_arrow_finds_the_nearest_place_of_a_character_that_is_nowhere_alive()
    {
        var quest = Guide.GetByDBName("LostFaith")!;
        var step = quest.Steps!.Find(step => step.TargetType == "character")!;
        var places = Guide
            .CharacterSpawns[step.TargetKey!]
            .Where(spawn => spawn.Scene == "Soluna")
            .Select(spawn => new Vector3(spawn.X, spawn.Y, spawn.Z))
            .ToList();
        Assert.True(places.Count > 1);
        Play(Guide, At("Soluna", 30), [], (game, guide) =>
        {
            foreach (var npc in NPCTable.LiveNPCs.ToList())
                game.Kill(npc);
            // The game saves how long each place still waits.
            game.Enter("Stowaway");
            game.Enter("Soluna");
            guide.Nav.NavigateTo(step, quest, game.Scene);
            foreach (var place in places)
            {
                game.StandAt(place);
                guide.Tick();
                Assert.Equal(0f, guide.Nav.Distance, 1f);
            }

            // Each choice searches a path to every place, so it waits for 10 m.
            guide.Tick();
            int before = UnityEngine.AI.NavMesh.Paths;
            for (int meter = 1; meter <= 50; meter++)
            {
                game.StandAt(places[^1] + new Vector3(meter, 0f, 0f));
                guide.Tick();
            }
            Assert.InRange(UnityEngine.AI.NavMesh.Paths - before, places.Count, 5 * places.Count);
        });
    }

    [Fact]
    public void The_marker_of_needed_loot_goes_with_the_body() =>
        Play(Guide, At("Stowaway", 10, "BearMeat"), [], (game, guide) =>
        {
            guide.Run(AWhile);
            var npc = NPCTable.LiveNPCs[0];
            game.Kill(npc, Guide.GetByDBName("BearMeat")!.Steps![0].TargetKey!);
            guide.Run(2);
            string[] with = guide.Answers()["markers"].Split('\n');
            npc.rotTimer = 1f;
            guide.Run(3);
            string[] without = guide.Answers()["markers"].Split('\n');
            Assert.Single(with.Except(without), line => line.Contains("Loot"));
        });

    // Writing the file takes a millisecond or more, and so does the arrow's search.
    [Fact]
    public void An_accepted_quest_is_saved_in_a_frame_without_a_search() =>
        Play(Guide, At("Stowaway", 10), [], (game, guide) =>
        {
            guide.Follow("BearMeat");
            guide.Run(AWhile);
            int writes = guide.Writes;
            game.Accept("LUNCHBAG");
            guide.Tick();
            Assert.Contains("LUNCHBAG", guide.Tracker.TrackedQuests);
            Assert.Equal(writes, guide.Writes);
            guide.Run(AWhile);
            Assert.True(guide.Writes > writes);
        });

    [Fact]
    public void A_click_on_the_treasure_hunt_shows_its_distance_at_once() =>
        Play(Guide, At("Stowaway", 10), [], (game, guide) =>
        {
            game.Hunt("Stowaway", new Vector3(30f, 0f, 40f));
            guide.Run(AWhile);
            guide.Follow("BearMeat");
            guide.Run(AWhile);
            game.StandAt(Vector3.zero);
            guide.Nav.NavigateToTreasureHunt("", 0);
            Assert.Equal(50f, guide.Nav.Distance, 0.1f);
        });

    // The arrow leads to the body, but it still names the nearest enemy for the next item.
    [Fact]
    public void Needed_loot_keeps_the_nearest_enemy_up_to_date() =>
        Play(Guide, At("Rottenfoot", 13) with { Active = ["RottenfootSash"] }, [], (game, guide) =>
        {
            guide.Follow("RottenfootSash");
            guide.Run(AWhile);
            game.Kill(NPCTable.LiveNPCs[0], "item:belt - 10 - rottenfoot sash");
            foreach (string name in new[] { "Rottenfoot Mauler", "Rottenfoot Witchdoctor" })
            {
                var enemy = NPCTable.LiveNPCs.First(npc => npc.NPCName == name);
                game.StandAt(enemy.transform.position);
                guide.Run(AWhile);
                Assert.Contains(name, guide.Nav.NextActionLabel);
            }
        });

    // The step leads to the hunt itself, so the hunt doesn't pause it.
    [Fact]
    public void A_step_that_leads_to_the_treasure_hunt_still_follows_the_player() =>
        Play(Guide, At("Windwashed", 10) with { Active = ["ShardsToStones1"] }, [], (game, guide) =>
        {
            game.Hunt("Jaws");
            guide.Run(AWhile);
            guide.Follow("ShardsToStones1");
            guide.Run(AWhile);
            Assert.Equal("ShardsToStones1", guide.Nav.OriginQuest?.DBName);
            Assert.Equal("Jaws", guide.Nav.Target!.Scene);
            string before = guide.Answers()["arrow"];

            GameData.PlayerStats!.Level = 35;
            guide.Run(AWhile);
            ShowsTheSameAsANewGuide(guide, "arrow");
            Assert.NotEqual(before, guide.Answers()["arrow"]);

            var step = guide.Nav.OriginStep!;
            game.Loot(step.TargetKey!, step.Quantity ?? 1);
            guide.Run(AWhile);
            Assert.NotEqual(step, guide.Nav.OriginStep);
        });

    // Each has a twin at the same place that waits for a quest, switched off.
    [Theory]
    [InlineData("Lucian Revald")]
    [InlineData("Revan Gavault")]
    public void A_dead_character_is_not_taken_for_its_twin(string name) =>
        Play(
            Guide,
            At("Stowaway", 30) with
            {
                Active = ["Voldance", "ELDRICHCRYSTALINFO", "Wyland's Note"],
            },
            [],
            (game, guide) =>
            {
                var twins = game.Placed.Where(npc => npc.NPCName == name).ToList();
                Assert.Equal(2, twins.Count);
                var visible = Assert.Single(twins, npc => npc.gameObject.activeInHierarchy);
                int alive = Count(guide, name);
                Assert.True(alive > 0);
                bool WaitsForEntry() =>
                    guide.Answers()["markers"].Contains($"ZoneReentry | {name}");

                game.Kill(visible);
                guide.Run(2);
                Assert.True(WaitsForEntry());

                // The body is gone when something else renews the markers.
                visible.rotTimer = 1f;
                guide.Run(3);
                game.Kill(NPCTable.LiveNPCs[0]);
                guide.Run(2);
                Assert.True(WaitsForEntry());

                // The quest brings the other one.
                game.Switch(twins.Find(npc => npc != visible)!.gameObject, true);
                guide.Run(2);
                Assert.False(WaitsForEntry());
                Assert.Equal(alive, Count(guide, name));
            }
        );

    // The player cleared the hunt by following the quest, whose step then led to it.
    [Fact]
    public void A_hunt_that_only_served_the_quest_ends_with_it() =>
        Play(Guide, At("Windwashed", 10) with { Active = ["ShardsToStones1"] }, [], (game, guide) =>
        {
            game.Hunt("Jaws");
            guide.Run(AWhile);
            guide.Follow("ShardsToStones1");
            guide.Run(AWhile);
            Assert.Equal("Jaws", guide.Nav.Target?.Scene);

            game.Finish("ShardsToStones1");
            guide.Run(AWhile);
            Assert.Null(guide.Nav.Target);
        });

    // A new map is the last thing that the player chose.
    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void A_hunt_that_began_later_goes_on_without_the_quest(bool handsIn) =>
        Play(Guide, At("Windwashed", 10) with { Active = ["ShardsToStones1"] }, [], (game, guide) =>
        {
            guide.Follow("ShardsToStones1");
            var step = guide.Nav.OriginStep!;
            game.Hunt("Jaws");
            guide.Run(AWhile);
            Assert.Same(step, guide.Nav.OriginStep);

            if (handsIn)
                game.Finish("ShardsToStones1");
            else
                game.Loot(step.TargetKey!, step.Quantity ?? 1);
            guide.Run(AWhile);
            Assert.Null(guide.Nav.OriginQuest);
            Assert.Equal("Jaws", guide.Nav.Target?.Scene);

            game.Hunt("");
            guide.Run(AWhile);
            Assert.Equal(handsIn ? null : "ShardsToStones1", guide.Nav.OriginQuest?.DBName);
        });

    // The key is in Port Azure, and what it opens lies behind another line.
    [Fact]
    public void A_chosen_zone_line_ends_when_the_target_moves_to_another_zone() =>
        Play(Guide, At("SaltedStrand", 30), [], (game, guide) =>
        {
            guide.Follow("CAPTIVEARTISAN");
            guide.Run(1);
            Assert.Equal("Azure", guide.Nav.Target!.Scene);
            var line = guide.Nav.GetAlternativeZoneLines(game.Scene)[0].line;
            guide.Nav.PinZoneLine(line);
            game.Enter("Azure");
            guide.Run(AWhile);
            game.Loot(guide.Nav.Requirements!.Step.TargetKey!);
            guide.Run(AWhile);

            game.Enter("SaltedStrand");
            guide.Run(AWhile);
            Assert.NotEqual("Azure", guide.Nav.Target!.Scene);
            Assert.NotEqual(line.X, guide.Nav.ZoneLineWaypoint!.Position.x);
        });

    // Her object has a comma in its name, which the key of the export has lost.
    [Fact]
    public void Astra_is_found_and_marked_while_she_lives() =>
        Play(Guide, At("Soluna", 35, "RavalWish"), ["RavalWish"], (game, guide) =>
        {
            const string Name = "Astra, Rogue of the Stars";
            const string Fight = "Defeat all 9 Stardust first";
            game.Accept("RavalWish");
            var quest = Guide.GetByDBName("RavalWish")!;
            var step = quest.Steps!.Find(step => step.TargetKey == "item:gen - heart of astra")!;
            guide.Nav.NavigateTo(step, quest, game.Scene);
            guide.Run(AWhile);
            Assert.Contains(Fight, guide.Answers()["arrow"]);

            var astra = game.Appear("character:astral_ guardian of stars");
            Assert.Equal("Astral, Guardian of Stars", NpcOrigins.PrefabName(astra));
            game.StandAt(Vector3.zero);
            astra.transform.position = new Vector3(3f, 0f, 4f);
            guide.Run(AWhile);
            Assert.Equal(5f, guide.Nav.Distance, 0.1f);
            Assert.Equal(1, Count(guide, Name));
            Assert.DoesNotContain(Fight, guide.Answers()["arrow"]);
            Assert.DoesNotContain(Fight, guide.Answers()["row of RavalWish"]);

            // Her body has the heart, so there is still nobody to fight for.
            game.Kill(astra, step.TargetKey!);
            guide.Run(AWhile);
            Assert.Equal(5f, guide.Nav.Distance, 0.1f);
            Assert.DoesNotContain(Fight, guide.Answers()["arrow"]);
            Assert.DoesNotContain(Fight, guide.Answers()["row of RavalWish"]);
            guide.Follow("BearMeat");
            guide.Run(AWhile);
            Assert.DoesNotContain(Fight, guide.Answers()["row of RavalWish"]);

            // After another visit, the body is a chest.
            game.Enter("Stowaway");
            game.Enter("Soluna");
            guide.Nav.NavigateTo(step, quest, game.Scene);
            guide.Run(AWhile);
            Assert.DoesNotContain(Fight, guide.Answers()["arrow"]);

            // Without it, she comes back only after another fight.
            foreach (var chest in UnityEngine.Object.FindObjectsOfType<RotChest>())
                chest.rotTimer = 1f;
            guide.Run(AWhile);
            Assert.Contains(Fight, guide.Answers()["arrow"]);
        });

    // They come and go all the time, and the guide never shows one.
    [Fact]
    public void A_SimPlayer_causes_no_work_and_is_never_taken_for_a_character() =>
        Play(Guide, At("Azure", 10), [], (game, guide) =>
        {
            var placed = Guide.CharacterSpawns.First(known =>
                known.Value.Exists(spawn => spawn is { Scene: "Azure", IsDirectlyPlaced: true })
            );
            Assert.True(CharacterStableKey.TryParsePlaced(placed.Key, out var key));
            foreach (var npc in game.Placed.ToList())
                game.Vanish(npc);
            guide.Run(2);
            int rebuilds = guide.Markers.Rebuilds;
            var entities = new EntityRegistry();
            NpcStartPatch.Entities = DeathPatch.Registry = entities;

            var sim = game.ArriveSimPlayer(key.ObjectName, new Vector3(key.X, key.Y, key.Z));
            guide.Run(2);
            Assert.Equal(0, entities.CountAlive(placed.Key));
            game.Kill(sim);
            guide.Run(2);
            Assert.Equal(rebuilds, guide.Markers.Rebuilds);
        });

    // The zone line that the player picks on the page is a choice like the source.
    [Fact]
    public void A_chosen_zone_line_survives_a_treasure_hunt()
    {
        var lines = Guide
            .ZoneLines.Where(line => line.Condition == null)
            .GroupBy(line => (line.Scene, line.DestinationZoneKey))
            .First(lines => lines.Count() > 1)
            .ToList();
        Play(Guide, At(lines[0].Scene, 10), [], (game, guide) =>
        {
            var line = Guide
                .All.Where(quest => quest.HasSteps)
                .Select(quest =>
                {
                    if (StepProgress.GetCurrentStep(quest, guide.State, Guide) is null)
                        return null;
                    guide.Follow(quest.DBName);
                    guide.Run(1);
                    return guide
                        .Nav.GetAlternativeZoneLines(game.Scene)
                        .Where(other => !other.isActive && lines.Contains(other.line))
                        .Select(other => other.line)
                        .FirstOrDefault();
                })
                .First(line => line != null);
            guide.Nav.PinZoneLine(line!);
            Assert.Equal(
                (
                    new Vector3(line!.X, line.Y, line.Z)
                    - GameData.PlayerControl!.transform.position
                ).magnitude,
                guide.Nav.Distance,
                0.1f
            );
            guide.Run(AWhile);
            string chosen = guide.Answers()["arrow"];
            Assert.Equal(line!.X, guide.Nav.ZoneLineWaypoint!.Position.x);

            game.Hunt("Brake");
            guide.Run(AWhile);
            game.Hunt("");
            guide.Run(AWhile);
            Assert.Equal(chosen, guide.Answers()["arrow"]);
        });
    }

    [Fact]
    public void A_quest_that_the_game_adds_appears_in_the_list()
    {
        var data = TestData.Build(Quest("KNOWN"));
        Play(data, At("Vault", 1), [], (_, guide) =>
        {
            var list = new QuestList(
                data,
                guide.State,
                new FilterState { FilterMode = QuestFilterMode.All }
            );
            Assert.Single(list.Current());
            GameData.QuestDB = new QuestDB
            {
                QuestDatabase = [new Quest { DBName = "NEW", QuestName = "New" }],
            };
            guide.Run(1);
            GameData.QuestDB = null;

            Assert.Contains("NEW", list.Current().Select(quest => quest.DBName));
        });
    }

    // Nothing in today's data shows this, but the start of a quest can rest on the
    // planning table, keys or routes.
    [Fact]
    public void Needed_loot_follows_a_start_that_opens_with_the_planning_table()
    {
        var quest = Quest("LOOT");
        quest.Acquisition =
        [
            new AcquisitionSource
            {
                Method = "dialog",
                SourceType = "character",
                SourceStableKey = "character:giver",
                SourceName = "Giver",
                Condition = 0,
            },
        ];
        quest.Steps =
        [
            new QuestStep
            {
                Order = 1,
                Action = "talk",
                TargetType = "character",
                TargetKey = "character:giver",
                TargetName = "Giver",
                Description = "Talk to Giver.",
            },
            Collect(2, 1, Pickup(10)),
        ];
        var data = Vault(
            quest,
            new GateAtom
            {
                Kind = GateAtomKind.PlanningSlotItem,
                Slot = "Rune1",
                Ref = "item:rune",
                Instruction = "Put the Rune into the first slot.",
            }
        );
        Play(data, At("Vault", 1, "LOOT"), [], (game, guide) =>
        {
            Assert.Contains("Relic", guide.Answers()["needed loot"]);
            game.Furnish("Rune1", "item:rune");
            guide.Run(AWhile);

            Assert.DoesNotContain("Relic", guide.Answers()["needed loot"]);
        });
    }

    // No step of today's data wants more than one of an item that lies on the ground.
    [Fact]
    public void The_arrow_leaves_a_pickup_that_was_taken()
    {
        var quest = Quest("PICKUP");
        quest.Steps = [Collect(1, 2, Pickup(10), Pickup(50))];
        var data = Vault(quest);
        Play(data, At("Vault", 1), [], (game, guide) =>
        {
            game.Chest.ActualDrops.Clear();
            guide.Follow("PICKUP");
            guide.Run(AWhile);
            Assert.Equal(10f, guide.Nav.Target!.Position.x);
            UnityEngine.Object.Destroy(
                UnityEngine
                    .Object.FindObjectsOfType<ItemBag>()
                    .First(bag => bag.transform.position.x == 10f)
            );
            game.Loot("item:relic");
            guide.Run(AWhile);

            Assert.Equal(50f, guide.Nav.Target!.Position.x);
        });
    }

    private static QuestEntry Quest(string name) =>
        new()
        {
            StableKey = "quest:" + name,
            DBName = name,
            DisplayName = name,
            Steps = [],
        };

    private static QuestStep Collect(int order, int quantity, params ItemSource[] sources) =>
        new()
        {
            Order = order,
            Action = "collect",
            TargetType = "item",
            TargetKey = "item:relic",
            TargetName = "Relic",
            Quantity = quantity,
            Description = "Collect Relic.",
            Sources = [.. sources],
        };

    private static ItemSource Pickup(int x) =>
        new()
        {
            Type = "pickup",
            SourceKey = $"itembag:Vault:{x}:0:0",
            Scene = "Vault",
        };

    /// <summary>A guide with one zone, whose chest holds the quest's item.</summary>
    private static GuideData Vault(QuestEntry quest, params GateAtom[] condition) =>
        GuideData.FromWrapper(
            new GuideWrapper
            {
                Version = GuideData.SchemaVersion,
                Encounters = TestData.EmptyEncounters(),
                Quests = [quest],
                Conditions =
                [
                    [
                        [.. condition],
                    ],
                ],
                GateItems = condition.ToDictionary(
                    atom => atom.Ref,
                    _ => new GateItem { Name = "Rune" }
                ),
                ZoneLookup = new()
                {
                    ["Vault"] = new ZoneInfo { StableKey = "zone:vault", DisplayName = "Vault" },
                },
            }
        );
}
