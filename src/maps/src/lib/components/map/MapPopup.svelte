<script lang="ts">
    import type {
        WorldEnemy,
        WorldNpc,
        WorldZoneLine,
        WorldMiningNode,
        WorldWater
    } from '#lib/types/world-map.ts';
    import type { Selection } from '#lib/types/selection.ts';
    import { getSelectionBorderColor } from '#lib/types/selection.ts';
    import { itemResultSummaryParts, type SearchIndex } from '#lib/map/search/index.ts';
    import PopupContainer from './PopupContainer.svelte';
    import SpawnPointPopupContent from './popups/SpawnPointPopupContent.svelte';
    import CollocatedSpawnPopupContent from './popups/CollocatedSpawnPopupContent.svelte';
    import ZoneLinePopupContent from './popups/ZoneLinePopupContent.svelte';
    import MiningNodePopupContent from './popups/MiningNodePopupContent.svelte';
    import WaterPopupContent from './popups/WaterPopupContent.svelte';
    import SimplePopupContent from './popups/SimplePopupContent.svelte';
    import ZonePopup from './ZonePopup.svelte';
    import LivePlayerPopupContent from './popups/LivePlayerPopupContent.svelte';
    import LiveSimPlayerPopupContent from './popups/LiveSimPlayerPopupContent.svelte';
    import LivePetPopupContent from './popups/LivePetPopupContent.svelte';
    import LiveNpcPopupContent from './popups/LiveNpcPopupContent.svelte';
    import SearchEnemyPopup from './popups/SearchEnemyPopup.svelte';
    import SearchTreasurePopup from './popups/SearchTreasurePopup.svelte';
    import SearchNpcPopup from './popups/SearchNpcPopup.svelte';
    import SearchItemPopup from './popups/SearchItemPopup.svelte';
    import SearchNotFoundContent from './popups/SearchNotFoundContent.svelte';
    import { resolveLiveEncounterTier, type EnemyTier } from '#lib/map-markers.ts';
    import { presentItemSources } from '#lib/map/search/item-source-presentation.ts';
    import type { CharacterDetails } from '#lib/map/character-details.ts';

    interface Props {
        selection: Selection;
        zoneName: string;
        searchIndex: SearchIndex | null;
        encounterTierByName: ReadonlyMap<string, EnemyTier>;
        characterDetails: CharacterDetails;
        mode?: 'panel' | 'drawer';
        onClose: () => void;
        onFocus: () => void;
        onHoverSpawn: (stableKey: string | string[] | null) => void;
        onFocusSpawn: (stableKey: string | string[]) => void;
        onSelectSpawn: (stableKey: string) => void;
        onFocusAll: () => void;
        onSearchAlternative: (query: string) => void;
    }

    let {
        selection,
        zoneName,
        searchIndex,
        encounterTierByName,
        characterDetails,
        mode = 'panel',
        onClose,
        onFocus,
        onHoverSpawn,
        onFocusSpawn,
        onSelectSpawn,
        onFocusAll,
        onSearchAlternative
    }: Props = $props();

    // Get display title based on selection type
    function getTitle(): string {
        if (!selection) return '';

        if (selection.type === 'live') {
            return selection.entity.name;
        }

        if (selection.type === 'zone') {
            return selection.zone.name;
        }

        if (selection.type === 'search-not-found') {
            return selection.name;
        }

        if (selection.type === 'marker-group') {
            return 'Overlapping Spawn Points';
        }

        if (selection.type === 'search') {
            const r = selection.result;
            switch (r.type) {
                case 'enemy':
                    return r.name;
                case 'npc':
                    return r.name;
                case 'zone':
                    return r.name;
                case 'item':
                    return r.itemName;
            }
        }

        const marker = selection.marker;
        switch (marker.category) {
            case 'enemy':
            case 'npc':
                return 'Spawn Point';
            case 'zone-line':
                return 'Zone Connection';
            case 'mining-node':
                return 'Mining Node';
            case 'water':
                return 'Fishing Spot';
            case 'forge':
                return 'Forge';
            case 'wishing-well':
                return 'Wishing Well';
            case 'door':
                return 'Locked Door';
            case 'item-bag':
                return 'Item Bag';
            case 'teleport':
                return 'Teleport Point';
            case 'secret-passage':
                return 'Secret Passage';
            case 'treasure-loc':
                return 'Treasure Location';
            case 'achievement-trigger':
                return 'Achievement';
            default:
                return 'Unknown';
        }
    }

    // Get category display name (subtitle)
    function getCategoryLabel(): string {
        if (!selection) return '';

        if (selection.type === 'live') {
            const entity = selection.entity;
            const level = entity.level ? `Level ${entity.level}` : '';

            switch (entity.entityType) {
                case 'player':
                    return ['Player', level].filter(Boolean).join(' \u2022 ');
                case 'simplayer':
                    return ['SimPlayer', level].filter(Boolean).join(' \u2022 ');
                case 'pet':
                    return ['Pet', level].filter(Boolean).join(' \u2022 ');
                case 'npc_friendly':
                    return ['Friendly NPC', level].filter(Boolean).join(' \u2022 ');
                case 'npc_enemy': {
                    const tier = resolveLiveEncounterTier(entity, encounterTierByName);
                    const parts = [tier === 'chest' ? 'Chest' : 'Enemy', level];
                    if (tier === 'boss') parts.push('Boss');
                    else if (tier === 'elite') parts.push('Elite');
                    return parts.filter(Boolean).join(' \u2022 ');
                }
                default:
                    return 'Live Entity';
            }
        }

        if (selection.type === 'zone') {
            return 'Zone';
        }

        if (selection.type === 'search-not-found') {
            return 'Not Found';
        }

        if (selection.type === 'marker-group') {
            return `${selection.markers.length} spawn markers at this location`;
        }

        if (selection.type === 'search') {
            const r = selection.result;
            switch (r.type) {
                case 'enemy': {
                    const parts: string[] = [r.encounterTier === 'chest' ? 'Chest' : 'Enemy'];
                    if (r.encounterTier === 'boss') parts.push('Boss');
                    else if (r.encounterTier === 'elite') parts.push('Elite');
                    if (r.spawnCount === 0) {
                        parts.push('Location unknown');
                    } else {
                        parts.push(
                            `${r.spawnCount} ${r.locationKind === 'dig-site' ? 'dig site' : 'spawn'}${r.spawnCount !== 1 ? 's' : ''}`
                        );
                        parts.push(`${r.zoneCount} zone${r.zoneCount !== 1 ? 's' : ''}`);
                    }
                    return parts.join(' \u2022 ');
                }
                case 'npc': {
                    const parts: string[] = ['NPC'];
                    if (r.isVendor) parts.push('Vendor');
                    parts.push(`${r.spawnCount} location${r.spawnCount !== 1 ? 's' : ''}`);
                    parts.push(`${r.zoneCount} zone${r.zoneCount !== 1 ? 's' : ''}`);
                    return parts.join(' \u2022 ');
                }
                case 'zone':
                    return 'Zone';
                case 'item':
                    return ['Item', ...itemResultSummaryParts(r)].join(' \u2022 ');
            }
        }

        const marker = selection.marker;
        switch (marker.category) {
            case 'enemy':
            case 'npc': {
                const m = marker as WorldEnemy | WorldNpc;
                const bosses = m.characters.filter((c) => c.encounterTier === 'boss').length;
                const elites = m.characters.filter((c) => c.encounterTier === 'elite').length;
                const enemies = m.characters.filter((c) => c.encounterTier === 'enemy').length;
                const chests = m.characters.filter((c) => c.encounterTier === 'chest').length;
                const npcs = m.characters.filter((c) => c.encounterTier === 'npc').length;
                const parts: string[] = [];
                if (bosses > 0) parts.push(`${bosses} boss${bosses === 1 ? '' : 'es'}`);
                if (elites > 0) parts.push(`${elites} elite${elites === 1 ? '' : 's'}`);
                if (enemies > 0) parts.push(`${enemies} enem${enemies === 1 ? 'y' : 'ies'}`);
                if (chests > 0) parts.push(`${chests} chest${chests === 1 ? '' : 's'}`);
                if (npcs > 0) parts.push(`${npcs} NPC${npcs === 1 ? '' : 's'}`);
                return parts.length > 0 ? parts.join(', ') : 'Empty';
            }
            case 'zone-line':
            case 'teleport':
                return 'Travel';
            case 'mining-node':
            case 'water':
            case 'item-bag':
            case 'treasure-loc':
                return 'Resource';
            case 'forge':
            case 'wishing-well':
            case 'door':
                return 'Interactable';
            case 'secret-passage':
            case 'achievement-trigger':
                return 'Secret';
            default:
                return '';
        }
    }

    function getBorderColorClass(): string {
        if (!selection) return 'border-l-gray-500';
        return getSelectionBorderColor(selection, encounterTierByName);
    }

    const title = $derived(getTitle());
    const categoryLabel = $derived(getCategoryLabel());
    const borderColorClass = $derived(getBorderColorClass());

    // Get search result markers for popups
    const searchEnemyMarkers = $derived.by(() => {
        if (selection?.type !== 'search' || selection.result.type !== 'enemy' || !searchIndex)
            return [];
        return searchIndex.enemyProvider.getMarkers(selection.result.name);
    });

    const searchTreasureSites = $derived(
        selection?.type === 'search' && selection.result.type === 'enemy' && searchIndex
            ? searchIndex.enemyProvider.getTreasureSites(selection.result.name)
            : []
    );

    const searchUnlocatedEnemies = $derived.by(() => {
        if (selection?.type !== 'search' || selection.result.type !== 'enemy' || !searchIndex)
            return [];
        return searchIndex.enemyProvider.getUnlocated(selection.result.name);
    });

    const searchNpcMarkers = $derived.by(() => {
        if (selection?.type !== 'search' || selection.result.type !== 'npc' || !searchIndex)
            return [];
        return searchIndex.npcProvider.getMarkers(selection.result.name);
    });

    const searchItemSources = $derived.by(() => {
        if (selection?.type !== 'search' || selection.result.type !== 'item' || !searchIndex)
            return [];
        const provider = searchIndex.itemProvider;
        return presentItemSources(
            provider.getSourcesForItem(selection.result.itemStableKey),
            provider.startingClassCount
        );
    });
