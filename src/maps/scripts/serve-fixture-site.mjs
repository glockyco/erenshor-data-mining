/**
 * Build the site from the deterministic map fixture into temporary
 * directories, then serve that build until the process receives SIGTERM or
 * SIGINT. The Playwright smoke test starts this script as its web server.
 *
 * Usage: node scripts/serve-fixture-site.mjs <port>
 */
import { mkdir, mkdtemp, readdir, readFile, rm, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { createMapDatabaseFixture } from '../src/lib/testing/map-database.js';

const port = Number(process.argv[2]);
if (!Number.isInteger(port) || port <= 0) {
    console.error('Usage: node scripts/serve-fixture-site.mjs <port>');
    process.exit(2);
}

const mapsDirectory = fileURLToPath(new URL('..', import.meta.url));
const temporaryDirectory = await mkdtemp(path.join(tmpdir(), 'erenshor-maps-site-'));

async function cleanUp() {
    await rm(temporaryDirectory, { recursive: true, force: true });
}

let server;
async function stop() {
    await server?.close();
    await cleanUp();
    process.exit(0);
}
process.once('SIGTERM', stop);
process.once('SIGINT', stop);

try {
    process.env.ERENSHOR_MAPS_DATABASE_PATH = await createMapDatabaseFixture(temporaryDirectory);
    const assetsDirectory = path.join(temporaryDirectory, 'assets');
    for (const entry of await readdir(path.join(mapsDirectory, 'static'), { withFileTypes: true })) {
        if (['items', 'characters', 'mods'].includes(entry.name)) continue;
        await symlink(path.join(mapsDirectory, 'static', entry.name), path.join(assetsDirectory, entry.name),
            entry.isDirectory() ? 'dir' : 'file');
    }
    // The released mod files are fetched only for a deploy, so give their links something to reach.
    const downloads = JSON.parse(
        await readFile(path.join(mapsDirectory, 'src/lib/data/mod-downloads.json'), 'utf8')
    );
    await mkdir(path.join(assetsDirectory, 'mods'), { recursive: true });
    for (const { bepinex, lunaris } of Object.values(downloads)) {
        await writeFile(path.join(assetsDirectory, 'mods', bepinex.file), '');
        await writeFile(path.join(assetsDirectory, 'mods', lunaris.file), '');
    }
    process.env.ERENSHOR_MAPS_ASSETS_DIR = assetsDirectory;
    process.env.ERENSHOR_MAPS_PROVENANCE_MANIFEST_PATH = path.join(temporaryDirectory, 'item-provenance-map.json');
    process.env.ERENSHOR_MAPS_BUILD_DIR = path.join(temporaryDirectory, 'build');
    process.chdir(mapsDirectory);

    const { createBuilder, preview } = await import('vite');
    const builder = await createBuilder({ logLevel: 'warn' });
    await builder.buildApp();
    server = await preview({ preview: { host: '127.0.0.1', port, strictPort: true } });
    server.printUrls();
} catch (error) {
    await cleanUp();
    throw error;
}
