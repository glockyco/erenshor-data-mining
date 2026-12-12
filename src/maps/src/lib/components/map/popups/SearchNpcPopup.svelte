<script lang="ts">
    import { SvelteMap } from 'svelte/reactivity';
    import type { WorldNpc } from '#lib/types/world-map.ts';
    import { formatSpawnLevels, isFurnishingSpawn } from '#lib/map-markers.ts';
    import WikiLink from '#lib/components/map/WikiLink.svelte';
    import CharacterPortrait from '#lib/components/map/CharacterPortrait.svelte';
    import Crosshair from '@lucide/svelte/icons/crosshair';

    interface Props {
        name: string;
        markers: WorldNpc[];
        onHoverSpawn: (stableKey: string | null) => void;
        onFocusSpawn: (stableKey: string) => void;
        onFocusAll: () => void;
    }

    let { name, markers, onHoverSpawn, onFocusSpawn, onFocusAll }: Props = $props();
    const portraitHashes = $derived(
        [
            ...new Set(
                markers.flatMap((marker) =>
                    marker.characters.filter((c) => c.name === name).map((c) => c.portraitHash)
                )
            )
        ].filter((hash): hash is string => hash !== null)
    );

    // Overall level (across all characters on all matching markers)
    const levelRange = $derived(formatSpawnLevels(markers.flatMap((m) => m.characters)));

    // Whether level varies across locations (show per-row if so)
    const levelVaries = $derived(
        new Set(markers.map((m) => formatSpawnLevels(m.characters))).size > 1
    );

    function getSpawnSource(marker: WorldNpc): string | null {
        return marker.characters.find((c) => c.name === name)?.sourceScript ?? null;
    }

    function getSpawnChance(marker: WorldNpc): number | null {
        return marker.characters.find((c) => c.name === name)?.spawnChance ?? null;
    }

    function getFurniture(marker: WorldNpc): string | null {
        return marker.characters.find((c) => c.name === name)?.furniture?.name ?? null;
    }

    // Group markers by zone, sorted by spawn count descending, then by spawn
    // chance descending within each zone
    const groupedByZone = $derived.by(() => {
        const groups = new SvelteMap<string, WorldNpc[]>();
        for (const marker of markers) {
            const existing = groups.get(marker.zone);
            if (existing) {
                existing.push(marker);
            } else {
                groups.set(marker.zone, [marker]);
            }
        }
        return [...groups.entries()]
            .sort((a, b) => b[1].length - a[1].length)
            .map(
                ([zone, zoneMarkers]) =>
                    [
                        zone,
                        [...zoneMarkers].sort(
                            (a, b) => (getSpawnChance(b) ?? 0) - (getSpawnChance(a) ?? 0)
                        )
                    ] as [string, WorldNpc[]]
            );
    });

    function formatRespawnTime(seconds: number | null, dynamic: boolean): string {
        if (dynamic) return 'event-triggered';
        if (seconds === null || seconds === 0) return 'zone re-entry';
        const minutes = Math.round(seconds / 60);
        if (minutes < 1) return `~${Math.round(seconds)}s`;
        if (minutes === 1) return '~1 min';
        return `~${minutes} min`;
    }

    const wikiPageName = $derived.by(() => {
        for (const marker of markers) {
            const match = marker.characters.find((c) => c.name === name && c.wikiPageName);
            if (match?.wikiPageName) return match.wikiPageName;
        }
        return null;
    });
</script>

<div class="space-y-4">
    {#if portraitHashes.length > 0}
        <div class="flex flex-wrap items-center justify-center gap-2">
            {#each portraitHashes as hash (hash)}
                <CharacterPortrait {hash} />
            {/each}
        </div>
    {/if}
    <!-- Summary -->
    <div class="flex items-center justify-between">
        <div class="text-sm text-zinc-300">{levelRange}</div>
        <WikiLink pageName={wikiPageName} />
    </div>

    <!-- Focus all button -->
    {#if markers.length > 1}
        <button
            type="button"
            onclick={() => onFocusAll()}
            class="flex w-full items-center justify-center gap-2 rounded-md
			       bg-zinc-700/50 px-3 py-2 text-xs text-zinc-300
			       hover:bg-zinc-700 hover:text-white transition-colors"
        >
            <Crosshair class="h-3.5 w-3.5" />
            <span>Show all {markers.length} locations</span>
        </button>
    {/if}

    <!-- NPCs grouped by zone -->
    <div class="space-y-3">
        {#each groupedByZone as [zone, zoneMarkers] (zone)}
            <div class="border-t border-zinc-700 pt-2">
                <div class="flex items-center justify-between mb-1.5">
                    <div class="text-xs font-medium text-zinc-300">{zoneMarkers[0].zoneName}</div>
                    <div class="text-xs text-zinc-500">
                        {zoneMarkers.length} location{zoneMarkers.length !== 1 ? 's' : ''}
                    </div>
                </div>
                <div class="space-y-1">
                    {#each zoneMarkers as marker (marker.stableKey)}
                        <button
                            type="button"
                            class="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left
							       text-xs text-zinc-400 hover:bg-zinc-700/50 hover:text-zinc-200
							       transition-colors group"
                            onmouseenter={() => onHoverSpawn(marker.stableKey)}
                            onmouseleave={() => onHoverSpawn(null)}
                            onclick={() => onFocusSpawn(marker.stableKey)}
                        >
                            <div class="min-w-0 flex-1">
                                <div class="flex flex-wrap items-center gap-x-1 text-zinc-500">
                                    {#if levelVaries}
                                        <span class="text-zinc-300">
                                            {formatSpawnLevels(marker.characters)}
                                        </span>
                                        <span>·</span>
                                    {/if}
                                    {#if getSpawnSource(marker)}
                                        <span class="text-zinc-300">Event spawn</span>
                                        <span>·</span>
                                    {/if}
                                    {#if getFurniture(marker)}
                                        <span class="text-zinc-300">{getFurniture(marker)}</span>
                                        <span>·</span>
                                    {/if}
                                    <span>
                                        {formatRespawnTime(
                                            marker.spawnDelay,
                                            !!getSpawnSource(marker)
                                        )} respawn
                                    </span>
                                    {#if marker.isNightSpawn}
                                        <span
                                            class="rounded px-1 py-0.5 text-[10px]
										       bg-indigo-900/50 text-indigo-300"
                                        >
                                            Night
                                        </span>
                                    {/if}
                                    {#if !marker.isEnabled && !isFurnishingSpawn(marker.characters)}
                                        <span
                                            class="rounded px-1 py-0.5 text-[10px]
										       bg-amber-900/50 text-amber-300"
                                        >
                                            Disabled
                                        </span>
                                    {/if}
                                </div>
                            </div>
                            <Crosshair
                                class="h-3.5 w-3.5 shrink-0 text-zinc-600 group-hover:text-zinc-400"
                            />
                        </button>
                    {/each}
                </div>
            </div>
        {/each}
    </div>
</div>
