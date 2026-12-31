<script lang="ts">
    import Seo from '#lib/components/Seo.svelte';
    import { breadcrumbJsonLd } from '#lib/seo/jsonld.ts';
    import downloads from '#lib/data/mod-downloads.json';

    interface ModEntry {
        id: keyof typeof downloads;
        name: string;
        description: string;
        thunderstoreUrl: string;
        image?: {
            src: string;
            alt: string;
            width: number;
            height: number;
        };
        demo?: boolean;
    }

    const mods: ModEntry[] = [
        {
            id: 'adventure-guide',
            name: 'Adventure Guide',
            description:
                'Quest walkthroughs, item-source lookup, world markers and navigation for Erenshor. Follow objectives and track your next action without leaving the game.',
            thunderstoreUrl: 'https://thunderstore.io/c/erenshor/p/WoW_Much/AdventureGuide/',
            image: {
                src: '/adventure-guide-window.webp',
                alt: 'Adventure Guide quest window showing walkthroughs, item sources, and navigation controls',
                width: 1868,
                height: 1404
            }
        },
        {
            id: 'interactive-map-companion',
            name: 'Interactive Map Companion',
            description:
                'Companion mod for the interactive world map. Live tracking of all characters — player, SimPlayers, NPCs, enemies, and pets — right in your browser.',
            thunderstoreUrl:
                'https://thunderstore.io/c/erenshor/p/WoW_Much/InteractiveMapCompanion/',
            demo: true
        },
        {
            id: 'sprint',
            name: 'Sprint',
            description:
                'Hold Shift to run faster. Configurable sprint key with adjustable speed from subtle to ludicrous. No stamina, no cooldowns, just speed.',
            thunderstoreUrl: 'https://thunderstore.io/c/erenshor/p/WoW_Much/Sprint/'
        },
        {
            id: 'justice-for-f7',
            name: 'Justice for F7',
            description:
                'Extends F7 Hide UI to also hide nameplates, damage numbers, target rings, XP orbs, cast bars, and loot prompts.',
            thunderstoreUrl: 'https://thunderstore.io/c/erenshor/p/WoW_Much/JusticeForF7/'
        }
    ];

    // The game's other files are left out, so that a player finds the two places that matter.
    const lunarisFolders = `Erenshor
├── Erenshor.exe
├── winhttp.dll
└── plugins
    ├── AdventureGuide.dll
    └── Sprint.dll`;
    const bepinexFolders = `Erenshor
├── Erenshor.exe
├── winhttp.dll
└── BepInEx
    └── plugins
        ├── AdventureGuide
        │   ├── AdventureGuide.dll
        │   └── five more files
        └── Sprint
            └── Sprint.dll`;
</script>

<Seo
    path="/mod"
    title="Erenshor Mods for BepInEx and Lunaris"
    description="Install Adventure Guide, Interactive Map Companion, Sprint, and Justice for F7 from Thunderstore with BepInEx, or download them for Lunaris."
    jsonLd={breadcrumbJsonLd([
        { name: 'Home', path: '/' },
        { name: 'Mods', path: '/mod' }
    ])}
/>

