using System.Reflection;
using AdventureGuide.Data;

namespace AdventureGuide.Tests;

/// <summary>
/// A search looks at one place for all that differ only in where they are. A property
/// that neither the comparison nor the lists here know fails these tests. Whoever adds
/// one has to decide whether a search can tell two places apart by it.
/// </summary>
public sealed class KindsOfPlacesTests
{
    [Fact]
    public void Places_differ_in_kind_by_everything_but_their_name_and_position()
    {
        static SourceLocation Place() => new() { Spawn = new Data.SpawnPoint() };
        Check(
            Place,
            (one, two) => one.IsAlike(two),
            nameof(SourceLocation.PlaceKey),
            nameof(SourceLocation.MarkerStableKey),
            nameof(SourceLocation.X),
            nameof(SourceLocation.Y),
            nameof(SourceLocation.Z),
            // Which place another one was copied from says nothing about the way there.
            nameof(SourceLocation.SourceCopyStableKey),
            // Made from the conditions, which are compared.
            nameof(SourceLocation.AvailabilityGates)
        );
        var without = Place();
        without.Spawn = null;
        Assert.False(Place().IsAlike(without));
        Assert.False(without.IsAlike(Place()));
    }

    [Fact]
    public void So_do_spawn_points() =>
        Check(
            () => new Data.SpawnPoint(),
            (one, two) => one.IsAlike(two),
            nameof(Data.SpawnPoint.StableKey),
            nameof(Data.SpawnPoint.X),
            nameof(Data.SpawnPoint.Y),
            nameof(Data.SpawnPoint.Z)
        );

    [Fact]
    public void Conditions_differ_by_everything_but_the_place_that_asks() =>
        Check(
            () => new SourceCondition(),
            (one, two) => one.IsAlike(two),
            nameof(SourceCondition.GateKey),
            // Made from the reference, which is compared.
            nameof(SourceCondition.QuestDBName),
            nameof(SourceCondition.GameId),
            nameof(SourceCondition.GuidanceAtom)
        );

    private static void Check<T>(Func<T> make, Func<T, T, bool> isAlike, params string[] ignored)
    {
        Assert.True(isAlike(make(), make()));
        foreach (
            var property in typeof(T)
                .GetProperties(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic)
                .Where(property => property.CanWrite)
        )
        {
            var (one, two) = (make(), make());
            property.SetValue(
                two,
                property.GetValue(two) is bool flag ? !flag : Another(property.PropertyType)
            );
            Assert.True(
                isAlike(one, two) == ignored.Contains(property.Name)
                    && isAlike(two, one) == ignored.Contains(property.Name),
                $"Does {typeof(T).Name}.{property.Name} make another kind of place?"
            );
        }
    }

    /// <summary>A value that no new object has.</summary>
    private static object Another(Type type)
    {
        type = Nullable.GetUnderlyingType(type) ?? type;
        return type == typeof(string) ? "other"
            : type == typeof(int) ? 7
            : type == typeof(float) ? 7f
            : type == typeof(double) ? 7.0
            : type == typeof(List<string>) ? new List<string> { "other" }
            : type == typeof(List<int>) ? new List<int> { 7 }
            : type == typeof(List<SourceCondition>)
                ? new List<SourceCondition> { new() { Predicate = "other" } }
            : type == typeof(List<ActivationReference>) ? new List<ActivationReference> { new() }
            : type == typeof(Data.SpawnPoint) ? new Data.SpawnPoint { Condition = 7 }
            : type == typeof(SourceGate[]) ? new SourceGate[1]
            : type == typeof(GateAtom) ? (object)new GateAtom()
            : throw new NotSupportedException($"Add a value of {type}.");
    }
}
