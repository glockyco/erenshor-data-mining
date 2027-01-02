using AdventureGuide.Core;
using AdventureGuide.Data;
using AdventureGuide.State;
using UnityEngine;

namespace AdventureGuide.Navigation;

/// <summary>
/// Scans the scene for loot containers (dead NPC corpses and RotChest objects)
/// that hold items needed by active quests. Both WorldMarkerSystem (global
/// markers for all quests) and NavigationController (per-quest nav priority)
/// query this shared component.
///
/// Dead NPC bodies are found via CorpseDataManager.AllCorpseData — entries
/// with non-null MyNPC are fresh kills whose bodies are still in the scene.
/// RotChests are rescanned after CorpseDataManager.SpawnAllCorpses and pruned
/// per-frame as they rot away.
/// </summary>
public sealed class LootScanner
{
    /// <summary>A loot container in the scene with quest-relevant items.</summary>
    public sealed class LootContainer
    {
        /// <summary>The body or the chest.</summary>
        public readonly Component Source;
        public readonly string DisplayName;

        /// <summary>
        /// The needed items in it, with how many of each a quest needs, and how many
        /// of those the player has.
        /// </summary>
        public readonly Dictionary<string, (int Have, int Need)> Items;

        public LootContainer(
            Component source,
            string displayName,
            Dictionary<string, (int Have, int Need)> items
        )
        {
            Source = source;
            DisplayName = displayName;
            Items = items;
        }

        public Vector3 Position => Source.transform.position;

        internal bool IsSame(LootContainer other)
        {
            if (!ReferenceEquals(Source, other.Source) || Items.Count != other.Items.Count)
                return false;
            foreach (var (name, progress) in Items)
                if (!other.Items.TryGetValue(name, out var known) || known != progress)
                    return false;
            return true;
        }
    }

    private readonly LootNeeds _needs = new();
    private List<LootContainer> _containers = new();
    private List<LootContainer> _found = new();
    private bool _dirty = true;
    private int _stateVersion = -1;

    // RotChests cached after restoration — pruned when destroyed.
    private readonly List<RotChest> _rotChests = new();

    /// <summary>All containers with quest-relevant loot in the current scene.</summary>
    public IReadOnlyList<LootContainer> Containers => _containers;

    /// <summary>
    /// Changes when <see cref="Containers"/> does. Each time costs a rebuild of all
    /// markers, so a search that finds the same again doesn't count.
    /// </summary>
    public int Version { get; private set; }

    /// <summary>
    /// A creature died or appeared, or a loot window returned what is left. Nothing
    /// else changes what corpses and chests hold.
    /// </summary>
    public void MarkDirty() => _dirty = true;

    /// <summary>
    /// Call each frame before marker/nav queries. Prunes destroyed containers
    /// and searches again when something has changed.
    /// </summary>
    public void Update(
        GuideData data,
        QuestStateTracker state,
        string? navigated,
        IReadOnlyList<string> tracked
    )
    {
        // What is needed rests on the current step of each quest, and that on
        // everything that the state covers.
        if (_needs.Follow(navigated, tracked) | state.Version != _stateVersion)
        {
            _stateVersion = state.Version;
            _dirty = true;
            _needs.Fill(data, state);
        }
        if (PruneDestroyed())
            Version++;
        if (!_dirty)
            return;
        _dirty = false;
        Search();
        if (!IsSame(_found, _containers))
            Version++;
        (_containers, _found) = (_found, _containers);
    }

    private static bool IsSame(List<LootContainer> left, List<LootContainer> right)
    {
        if (left.Count != right.Count)
            return false;
        for (int i = 0; i < left.Count; i++)
            if (!left[i].IsSame(right[i]))
                return false;
        return true;
    }

