using AdventureGuide.Config;

namespace AdventureGuide.Tests;

internal sealed class CountingLogger : IModLogger
{
    public int Warnings { get; private set; }
    public int Errors { get; private set; }

    public void LogDebug(string message) { }

    public void LogInfo(string message) { }

    public void LogWarning(string message) => Warnings++;

    public void LogError(string message) => Errors++;

    public void LogError(string message, Exception exception) => Errors++;
}
