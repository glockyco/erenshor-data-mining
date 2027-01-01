<script lang="ts">
    import Seo from '#lib/components/Seo.svelte';
    import { breadcrumbJsonLd } from '#lib/seo/jsonld.ts';
    import downloads from '#lib/data/mod-downloads.json';

    const release = downloads['adventure-guide'];

    const keys = [
        ['L', 'Open or close the guide'],
        ['K', 'Show or hide the tracker'],
        ['P', 'Show or hide the line on the ground']
    ];

    // Names and defaults as in the file that the mod writes (GuideConfig.cs).
    const settings = [
        {
            section: 'General',
            rows: [
                ['ReplaceQuestLog', 'false', "J opens the guide instead of the game's quest log."],
                [
                    'UiScale',
                    '-1',
                    'Size of the windows and their text, from 0.5 to 4. With -1, it fits your screen.'
                ]
            ]
        },
        {
            section: 'Navigation',
            rows: [
                ['ShowArrow', 'true', 'Show the arrow.'],
                ['ShowGroundPath', 'false', 'Show the line on the ground.']
            ]
        },
        {
            section: 'World Markers',
            rows: [
                ['Enabled', 'true', 'Show the markers.'],
                ['Scale', '1', 'Size of the markers, from 0.05 to 2.'],
                [
                    'ShowAllRespawnTimers',
                    'false',
                    'Show when enemies come back, also those you need for no quest.'
                ],
                ['ShowBossRespawnTimers', 'false', 'The same, but only for bosses.'],
                ['ShowEliteRespawnTimers', 'false', 'The same, but only for elites.']
            ]
        },
        {
            section: 'Tracker',
            rows: [
                ['Enabled', 'true', 'Turn the tracker on or off.'],
                ['AutoTrack', 'true', 'Add each quest you accept to the tracker.'],
                ['SortMode', 'Proximity', 'Order of the quests: Proximity, Level or Alphabetical.'],
                [
                    'BackgroundOpacity',
                    '0.8',
                    'How dark the background is, from 0 to 1. With 0, there is none.'
                ]
            ]
        }
    ];
</script>

<Seo
    path="/adventure-guide"
    title="Adventure Guide - Quest Mod for Erenshor"
    description="Adventure Guide is a mod for Erenshor that tells you what to do next in your quests, shows where to get each item and leads you there with an arrow."
    image="/og-adventure-guide.png"
    imageAlt="A player follows a line on the ground to the next quest target, with the quest tracker on the left"
    imageWidth={1200}
    imageHeight={630}
    jsonLd={breadcrumbJsonLd([
        { name: 'Home', path: '/' },
        { name: 'Adventure Guide', path: '/adventure-guide' }
    ])}
/>

<!-- Hero -->
<div class="text-center mb-12">
    <h1 class="text-3xl md:text-4xl font-bold text-white mb-4">Adventure Guide</h1>
    <div class="w-24 h-1 bg-gradient-to-r from-purple-500 to-pink-500 mx-auto rounded-full"></div>
    <p class="text-slate-300 mt-4 text-lg max-w-2xl mx-auto">
        This mod for Erenshor tells you what to do next in your quests and leads you there.
    </p>
    <div class="flex flex-wrap justify-center gap-3 mt-6">
        <a
            href="#install"
            class="w-full sm:w-auto inline-flex items-center justify-center px-6 py-3 bg-gradient-to-r from-purple-500 to-pink-500 hover:from-purple-600 hover:to-pink-600 text-white font-semibold rounded-lg transition-colors duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-900"
        >
            <svg
                class="w-4 h-4 mr-2"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
                aria-hidden="true"
            >
                <path
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    stroke-width="2"
                    d="M19 9l-7 7-7-7"
                ></path>
            </svg>
            Install Adventure Guide
        </a>
        <a
            href="https://thunderstore.io/c/erenshor/p/WoW_Much/AdventureGuide/"
            class="w-full sm:w-auto inline-flex items-center justify-center px-6 py-3 border border-slate-600 text-slate-200 hover:border-slate-500 hover:text-white font-semibold rounded-lg transition-colors duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-900"
        >
            Thunderstore
        </a>
    </div>
    <p class="mt-3 text-sm text-slate-400">Version {release.version}</p>
