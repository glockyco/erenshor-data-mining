<!--
  Prerendered to `404.html`, which Cloudflare serves with status 404 for every
  address that has no file. The page therefore renders under any address.
-->
<svelte:head>
    <title>Page Not Found – Erenshor Maps</title>
    <meta name="robots" content="noindex" />
</svelte:head>

<!-- eslint-disable svelte/no-navigation-without-resolve -->
<section class="mx-auto max-w-[1084px] py-10 min-[480px]:py-20">
    <p class="m-0 font-mono text-[0.78rem] tracking-[0.16em] text-accent uppercase">Error 404</p>
    <h1
        class="mt-4 mb-0 font-display text-[clamp(2.2rem,6vw,3.6rem)] leading-[1.05] font-extrabold tracking-[-0.02em] text-ink"
    >
        This page isn't on the map.
    </h1>
    <p class="mt-5 mb-0 max-w-[34rem] text-[1.1rem] leading-relaxed text-muted">
        The link may be out of date, or the address may be misspelled.
    </p>
    <a
        href="/map"
        class="mt-8 inline-flex min-h-12 items-center rounded-card bg-accent px-6 font-bold text-accent-ink no-underline transition-opacity hover:opacity-90"
    >
        Open the world map
    </a>
</section>
