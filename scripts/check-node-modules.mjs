// pnpm runs this before it installs. An install through a linked node_modules rewrites the links of
// the checkout that owns it, and they break when this worktree is removed.
import { lstatSync } from "node:fs";

for (const path of [
  "node_modules",
  "src/maps/node_modules",
  "src/tools/item-export/node_modules",
]) {
  if (lstatSync(path, { throwIfNoEntry: false })?.isSymbolicLink()) {
    console.error(
      `${path} is a link to another checkout. Delete the link and run pnpm install, which takes a few seconds.`,
    );
    process.exit(1);
  }
}