<div class="mx-auto max-w-5xl space-y-10 md:space-y-12">
    <header class="max-w-4xl">
        <h1 class="text-3xl font-bold text-white text-balance md:text-4xl">Erenshor Mods</h1>
        <div class="mt-4 h-1 w-20 rounded-full bg-gradient-to-r from-purple-500 to-pink-500"></div>
        <p class="mt-4 text-pretty text-base leading-relaxed text-slate-300 md:text-lg">
            Our mods run with BepInEx or with Lunaris. Both load mods into the game, but they don't
            work together, so choose one.
        </p>
    </header>

    <section
        class="rounded-xl border border-purple-500/40 bg-gradient-to-br from-slate-800 to-purple-950/40 p-6 md:p-8"
        aria-labelledby="recommended-setup"
    >
        <div class="grid gap-8 md:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] md:items-center">
            <div class="min-w-0">
                <p class="mb-2 font-semibold text-purple-300">Recommended for most players</p>
                <h2 id="recommended-setup" class="text-2xl font-bold text-white text-balance">
                    Install mods with r2modman
                </h2>
                <p
                    class="mt-3 max-w-xl text-pretty text-sm leading-relaxed text-slate-300 md:text-base"
                >
                    r2modman is a mod manager. It installs mods from Thunderstore together with
                    BepInEx and shows you when a mod has an update.
                </p>
                <a
                    href="https://thunderstore.io/c/erenshor/p/ebkr/r2modman/"
                    class="mt-6 inline-flex min-h-11 w-full items-center justify-center rounded-lg bg-gradient-to-r from-purple-500 to-pink-500 px-5 py-2.5 font-semibold text-white transition-colors duration-200 hover:from-purple-600 hover:to-pink-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-800 sm:w-auto"
                >
                    <svg
                        class="mr-2 h-4 w-4"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                        aria-hidden="true"
                    >
                        <path
                            stroke-linecap="round"
                            stroke-linejoin="round"
                            stroke-width="2"
                            d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"
                        ></path>
                    </svg>
                    Get r2modman
                </a>
                <p class="mt-3 text-pretty text-sm text-slate-400">
                    Already use Lunaris?
                    <a
                        href="#lunaris"
                        class="text-purple-400 underline underline-offset-4 hover:text-purple-300"
                    >
                        Install the Lunaris files
                    </a>
                </p>
            </div>

            <ol
                class="space-y-5 border-t border-slate-700 pt-6 md:border-l md:border-t-0 md:pl-8 md:pt-0"
            >
                <li class="flex gap-4">
                    <span
                        class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-purple-500/20 text-sm font-bold text-purple-300"
                    >
                        1
                    </span>
                    <p class="text-pretty text-sm leading-relaxed text-slate-300">
                        On the r2modman page, choose <b class="font-semibold text-white">
                            Manual Download
                        </b>, open the ZIP file and run the installer.
                    </p>
                </li>
                <li class="flex gap-4">
                    <span
                        class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-purple-500/20 text-sm font-bold text-purple-300"
                    >
                        2
                    </span>
                    <p class="text-pretty text-sm leading-relaxed text-slate-300">
                        Start r2modman, select Erenshor and a profile. Under
                        <b class="font-semibold text-white">Online</b>, find the mod and choose
                        <b class="font-semibold text-white">Download</b>.
                    </p>
                </li>
                <li class="flex gap-4">
                    <span
                        class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-purple-500/20 text-sm font-bold text-purple-300"
                    >
                        3
                    </span>
                    <p class="text-pretty text-sm leading-relaxed text-slate-300">
                        Start the game with <b class="font-semibold text-white">Start modded</b>.
                        The mods stay off when you start the game from Steam.
                    </p>
                </li>
            </ol>
        </div>
    </section>

    <section aria-labelledby="maintained-mods">
        <div class="mb-5">
            <h2 id="maintained-mods" class="text-2xl font-bold text-white">Maintained mods</h2>
        </div>

        <div class="grid gap-6 md:grid-cols-2">
            {#each mods as mod (mod.name)}
                <article
                    class="flex h-full min-w-0 flex-col overflow-hidden rounded-xl border border-slate-700 bg-slate-800"
                >
                    {#if mod.image}
                        <div
                            class="aspect-video overflow-hidden border-b border-slate-700 bg-slate-950"
                        >
                            <img
                                src={mod.image.src}
                                alt={mod.image.alt}
                                width={mod.image.width}
                                height={mod.image.height}
                                loading="lazy"
                                class="h-full w-full object-contain"
                            />
                        </div>
                    {:else if mod.demo}
                        <div
                            class="aspect-video overflow-hidden border-b border-slate-700 bg-slate-900"
                        >
                            <video
                                autoplay
                                muted
                                loop
                                playsinline
                                preload="metadata"
                                poster="/world-map-companion.gif"
                                class="h-full w-full object-cover"
                                aria-label="Interactive Map Companion live entity tracking demo"
                            >
                                <source src="/world-map-companion.mp4" type="video/mp4" />
                                <img
                                    src="/world-map-companion.gif"
                                    alt="Interactive Map Companion live entity tracking demo"
                                    class="h-full w-full object-cover"
                                />
                            </video>
                        </div>
                    {/if}

                    <div class="flex flex-grow flex-col p-6">
                        <h3 class="text-xl font-bold text-white text-balance">{mod.name}</h3>
                        <p class="mt-1 text-sm text-slate-400">
                            Version {downloads[mod.id].version}
                        </p>
                        <p class="mt-3 text-sm leading-relaxed text-slate-300">{mod.description}</p>

                        <div class="mt-auto pt-6">
                            <div class="border-t border-slate-700 pt-5">
                                <a
                                    href={mod.thunderstoreUrl}
                                    class="inline-flex min-h-11 w-full items-center justify-center rounded-lg bg-purple-600 px-4 py-2.5 font-semibold text-white transition-colors duration-200 hover:bg-purple-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-800"
                                >
                                    Thunderstore
                                    <span class="ml-1.5" aria-hidden="true">↗</span>
                                </a>
                                <div class="mt-3 grid grid-cols-2 gap-3">
                                    {#each [{ label: 'BepInEx ZIP', file: downloads[mod.id].bepinex.file }, { label: 'Lunaris file', file: downloads[mod.id].lunaris.file }] as download (download.file)}
                                        <a
                                            href="/mods/{download.file}"
                                            download
                                            class="inline-flex min-h-11 w-full items-center justify-center rounded-lg border border-slate-600 bg-slate-700/50 px-3 py-2.5 text-sm font-semibold text-slate-200 transition-colors duration-200 hover:border-slate-500 hover:bg-slate-700 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-800"
                                        >
                                            {download.label}
                                            <span class="ml-1.5" aria-hidden="true">↓</span>
                                        </a>
                                    {/each}
                                </div>
                            </div>
                        </div>
                    </div>
                </article>
            {/each}
        </div>
    </section>

    <section
        id="lunaris"
        class="scroll-mt-24 border-t border-slate-700 pt-8"
        aria-labelledby="own-files"
    >
        <h2 id="own-files" class="text-2xl font-bold text-white">Install the files yourself</h2>
        <p class="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300 md:text-base">
            To open the game's folder in Steam, right-click Erenshor and choose
            <b class="font-semibold text-white">Manage</b>, then
            <b class="font-semibold text-white">Browse local files</b>.
        </p>
        <div class="mt-6 grid gap-10 md:grid-cols-2">
            {#snippet folders(label: string, tree: string)}
                <p class="mt-5 text-sm text-slate-400">{label}</p>
                <pre
                    class="mt-2 overflow-x-auto rounded-lg border border-slate-700 bg-slate-950 p-4 text-xs leading-relaxed text-slate-200">{tree}</pre>
            {/snippet}
            <div class="min-w-0">
                <h3 class="text-lg font-semibold text-white">With Lunaris</h3>
                <ol
                    class="mt-3 list-decimal space-y-2 pl-5 text-sm leading-relaxed text-slate-300 md:text-base"
                >
                    <li>
                        If you don't have Lunaris yet, put <code
                            class="rounded bg-slate-900 px-1.5 py-0.5 text-xs text-slate-200"
                        >
                            winhttp.dll
                        </code>
                        from the
                        <a
                            href="https://github.com/MizukiBelhi/Lunaris/releases/latest"
                            class="font-medium text-purple-400 underline underline-offset-4 transition-colors hover:text-purple-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-900"
                        >
                            Lunaris page
                        </a>
                        next to
                        <code class="rounded bg-slate-900 px-1.5 py-0.5 text-xs text-slate-200">
                            Erenshor.exe
                        </code>. Start the game once and close it again.
                    </li>
                    <li>
                        Put the mod's Lunaris file into the folder <code
                            class="rounded bg-slate-900 px-1.5 py-0.5 text-xs text-slate-200"
                        >
                            plugins
                        </code>.
                    </li>
                    <li>
                        Start the game, click the sun on the left side of the main menu, then the
                        mod, and turn on its switch.
                    </li>
                </ol>
                {@render folders('With two mods, the folder looks like this:', lunarisFolders)}
                <p class="mt-3 text-sm leading-relaxed text-slate-300">
                    To update a mod, replace its file. The mod list in the Lunaris window comes from
                    the Erenshor Vault, which is closing and gets no new versions anymore.
                </p>
            </div>
            <div class="min-w-0">
                <h3 class="text-lg font-semibold text-white">With BepInEx</h3>
                <ol
                    class="mt-3 list-decimal space-y-2 pl-5 text-sm leading-relaxed text-slate-300 md:text-base"
                >
                    <li>
                        If you don't have BepInEx yet, download
                        <a
                            href="https://thunderstore.io/c/erenshor/p/BepInEx/BepInExPack/"
                            class="font-medium text-purple-400 underline underline-offset-4 transition-colors hover:text-purple-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-900"
                        >
                            BepInExPack
                        </a>
                        and copy everything inside its folder
                        <code class="rounded bg-slate-900 px-1.5 py-0.5 text-xs text-slate-200">
                            BepInExPack
                        </code>
                        next to
                        <code class="rounded bg-slate-900 px-1.5 py-0.5 text-xs text-slate-200">
                            Erenshor.exe
                        </code>.
                    </li>
                    <li>
                        Open the mod's ZIP file and copy the folder inside
                        <code class="rounded bg-slate-900 px-1.5 py-0.5 text-xs text-slate-200">
                            plugins
                        </code>
                        into
                        <code class="rounded bg-slate-900 px-1.5 py-0.5 text-xs text-slate-200">
                            BepInEx/plugins
                        </code>.
                    </li>
                    <li>Start the game.</li>
                </ol>
                {@render folders('With two mods, the folder looks like this:', bepinexFolders)}
                <p class="mt-3 text-sm leading-relaxed text-slate-300">
                    To update a mod, replace its whole folder.
                </p>
            </div>
        </div>
    </section>

    <section class="border-t border-slate-700 pt-8" aria-labelledby="live-mode">
        <div class="max-w-3xl">
            <h2 id="live-mode" class="text-2xl font-bold text-white">
                Use Interactive Map Companion
            </h2>
            <p class="mt-3 text-sm leading-relaxed text-slate-300 md:text-base">
                With Erenshor running, open the
                <a
                    href="/map"
                    class="font-medium text-purple-400 underline underline-offset-4 transition-colors hover:text-purple-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-900"
                >
                    interactive world map
                </a>, choose <b class="font-semibold text-white">Live</b>, then
                <b class="font-semibold text-white">Connect to Erenshor on this PC</b>. Your
                character, SimPlayers, NPCs, enemies, and pets update in real time.
            </p>
            <h3 id="other-devices" class="mt-6 text-lg font-semibold text-white">
                On a phone or another PC
            </h3>
            <p class="mt-3 text-sm leading-relaxed text-slate-300 md:text-base">
                Choose <b class="font-semibold text-white">Show on another device</b> under
                <b class="font-semibold text-white">Live</b> on your game PC. Scan the code it shows with
                a phone camera, or open the address it shows in a browser on another PC on the same network.
                When Windows asks whether Erenshor may use the network, allow it on private networks.
                The live data goes straight from your game PC to your devices.
            </p>
        </div>
    </section>
</div>
