<script lang="ts">
    import Seo from '#lib/components/Seo.svelte';
    import { breadcrumbJsonLd } from '#lib/seo/jsonld.ts';
    import downloads from '#lib/data/mod-downloads.json';

    const release = downloads['adventure-guide'];
</script>

<Seo
    path="/adventure-guide"
    title="Erenshor Adventure Guide - Quest Companion Mod"
    description="Adventure Guide adds quest walkthroughs, item-source lookup and navigation to Erenshor. Follow quest objectives and find missing items without leaving the game."
    image="/og-adventure-guide.png"
    imageAlt="Adventure Guide quest walkthroughs, item sources and navigation"
    imageWidth={1731}
    imageHeight={909}
    jsonLd={breadcrumbJsonLd([
        { name: 'Home', path: '/' },
        { name: 'Adventure Guide', path: '/adventure-guide' }
    ])}
/>

<!-- Hero -->
<div class="text-center mb-12">
    <h1 class="text-3xl md:text-4xl font-bold text-white mb-4">Adventure Guide</h1>
    <div class="w-24 h-1 bg-gradient-to-r from-purple-500 to-pink-500 mx-auto rounded-full"></div>
    <p class="text-slate-300 mt-4 text-lg">
        Quest walkthroughs, item-source lookup and navigation for Erenshor.
    </p>
    <p class="text-slate-400 mt-2 max-w-2xl mx-auto">
        Follow quest objectives, find missing items and track your next action without leaving the
        game.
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
    <!-- Navigate to an objective or item source -->
    <section>
        <h3 class="text-2xl font-bold text-white mb-4">Navigate to an objective or item source</h3>
        <img
            src="/adventure-guide-window.webp"
            alt="Quest window with walkthroughs and navigation buttons"
            class="rounded-xl border border-slate-700 mb-6 w-full"
            width="1868"
            height="1404"
            loading="lazy"
        />
        <div class="text-slate-300 space-y-3">
            <p>
                Click an objective's <span class="font-semibold text-white">[NAV]</span> button to follow
                a source. The arrow guides you across zone connections to the target.
            </p>
            <p>
                Use "Choose a source" to select another way to obtain an item or follow missing
                crafting materials. Sources include drops, vendors, mining, fishing, crafting, quest
                rewards and items obtained by using another item. A quest reward can open its
                walkthrough inline. Locked sources show the requirements you still need.
            </p>
            <p>
                Rare world drops and treasure map chests have no fixed source location. After you
                read a treasure map, navigation can lead you to its dig site.
            </p>
        </div>
    </section>

    <!-- Find quest NPCs and check respawn times -->
    <section>
        <h3 class="text-2xl font-bold text-white mb-4">Find quest NPCs and check respawn times</h3>
        <img
            src="/adventure-guide-markers.webp"
            alt="World markers above NPCs showing quest state and respawn timers"
            class="rounded-xl border border-slate-700 mb-6 w-full"
            width="2058"
            height="600"
            loading="lazy"
        />
        <div class="text-slate-300 space-y-3">
            <p>
                World markers identify quest givers, turn-in targets and enemies needed for
                objectives. A quest target's marker shows its respawn timer after it dies.
                Night-only spawns show their spawn window and the current game time.
            </p>
        </div>
    </section>

    <!-- Follow quest objectives -->
    <section>
        <h3 class="text-2xl font-bold text-white mb-4">Follow quest objectives</h3>
        <img
            src="/adventure-guide-nav.webp"
            alt="Navigation arrow and ground path guiding to target"
            class="rounded-xl border border-slate-700 mb-6 w-full"
            width="1552"
            height="1086"
            loading="lazy"
        />
        <div class="text-slate-300 space-y-3">
            <p>
                Select a quest to read who to talk to, what to say and which items to collect. Item
                counts update from your inventory. Level estimates on quests and steps help you
                choose what to attempt next. Browsing another quest does not change the action you
                are tracking. Guide state is saved per character.
            </p>
        </div>
    </section>

    <!-- Installation -->
    <section id="install" class="scroll-mt-24 bg-slate-800 rounded-xl p-8 border border-slate-700">
        <h3 class="text-2xl font-bold text-white mb-6">Install Adventure Guide</h3>

        <div class="space-y-6">
            <div>
                <h4 class="text-lg font-semibold text-white mb-2">With r2modman</h4>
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
                <h4 class="text-lg font-semibold text-white mb-2">With Lunaris</h4>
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
            <h4 class="text-lg font-semibold text-white mb-2">Keyboard shortcuts</h4>
            <div class="text-slate-300 text-sm space-y-1">
                <p>
                    <kbd
                        class="bg-slate-900 px-1.5 py-0.5 rounded text-xs text-slate-200 font-mono"
                    >
                        L
                    </kbd>
                    Open the Adventure Guide
                </p>
                <p>
                    <kbd
                        class="bg-slate-900 px-1.5 py-0.5 rounded text-xs text-slate-200 font-mono"
                    >
                        K
                    </kbd>
                    Open the quest tracker
                </p>
                <p>
                    <kbd
                        class="bg-slate-900 px-1.5 py-0.5 rounded text-xs text-slate-200 font-mono"
                    >
                        P
                    </kbd>
                    Toggle ground path overlay
                </p>
            </div>
        </div>

        <div class="mt-6 pt-6 border-t border-slate-700">
            <h4 class="text-lg font-semibold text-white mb-3">Configuration</h4>
            <p class="text-slate-300 text-sm mb-4">
                These settings control Adventure Guide behavior and are listed with their defaults
                below.
            </p>
            <div class="overflow-x-auto">
                <table class="w-full min-w-[600px] text-sm text-left">
                    <thead>
                        <tr class="text-slate-400 border-b border-slate-700">
                            <th class="py-2 pr-4">Setting</th>
                            <th class="py-2 pr-4">Default</th>
                            <th class="py-2">Description</th>
                        </tr>
                    </thead>
                    <tbody class="text-slate-300">
                        <tr class="border-b border-slate-700/50">
                            <td class="py-2 pr-4 font-mono text-xs text-slate-200">ShowArrow</td>
                            <td class="py-2 pr-4">on</td>
                            <td class="py-2">GPS arrow pointing to navigation target</td>
                        </tr>
                        <tr class="border-b border-slate-700/50">
                            <td class="py-2 pr-4 font-mono text-xs text-slate-200">
                                ShowGroundPath
                            </td>
                            <td class="py-2 pr-4">off</td>
                            <td class="py-2">Ground path line using NavMesh pathfinding</td>
                        </tr>
                        <tr class="border-b border-slate-700/50">
                            <td class="py-2 pr-4 font-mono text-xs text-slate-200">
                                ShowWorldMarkers
                            </td>
                            <td class="py-2 pr-4">on</td>
                            <td class="py-2">Floating quest icons above NPCs</td>
                        </tr>
                        <tr class="border-b border-slate-700/50">
                            <td class="py-2 pr-4 font-mono text-xs text-slate-200">
                                TrackerEnabled
                            </td>
                            <td class="py-2 pr-4">on</td>
                            <td class="py-2">Quest tracker overlay</td>
                        </tr>
                        <tr class="border-b border-slate-700/50">
                            <td class="py-2 pr-4 font-mono text-xs text-slate-200">
                                TrackerAutoTrack
                            </td>
                            <td class="py-2 pr-4">on</td>
                            <td class="py-2">Auto-track newly accepted quests</td>
                        </tr>
                        <tr class="border-b border-slate-700/50">
                            <td class="py-2 pr-4 font-mono text-xs text-slate-200">
                                ReplaceQuestLog
                            </td>
                            <td class="py-2 pr-4">off</td>
                            <td class="py-2">
                                J opens Adventure Guide instead of the game's quest log
                            </td>
                        </tr>
                        <tr class="border-b border-slate-700/50">
                            <td class="py-2 pr-4 font-mono text-xs text-slate-200">UiScale</td>
                            <td class="py-2 pr-4">auto</td>
                            <td class="py-2">UI size factor (-1 = auto-detect from resolution)</td>
                        </tr>
                        <tr class="border-b border-slate-700/50">
                            <td class="py-2 pr-4 font-mono text-xs text-slate-200">
                                TrackerBackgroundOpacity
                            </td>
                            <td class="py-2 pr-4">0.40</td>
                            <td class="py-2">Tracker overlay transparency</td>
                        </tr>
                        <tr class="border-b border-slate-700/50">
                            <td class="py-2 pr-4 font-mono text-xs text-slate-200">
                                TrackerSortMode
                            </td>
                            <td class="py-2 pr-4">Proximity</td>
                            <td class="py-2">
                                Sort tracked quests: Proximity, Level, or Alphabetical
                            </td>
                        </tr>
                        <tr>
                            <td class="py-2 pr-4 font-mono text-xs text-slate-200">MarkerScale</td>
                            <td class="py-2 pr-4">1.0</td>
                            <td class="py-2">World marker size multiplier</td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>
    </section>
</div>