</div>

<div class="max-w-4xl mx-auto space-y-16">
    <section>
        <h2 class="text-2xl font-bold text-white mb-4">Follow your quests</h2>
        <picture>
            <source
                media="(max-width: 640px)"
                srcset="/adventure-guide-nav-phone.webp"
                width="900"
                height="850"
            />
            <img
                src="/adventure-guide-nav.webp"
                alt="The quest tracker on the left and a line on the ground that leads to the next quest target"
                class="rounded-xl border border-slate-700 mb-6 w-full h-auto"
                width="1600"
                height="900"
                loading="lazy"
            />
        </picture>
        <div class="text-slate-300 space-y-3">
            <p>
                When you accept a quest, it appears in the tracker with what you have to do next.
                Click <strong class="text-white">NAV</strong> beside it, and an arrow leads you there,
                also into other zones. If you have to get a key or finish another quest first, the arrow
                shows you the way for that.
            </p>
            <p>
                Press P if you also want to see a line on the ground. Point at a quest in the
                tracker to read more about it.
            </p>
        </div>
    </section>

    <section>
        <h2 class="text-2xl font-bold text-white mb-4">Find out where to get an item</h2>
        <picture>
            <source
                media="(max-width: 640px)"
                srcset="/adventure-guide-window-phone.webp"
                width="729"
                height="772"
            />
            <img
                src="/adventure-guide-window.webp"
                alt="The steps of The Angler's Ring in the guide, with a way to get each part of the ring"
                class="rounded-xl border border-slate-700 mb-6 w-full h-auto"
                width="1536"
                height="864"
                loading="lazy"
            />
        </picture>
        <div class="text-slate-300 space-y-3">
            <p>
                Press L to open the guide and pick a quest. You see who to talk to, what to say and
                which items to bring. For an item, you also see who drops or sells it, where you can
                mine or fish it, or how to craft it. Click
                <strong class="text-white">NAV</strong> beside one of them, and the arrow leads you there.
            </p>
            <p>
                Some items drop from random enemies, so there is no place the arrow could lead you
                to. Others are in treasure chests. Read a treasure map, and the arrow leads you to
                the place where you have to dig.
            </p>
        </div>
    </section>

    <section>
        <h2 class="text-2xl font-bold text-white mb-4">Spot who you need</h2>
        <picture>
            <source
                media="(max-width: 640px)"
                srcset="/adventure-guide-markers-phone.webp"
                width="900"
                height="1209"
            />
            <img
                src="/adventure-guide-markers.webp"
                alt="Six markers: a star, a white and a yellow question mark, an orange circle, a clock with a countdown and a moon with the hours of the night"
                class="rounded-xl border border-slate-700 mb-6 w-full h-auto"
                width="1696"
                height="1008"
                loading="lazy"
            />
        </picture>
        <div class="text-slate-300 space-y-3">
            <p>
                A star marks a character who has a quest for you. A white question mark is above
                someone who wants items from you, and it turns gold or blue when you have them all.
                Enemies you need for a quest have an orange circle.
            </p>
            <p>
                After you kill an enemy you need, its marker counts down until the enemy is back. If
                it only comes at night, the marker tells you when.
            </p>
        </div>
    </section>

    <section id="install" class="scroll-mt-24 bg-slate-800 rounded-xl p-8 border border-slate-700">
        <h2 class="text-2xl font-bold text-white mb-6">Install Adventure Guide</h2>

        <div class="space-y-6">
            <div>
                <h3 class="text-lg font-semibold text-white mb-2">With r2modman</h3>
                <ol class="list-decimal list-inside text-slate-300 text-sm space-y-3">
                    <li>
                        Install
                        <a
                            href="https://thunderstore.io/c/erenshor/p/ebkr/r2modman/"
                            class="text-purple-400 hover:text-purple-300 underline"
                        >
                            r2modman
                        </a>, a mod manager that also installs BepInEx for you.
                    </li>
                    <li>
                        Select Erenshor and a profile. Under
                        <strong class="text-white">Online</strong>, find
                        <strong class="text-white">AdventureGuide</strong> and choose
                        <strong class="text-white">Download</strong>.
                    </li>
                    <li>
                        Start the game with <strong class="text-white">Start modded</strong>.
                    </li>
                </ol>
            </div>

            <div>
                <h3 class="text-lg font-semibold text-white mb-2">With Lunaris</h3>
                <p class="text-slate-300 text-sm">
                    If you already use Lunaris, download
                    <a
                        href="/mods/{release.lunaris.file}"
                        download
                        class="text-purple-400 hover:text-purple-300 underline"
                    >
                        {release.lunaris.file}
                    </a>
                    and put it into the folder
                    <code class="bg-slate-900 px-1.5 py-0.5 rounded text-xs text-slate-200">
                        plugins
                    </code>
                    next to
                    <code class="bg-slate-900 px-1.5 py-0.5 rounded text-xs text-slate-200">
                        Erenshor.exe
                    </code>.
                    <a href="/mod#lunaris" class="text-purple-400 hover:text-purple-300 underline">
                        All steps for Lunaris
                    </a>
                </p>
            </div>

            <p class="text-slate-300 text-sm">
                You can also download the
                <a
                    href="/mods/{release.bepinex.file}"
                    download
                    class="text-purple-400 hover:text-purple-300 underline"
                >
                    ZIP file for BepInEx
                </a> and install it yourself.
            </p>
        </div>

        <div class="mt-8 pt-6 border-t border-slate-700">
            <h3 class="text-lg font-semibold text-white mb-2">Keys</h3>
            <div class="text-slate-300 text-sm space-y-1">
                {#each keys as [key, effect] (key)}
                    <p>
                        <kbd
                            class="bg-slate-900 px-1.5 py-0.5 rounded text-xs text-slate-200 font-mono"
                        >
                            {key}
                        </kbd>
                        {effect}
                    </p>
                {/each}
            </div>
        </div>

        <div class="mt-6 pt-6 border-t border-slate-700">
            <h3 class="text-lg font-semibold text-white mb-3">Settings</h3>
            <p class="text-slate-300 text-sm mb-4">
                With BepInEx, close the game and open
                <code class="bg-slate-900 px-1.5 py-0.5 rounded text-xs text-slate-200 break-all">
                    BepInEx/config/wow-much.adventure-guide.cfg
                </code>
                in a text editor. The file appears after the first start. With Lunaris, you change the
                settings in its window in the game. You can choose other keys there too.
            </p>
            <table class="w-full text-sm text-left">
                <thead class="sr-only sm:not-sr-only sm:table-header-group">
                    <tr class="text-slate-400">
                        <th class="py-2 pr-4">Setting</th>
                        <th class="py-2 pr-4">Default</th>
                        <th class="py-2">What it does</th>
                    </tr>
                </thead>
                {#each settings as group (group.section)}
                    <tbody class="text-slate-300">
                        <tr class="block border-t border-slate-700 sm:table-row">
                            <th
                                colspan="3"
                                scope="rowgroup"
                                class="block pt-3 pb-1 font-semibold text-white sm:table-cell"
                            >
                                {group.section}
                            </th>
                        </tr>
                        {#each group.rows as [name, value, effect] (name)}
                            <tr class="block py-2 sm:table-row">
                                <td
                                    class="inline-block pr-3 font-mono text-xs text-slate-200 sm:table-cell sm:py-1.5 sm:pr-4"
                                >
                                    {name}
                                </td>
                                <td
                                    class="inline-block font-mono text-xs text-slate-400 sm:table-cell sm:py-1.5 sm:pr-4"
                                >
                                    {value}
                                </td>
                                <td class="block sm:table-cell sm:py-1.5">{effect}</td>
                            </tr>
                        {/each}
                    </tbody>
                {/each}
            </table>
        </div>
    </section>
</div>
