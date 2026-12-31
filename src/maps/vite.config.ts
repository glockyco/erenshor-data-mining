import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig, type Plugin, type Connect } from 'vite';
import { GAME_VERSION_PATH, handleGameVersion } from './src/lib/game-version';
import { fileURLToPath } from 'node:url';
import { writeMapProvenanceManifest } from './src/lib/item-provenance-coverage.server';

let provenanceManifest: Promise<void> | null = null;

function itemProvenanceCoverage(): Plugin {
    return {
        name: 'erenshor-item-provenance-coverage',
        apply: 'build',
        buildStart() {
            provenanceManifest ??= writeMapProvenanceManifest(
                process.env.ERENSHOR_MAPS_PROVENANCE_MANIFEST_PATH ??
                    fileURLToPath(new URL('../../artifacts/item-provenance-map.json', import.meta.url))
            );
            return provenanceManifest;
        }
    };
}

/**
 * Serve the site's one dynamic endpoint in `dev` and `preview`.
 *
 * In production the Cloudflare Worker answers `/api/game-version` in front of
 * the prerendered assets, but neither Vite server runs the Worker, so the
 * footer's freshness fetch 404s without this. The handler is shared with the
 * Worker so there is one implementation to keep honest.
 */
function gameVersionEndpoint(): Plugin {
    const middleware: Connect.NextHandleFunction = (req, res, next) => {
        if (!req.url || new URL(req.url, 'http://localhost').pathname !== GAME_VERSION_PATH) {
            next();
            return;
        }

        handleGameVersion()
            .then(async (response) => {
                res.statusCode = response.status;
                response.headers.forEach((value, name) => res.setHeader(name, value));
                res.end(await response.text());
            })
            .catch(next);
    };

    return {
        name: 'erenshor-game-version-endpoint',
        configureServer(server) {
            server.middlewares.use(middleware);
        },
        configurePreviewServer(server) {
            server.middlewares.use(middleware);
        }
    };
}

export default defineConfig({
    plugins: [
        gameVersionEndpoint(),
        itemProvenanceCoverage(),
        sveltekit({
            preprocess: vitePreprocess(),
            files: { assets: process.env.ERENSHOR_MAPS_ASSETS_DIR ?? 'static' },
            // The `404.html` is served at any depth, where relative asset paths would miss.
            paths: { relative: false },
            // Every reachable route is prerendered. Unknown URLs get the prerendered `404.html`.
            adapter: adapter({
                pages: process.env.ERENSHOR_MAPS_BUILD_DIR ?? 'build',
                assets: process.env.ERENSHOR_MAPS_BUILD_DIR ?? 'build'
            })
        }),
        tailwindcss()
    ],
    assetsInclude: ['**/*.wasm'],
    build: {
        // Keep the existing browser targets, including the companion's embedded browser.
        target: ['es2020', 'edge88', 'firefox78', 'chrome87', 'safari14']
    },
    ssr: {
        noExternal: ['@lucide/svelte', 'bits-ui']
    }
});
