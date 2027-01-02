using AdventureGuide.Config;
using AdventureGuide.Data;

namespace AdventureGuide.Tests;

/// <summary>Runs only for compare-answers.sh, which reads the files afterwards.</summary>
[Collection("Game state")]
public sealed class AnswerBookTests
{
    private const string Folder = "ADVENTURE_GUIDE_ANSWERS";

    /// <summary>Which share of the work this run does, such as 0/4. "states" comes before all shares.</summary>
    private const string Part = "ADVENTURE_GUIDE_ANSWERS_PART";

    [Fact]
    public void Write_every_answer()
    {
        string? folder = Environment.GetEnvironmentVariable(Folder);
        Assert.SkipWhen(folder == null, "compare-answers.sh runs this.");
        string part = Environment.GetEnvironmentVariable(Part)!;
        var data = GuideData.Load(NullModLogger.Instance);
        if (part == "states")
        {
            Assert.True(new AnswerBook(data, folder!, (0, 1)).WriteStates() > 0);
            return;
        }
        var numbers = part.Split('/').Select(int.Parse).ToList();
        var book = new AnswerBook(data, folder!, (numbers[0], numbers[1]));
        int plans = book.WritePlans();
        int screens = book.WriteScreens();
        File.WriteAllText(
            Path.Combine(folder!, $"counts.{numbers[0]}.txt"),
            $"{plans} plans, {screens} answers on screens\n"
        );
    }
}