</script>

{#if !selection}
    <!-- Nothing -->
{:else if selection.type === 'zone'}
    <ZonePopup zone={selection.zone} {mode} {onClose} {onFocus} />
{:else if selection.type === 'search'}
    {@const result = selection.result}
    <PopupContainer
        {title}
        subtitle={categoryLabel}
        {borderColorClass}
        showFocus={false}
        {mode}
        {onClose}
        {onFocus}
    >
        {#if result.type === 'enemy' && searchTreasureSites.length > 0}
            <SearchTreasurePopup
                name={result.name}
                sites={searchTreasureSites}
                {onHoverSpawn}
                {onSelectSpawn}
                {onFocusAll}
            />
        {:else if result.type === 'enemy'}
            <SearchEnemyPopup
                name={result.name}
                markers={searchEnemyMarkers}
                unlocated={searchUnlocatedEnemies}
                {onHoverSpawn}
                {onFocusSpawn}
                {onFocusAll}
            />
        {:else if result.type === 'npc'}
            <SearchNpcPopup
                name={result.name}
                markers={searchNpcMarkers}
                {onHoverSpawn}
                {onFocusSpawn}
                {onFocusAll}
            />
        {:else if result.type === 'item'}
            <SearchItemPopup
                {result}
                sources={searchItemSources}
                {onHoverSpawn}
                {onFocusSpawn}
                {onFocusAll}
            />
        {/if}
    </PopupContainer>
{:else if selection.type === 'search-not-found'}
    <PopupContainer
        {title}
        subtitle={categoryLabel}
        {borderColorClass}
        showFocus={false}
        {mode}
        {onClose}
        {onFocus}
    >
        <SearchNotFoundContent
            searchType={selection.searchType}
            name={selection.name}
            {onSearchAlternative}
        />
    </PopupContainer>
{:else if selection.type === 'marker-group'}
    <PopupContainer {title} subtitle={categoryLabel} {borderColorClass} {mode} {onClose} {onFocus}>
        <CollocatedSpawnPopupContent
            markers={selection.markers}
            {onHoverSpawn}
            onFocusSpawn={onSelectSpawn}
        />
        {#snippet footer()}
            {zoneName}
        {/snippet}
    </PopupContainer>
{:else if selection.type === 'live'}
    <PopupContainer {title} subtitle={categoryLabel} {borderColorClass} {mode} {onClose} {onFocus}>
        {#if selection.entity.entityType === 'player'}
            <LivePlayerPopupContent entity={selection.entity} />
        {:else if selection.entity.entityType === 'simplayer'}
            <LiveSimPlayerPopupContent entity={selection.entity} />
        {:else if selection.entity.entityType === 'pet'}
            <LivePetPopupContent entity={selection.entity} />
        {:else}
            <LiveNpcPopupContent
                entity={selection.entity}
                {encounterTierByName}
                {characterDetails}
            />
        {/if}
        {#snippet footer()}
            {zoneName}
        {/snippet}
    </PopupContainer>
{:else}
    {@const marker = selection.marker}
    <PopupContainer {title} subtitle={categoryLabel} {borderColorClass} {mode} {onClose} {onFocus}>
        {#if marker.category === 'enemy' || marker.category === 'npc'}
            <SpawnPointPopupContent marker={marker as WorldEnemy | WorldNpc} {characterDetails} />
        {:else if marker.category === 'zone-line'}
            <ZoneLinePopupContent marker={marker as WorldZoneLine} />
        {:else if marker.category === 'mining-node'}
            <MiningNodePopupContent marker={marker as WorldMiningNode} />
        {:else if marker.category === 'water'}
            <WaterPopupContent marker={marker as WorldWater} />
        {:else}
            <SimplePopupContent {marker} />
        {/if}
        {#snippet footer()}
            {zoneName}
        {/snippet}
    </PopupContainer>
{/if}
