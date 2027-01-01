using AdventureGuide.Config;
using AdventureGuide.Data;
using AdventureGuide.State;
using BepInEx.Configuration;

namespace AdventureGuide.Tests;

public sealed class SavedStepTests
{
    private static readonly GuideData Guide = GuideData.Load(NullModLogger.Instance);

    /// <summary>Version 2026.1231.1 wrote the file with its own config code, one quest for each slot.</summary>
    [Theory]
    [InlineData(0, "WheresWyland", "read item:gen - a torn note", 2)]
    [InlineData(1, "StowawayRitualComplete", "collect item:gen - demented brain", 2)]
    [InlineData(2, "SEPULCHER3", "collect item:gen - memory of elwio", 3)]
    // The step to collect the Box of Portals is gone.
    [InlineData(3, "CLAIMRELIQUARY", null, null)]
    [InlineData(
        5,
        "ArenaToken",
        "turn_in character:master of arms:planeofvitheo:463.87:25.16:417.06",
        2
    )]
    [InlineData(6, "", null, null)]
    public void A_step_picked_in_the_last_release_is_found_again(
        int slot,
        string questKey,
        string? identity,
        int? order
    )
    {
        string copy = Path.GetTempFileName();
        File.Copy(
            Path.Combine(AppContext.BaseDirectory, "saved-by-2026.1231.1.cfg"),
            copy,
            overwrite: true
        );
        try
        {
            using var config = new GuideConfig(
                new BepInExConfigBackend(new ConfigFile(copy, saveOnInit: false))
            );
            config.PrepareCharacter(slot, "Tester" + slot);
            Assert.Equal(
                questKey,
                config.BindPerCharacter(slot, CharacterSlotState.NavQuest).Value
            );
            var quest = Guide.GetByDBName(questKey);
            var step =
                quest == null
                    ? null
                    : StepProgress.FindSaved(
                        quest,
                        config.BindPerCharacter(slot, CharacterSlotState.NavStep).Value,
                        config.BindPerCharacter(slot, CharacterSlotState.NavTarget).Value
                    );
            Assert.Equal(order, step?.Order);
            Assert.Equal(identity, step == null ? null : StepProgress.Identity(step));
        }
        finally
        {
            File.Delete(copy);
        }
    }

    [Fact]
    public void A_saved_step_is_found_by_what_it_does_wherever_it_moved()
    {
        static QuestStep Step(int order, string target) =>
            new()
            {
                Order = order,
                Action = "collect",
                TargetKey = target,
            };
        var quest = new QuestEntry
        {
            DBName = "MOVED",
            Steps = [Step(1, "item:new"), Step(2, "item:a"), Step(3, "item:b"), Step(4, "item:a")],
        };

        Assert.Equal(2, StepProgress.FindSaved(quest, 1, "collect item:a")!.Order);
        Assert.Equal(4, StepProgress.FindSaved(quest, 4, "collect item:a")!.Order);
        Assert.Null(StepProgress.FindSaved(quest, 2, "collect item:gone"));
        Assert.Null(StepProgress.FindSaved(quest, 0, ""));
        // The old release saved no target, and this quest's steps haven't moved since.
        Assert.Equal(3, StepProgress.FindSaved(quest, 3, "")!.Order);
    }
}