    /// <summary>
    /// Reset on scene load and rescan after CorpseDataManager.SpawnAllCorpses.
    /// Clearing first makes repeated scans safe, including hot reload.
    /// </summary>
    public void OnSceneLoaded()
    {
        _rotChests.Clear();
        _rotChests.AddRange(UnityEngine.Object.FindObjectsOfType<RotChest>());
        _dirty = true;
    }

    /// <summary>Whether a body or a chest holds the item, and a quest needs it.</summary>
    public bool Holds(string itemName)
    {
        foreach (var container in _containers)
            if (container.Items.ContainsKey(itemName))
                return true;
        return false;
    }

    /// <summary>
    /// Find the closest container that has any item from the given set.
    /// Used by NavigationController for per-quest nav priority.
    /// </summary>
    public LootContainer? FindClosestWithAnyItem(HashSet<string> items, Vector3 playerPos)
    {
        if (items.Count == 0)
            return null;

        LootContainer? best = null;
        float bestDist = float.MaxValue;

        foreach (var c in _containers)
        {
            // A click on [NAV] comes when this frame's destroyed objects are gone already.
            if (c.Source == null)
                continue;
            bool hasMatch = false;
            foreach (string item in c.Items.Keys)
            {
                if (items.Contains(item))
                {
                    hasMatch = true;
                    break;
                }
            }
            if (!hasMatch)
                continue;

            float dist = Vector3.Distance(playerPos, c.Position);
            if (dist < bestDist)
            {
                bestDist = dist;
                best = c;
            }
        }

        return best;
    }

    // ── Search ───────────────────────────────────────────────────────

    private void Search()
    {
        _found.Clear();
        if (_needs.Count == 0)
            return;

        // Dead NPCs via CorpseDataManager
        // AllCorpseData entries with non-null MyNPC are fresh kills in the
        // current scene — the NPC body is still present with its LootTable.
        // One that can't be read is passed over until the next search.
        foreach (var corpse in CorpseDataManager.AllCorpseData)
            FailureGuard.Run("Reading a body", (this, corpse), body => body.Item1.Add(body.corpse));

        // RotChests cached at scene load
        foreach (var chest in _rotChests)
            FailureGuard.Run("Reading a chest", (this, chest), box => box.Item1.Add(box.chest));
    }

    private void Add(CorpseData corpse)
    {
        if (corpse.MyNPC != null)
            Add(corpse.MyNPC, corpse.MyNPC.NPCName);
    }

    private void Add(RotChest chest)
    {
        if (chest != null)
            Add(chest, "Loot Chest");
    }

    private void Add(Component source, string name)
    {
        var loot = source.GetComponent<LootTable>();
        if (loot != null && FindNeededItems(loot) is { } items)
            _found.Add(new LootContainer(source, name, items));
    }

    private Dictionary<string, (int Have, int Need)>? FindNeededItems(LootTable loot)
    {
        Dictionary<string, (int Have, int Need)>? result = null;
        foreach (var item in loot.ActualDrops)
        {
            if (
                item != null
                && !string.IsNullOrEmpty(item.ItemName)
                && _needs.Contains(item.ItemName)
            )
            {
                result ??= new(StringComparer.OrdinalIgnoreCase);
                result[item.ItemName] = _needs.ProgressOf(item.ItemName);
            }
        }
        return result;
    }

    // ── Per-frame pruning ────────────────────────────────────────────

    /// <summary>
    /// Remove containers whose source was destroyed (Unity fake-null) and
    /// prune cached RotChests that have been destroyed. Returns true if
    /// anything was removed.
    /// </summary>
    private bool PruneDestroyed()
    {
        bool removed = false;

        for (int i = _containers.Count - 1; i >= 0; i--)
        {
            if (_containers[i].Source == null)
            {
                _containers.RemoveAt(i);
                removed = true;
            }
        }

        for (int i = _rotChests.Count - 1; i >= 0; i--)
        {
            if (_rotChests[i] == null)
                _rotChests.RemoveAt(i);
        }

        return removed;
    }
}
