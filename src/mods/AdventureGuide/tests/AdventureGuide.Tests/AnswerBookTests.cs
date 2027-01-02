using AdventureGuide.Config;
using AdventureGuide.Data;

namespace AdventureGuide.Tests;

/// <summary>Only compare-answers.sh builds and runs this, and reads the files afterwards. See the project file.</summary>
[Collection("Game state")]
public sealed class AnswerBookTests
{
    private const string Folder = "ADVENTURE_GUIDE_ANSWERS";

    /// <summary>Which share of the work this run does, such as 0/4. "states" comes before all shares.</summary>
    private const string Part = "ADVENTURE_GUIDE_ANSWERS_PART";

    [Fact]
    public void Write_every_answer()
    {
        string folder = Environment.GetEnvironmentVariable(Folder)!;
        string part = Environment.GetEnvironmentVariable(Part)!;
        var data = GuideData.Load(NullModLogger.Instance);
        if (part == "states")
        {
            Assert.True(new AnswerBook(data, folder, (0, 1)).WriteStates() > 0);
            return;
        }
        var numbers = part.Split('/').Select(int.Parse).ToList();
        var book = new AnswerBook(data, folder, (numbers[0], numbers[1]));
        int plans = book.WritePlans();
        int screens = book.WriteScreens();
        File.WriteAllText(
            Path.Combine(folder, $"counts.{numbers[0]}.txt"),
            $"{plans} plans, {screens} answers on screens\n"
        );
    }
}
