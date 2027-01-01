using Xunit.Sdk;

namespace AdventureGuide.Tests;

/// <summary>
/// A mistake of the mod that has a test and no correction yet. The test passes
/// only while the mistake is there, so that the correction has to take the mark off.
/// </summary>
internal static class KnownMistake
{
    /// <summary>"because" is a part of the message with which the test has to fail.</summary>
    public static void Shows(string because, Action test)
    {
        string? message = null;
        try
        {
            test();
        }
        catch (XunitException failure)
        {
            message = failure.Message;
        }
        Assert.True(message != null, "This is right now. Take the mark off.");
        Assert.Contains(because, message);
    }
}
