/**
 * Search system types.
 *
 * Extensible via SearchProvider interface — each searchable entity type
 * implements a provider that builds index entries and resolves highlights.
 */

import type { EnemyTier } from '#lib/map-markers.ts';
import type { ZoneWorldPosition } from '#lib/types/world-map.ts';

// =============================================================================
// Search Results (discriminated union — one variant per searchable type)
// =============================================================================

export type EnemySearchResult = {
    type: 'enemy';
    name: string;
    encounterTier: EnemyTier;
    spawnCount: number;
    zoneCount: number;
    locationKind?: 'dig-site';
};

export type NpcSearchResult = {
    type: 'npc';
    name: string;
    isVendor: boolean;
    spawnCount: number;
    zoneCount: number;
};

export type ZoneSearchResult = {
    type: 'zone';
    key: string;
    name: string;
};

export type ItemSourceCounts = {
    droppers: number;
    vendors: number;
    auctionHouses: number;
    miningNodes: number;
    fishingSpots: number;
    anyWater: number;
    itemBags: number;
    /** Special world drop rolls, which have no map location */
    worldDrops: number;
    givers: number;
    quests: number;
    recipes: number;
    itemUses: number;
    startingClasses: number;
};

export type ItemSearchResult = {
    type: 'item';
    itemStableKey: string;
    itemName: string;
    iconHash: string | null;
    wikiPageName: string | null;
    sourceCounts: ItemSourceCounts;
    zoneCount: number; // unique zones containing any source location
    hasKnownSource: boolean;
};

export type SearchResult =
    EnemySearchResult | NpcSearchResult | ZoneSearchResult | ItemSearchResult;

// =============================================================================
// Index Entry (flat, for matching)
// =============================================================================

export interface IndexEntry {
    /** Lowercased text to match against; punctuation is normalized at query time. */
    searchText: string;
    /** The full result returned on match */
    result: SearchResult;
}

/** A search match with optional character range for highlighting. */
export type SearchMatch = {
    result: SearchResult;
    /** [start, end] offsets into the lowercased name for prefix/substring; null for fuzzy */
    matchRange: [number, number] | null;
};

// =============================================================================
// Resolved Highlight (what to show on the map after selection)
// =============================================================================

export type ResolvedHighlight =
    | {
          type: 'positions';
          positions: [number, number][];
          stableKeys: string[];
          /** Keys the camera fits; all keys when absent. */
          focusKeys?: string[];
      }
    | { type: 'zone'; zone: ZoneWorldPosition }
    | { type: 'none' };

// =============================================================================
// Search Provider Interface
// =============================================================================

/**
 * Each searchable entity type implements this interface.
 * Adding a new searchable type (e.g. items) means writing a new provider
 * and registering it — no changes to the search infrastructure.
 */
export interface SearchProvider {
    /** Display label for grouping in the command palette */
    categoryLabel: string;
    /** Sort order for result interleaving (lower = higher priority) */
    categoryOrder: number;
    /** Build index entries from preloaded map data */
    buildIndex(): IndexEntry[];
    /** Resolve a search result to map highlights (may be async for DB-backed types) */
    resolveHighlight(result: SearchResult): ResolvedHighlight | Promise<ResolvedHighlight>;
}
