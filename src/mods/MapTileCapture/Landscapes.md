# Landscape captures

Use an isolated game copy and a disposable save. The mod enters slot 0 from the menu, loads real scenes, and requests a return to the original location after each batch. Quests, deaths and autosaves can persist. Do not use a normal play session. Check the game version against the export.

Build MapTileCapture for the active loader. Enable it in the Lunaris UI if using Lunaris. Confirm the capture server is listening on localhost port 18587. Use a single client and leave the game rendering. The client uses CrossOver’s Z drive for output.

    erenshor images zones manifest scout.json Stowaway Azure Hidden Glowmere Bonepits PlaneOfFernalla
    erenshor images zones capture scout.json scout
    erenshor images zones review scout

Open scout/review.html. Use Explorer crops to check legibility, select one candidate per zone and save the picks as JSON. This never approves or uploads images. Use --portable for a self-contained gallery without original file links. Preview JPEGs are smaller than the source PNGs.

## Refining the shot

Keep the manifest build, scene key, landing and sun flag. The generator groups matching landing coordinates, favors the most shared destination and uses actor positions for rough framing. A shared landing does not establish player traffic. Inspect each candidate. Camera coordinates are Unity world units with Y up.

* For a direct shot set approach to zero and supply origin and target. Height offsets the lens above origin. To reuse an exact measured eye position from result.jsonl, use it as origin with height zero.
* A positive approach walks back from the target along the navigation path. Review straight-line fallbacks for clipping. Inspect the nearest center-ray distance alongside the image. A foreground object can be intentional.
* Fov is vertical degrees. Width must be a multiple of 16 from 320 to 3840. Use 960 for scouting and 3840 for final PNGs. Set hideActors to true to omit NPC renderers.
* Use an outdoor hour such as 6, 12 or 17, or leave it at -1 for native time. Use one lighting setup per batch for consistency. Weather, animation, spawn state and effects can vary between runs.
* Limit each batch to 100 shots. Use a new destination for each take. After interruption check that the mod is idle and the original scene has loaded before retrying.

Keep the chosen PNG, camera plan, game build and result log together. Review checks file dimensions, hashes when available, exposure and path warnings. Check composition, lighting and spoilers manually before using a shot.
