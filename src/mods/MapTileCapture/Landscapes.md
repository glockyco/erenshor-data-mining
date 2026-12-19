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

## Dark encounters

Erenshor’s PointLightFader checks the player’s distance to each light. A remote camera can see a flame without its light on the ground. Keep the scene’s sun setting. Use the regular scout first and identify walkable nearby ground from a verified path, accounting for camera height. Use that position for the player in a separate encounter batch. Coordinates are X Y Z in game units. The planner checks the character and scene but cannot certify walkability, nearby combat or lighting range.

    erenshor images zones encounter captain.json Bonepits "character:skeleton captain" --landing 52 70 435
    erenshor images zones capture captain.json captain-scout
    erenshor images zones review captain-scout

For multiple eligible placements supply `--spawn` with the full spawn point key. Inspect the eight angles at two distances. Direct cameras can land inside walls. Discard clipped and obstructed views. Compare the same camera at the original and nearby landings if illumination is uncertain. Check the game’s actual light falloff, movement and nearby actors. Keep a recognizable approach, foreground or companion in view.

Use Wiki thumbnail size in the review to compare at 132 pixels wide. Check full-size detail separately. Refine the chosen camera, set width to 3840 and capture into a fresh directory. Check the final image again in the article. The [Captain manifest](../../../wiki-dev/hubs/captain-capture.json) records the reviewed framing. Preserve earlier files and use a new name for replacements.

When there is no nearby light, compare a native shot with one using the optional `fillLight` view field (0 to 2, default 0). This adds a neutral point light at the camera for that frame only. Use the lowest useful intensity, verify the recorded value in result.jsonl and disclose supplemental lighting when reusing the image. Keep native lighting for scene overviews and for color or visibility claims. Never infer event lighting from a fill shot.

## Photo review and the zone article pilot

Generate a portable review with the six selected primaries and the previous overheads alongside them. Supply the extracted finalist directory, the original picks JSON and a folder of comparison JPEGs named after scene IDs.

    erenshor images zones review finalists --portable --picks zone-picks.json --comparisons src/maps/static/maps

Legacy picks are relative paths, so use them only with the exact original batch. Save the new review JSON to transfer decisions between batches. Its keys combine scene and image SHA-256. A recapture with changed pixels needs a fresh review. Switching a primary retains the previous frame as an additional photo. Reject and Reshoot record decisions locally. They never delete files or run the camera. Browser storage is best effort. Use Save picks before moving to another browser. The crop download is a 448 by 224 preview. The selected zoom and position are recorded in the JSON.

To preview the two articles, run the following against the extracted pilot ZIP from the repository root before planning and applying the hub preview.

    python wiki-dev/seed_landscapes.py finalists

This verifies the six originals against their pilot logs and uploads JPEG copies to localhost. Template:Zone photograph names the primary for each scene. The infobox, Explorer and Quest Journal use that selection. Edit the two zone articles to curate the additional views and captions. Review decisions are never automatically applied to wiki pages.
