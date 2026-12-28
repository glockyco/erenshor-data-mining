using MapTileCapture.Protocol;
using Newtonsoft.Json;
using Xunit;

namespace MapTileCapture.Tests.Protocol;

public sealed class CaptureStageTests
{
    private static string? Problem(
        string steps,
        string character = """{"name":"Newcomer","class":"Arcanist"}"""
    ) =>
        JsonConvert
            .DeserializeObject<CaptureStageRequest>(
                $$"""{"character":{{character}},"steps":[{{steps}}]}"""
            )!
            .Problem();

    [Fact]
    public void A_guide_scene_is_accepted() =>
        Assert.Null(
            Problem(
                """
                {"do":"light","hour":11},
                {"do":"stand","who":"Customs Guard","turn":25},
                {"do":"greet","who":"Customs Guard"},
                {"do":"picture","outputPath":"Z:\\a.png","camera":{"forward":-3,"up":2},
                 "windows":[{"name":"conversation","at":[0.1,0.1]}],"names":["Customs Guard"],
                 "locate":["window:conversation","person:Customs Guard","player"]}
                """
            )
        );

    [Theory]
    [InlineData("""{"do":"teleport"}""", "Step 1: unknown step teleport.")]
    [InlineData("""{"do":"wait"},{"do":"greet"}""", "Step 2: greet names a person.")]
    [InlineData("""{"do":"give","who":"Controller Wendyl"}""", "Step 1: give names an item.")]
    [InlineData("""{"do":"portals"}""", "Step 1: portals names 1 to 4 runes of the planes.")]
    [InlineData("""{"do":"stand"}""", "Step 1: stand needs three coordinates.")]
    [InlineData("""{"do":"fish"}""", "Step 1: fish needs three coordinates.")]
    [InlineData(
        """{"do":"picture","outputPath":"a.jpg"}""",
        "Step 1: a picture needs a .png path."
    )]
    [InlineData(
        """{"do":"picture","outputPath":"a.png","windows":[{"name":"bank"}]}""",
        "Step 1: Unknown window bank."
    )]
    [InlineData(
        """{"do":"picture","outputPath":"a.png","locate":["button:"]}""",
        "Step 1: cannot locate button:."
    )]
    [InlineData(
        """{"do":"picture","outputPath":"a.png"},{"do":"picture","outputPath":"A.png"}""",
        "Step 2: two pictures share the path A.png."
    )]
    public void A_mistake_names_its_step(string steps, string expected) =>
        Assert.Equal(expected, Problem(steps));

    [Theory]
    [InlineData("""{"name":"New comer","class":"Arcanist"}""")]
    [InlineData("""{"name":"Newcomer","class":"Duelist"}""")]
    [InlineData("""{"name":"Newcomer","class":"Arcanist","start":"Port Azure"}""")]
    public void A_character_the_game_cannot_create_is_refused(string character) =>
        Assert.NotNull(Problem("""{"do":"wait"}""", character));
}
