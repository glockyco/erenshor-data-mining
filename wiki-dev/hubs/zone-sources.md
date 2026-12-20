# Sources for the twelve zone articles

Checked against the main game export (build 27322019). Dialogue indexes here start at zero. Use the speaker's placement to distinguish different versions of the same character. A dialogue line establishes what that character says, which matters when accounts disagree.

```sql
SELECT DISTINCT c.display_name, d.dialog_index, d.dialog_text
FROM wiki_character_spawns s
JOIN characters c ON c.stable_key = s.character_stable_key
JOIN character_dialogs d ON d.character_stable_key = c.stable_key
WHERE s.scene = 'Stowaway' AND c.display_name = 'Jan Yarrow'
ORDER BY d.dialog_index;
```

## Stowaway's Step

- Controller Wendyl 0–2 and Jan Yarrow 0–3 name Wickliff, describe the restriction on mainland travel and introduce the boatmen. Hawley McMallis 0–1 disputes their existence. Staggy Garth 1–2 describes the unmarked ship and the old fortress. Keep the ship's identity open.
- Kio the Light Keeper 0–3 provides the lighthouse dialogue. The line about the sea comes from the lighthouse keeper on this island. Keep the explanation in the Seaslimed Bracelet quest.
- Jan Yarrow 0, Timothy Allorn 2–3 and Treven Pines' greeting cover the smoke, the silent visitors and the forest path. Aldoa Manday 0–1 and Aragath Swellsteer describe the watchlights from different perspectives. Leave the soul gems and the secret door to the walkthrough.
- The quest walkthroughs for Daggerhart Ancestral Coin, Seaslimed Bracelet and Aragath's Imprisonment give the boss landmarks, drops and nighttime visit. The route from the pier follows Stowaway Registration and Kio's Papers. Passage off the Island and A Way To Erenshor are distinct quests.

## Port Azure

- Innkeeper Ryvan 0–2 names the Azure Arms and explains why it is full. Kimber Greening 0–1 and Harvey Alder 0–1 describe losing their homes. Harvey's waterfall is a memory, not a landmark in the city. Benny Bommby 5 describes the withdrawal. His account of Goodsoil is hearsay.
- Captain Kilkay 0–2 identifies the perceived threats. The Sivakayans in Port Azure walkthrough distinguishes his suspicions from actual spectre spawn rules.
- Foreman Hauck 1–3 reports the collapse secondhand. The Reliquary Guard 0–2 describes the missing plans and the haunting rumor. Keep those claims attributed.
- Breena Carpenter 0 describes making furniture from blueprints. Cerbantias Flameward 0–3 describes the expeditions. Thella Steepleton 0 identifies her as a broker, confirmed by `auction_house_brokers`. Isaac Salaman and Parmalee Gemlyn have Fishing and Jewelry vendor descriptions. Aphis Anglevas 0–1 explains why the Stormcallers practice outside the walls.
- Intel from the Lost Cellar and A Key to Vitheo's Rest cover the note and tomb key. The boss names belong to Undercity and VitheosEnd in the spawn export, not Azure.

## Hidden Hills

Check Finkle Maplebottom’s banker greeting and subsequent dialogue in `character_dialogs` (indices 0–2). The quotation comes from the later exchange. Gort’s Copper Sword and the lieutenants’ drops are possible rewards. Keep drop rates in the generated articles.

## Island Tomb

Use scene `Tutorial` for the interior. Timothy Allorn describes the approach from Wickliff on Stowaway’s Step. Stalzo’s greeting supplies the interior quotation. The Island Tomb starts on the island. Its entry routes include Tutorial and ShiveringTomb2. The article links to the local Tomb section and identifies starts on the island. An interior photograph does not establish the entrance.

## Glowmere Grotto

Compare the harbor overview with the Ghostly Oracle and Martin the Shipwright approaches. Check the torn sails and the roofline visually. Confirm character names against the Glowmere roster. Keep the introduction descriptive unless a specific line of dialogue adds something. The Lost Soul walkthrough identifies the Ghostly Captain as the source of page seven. Maps for Prichard mentions a rare alternative drop here. Leave that incidental source out of the local list.

## Docks

Alice Hewer’s Necklace places Alice under the gazebo, describes the croc and identifies Braided Belt as the reward. Keep the full route in the walkthrough.

## Sources for the wider pilot

Compare each article with the corresponding community revision on erenshor.wiki.gg before release. Preserve route maps and the phase sequence in Shivering Step Walkthrough. Check the island roster across phases. Dream belongs in Shivering Tomb. Use the placement keys in reviewed-stops.json to distinguish separate wings of Vitheo’s Rest and the two tomb entrances on Shivering Step. The Ghostly Captain patrols, so the pin is a reference position.

For Port Azure, resolve the bank wagon with `character:prestigio valusha 1` and the Auction House with `character:thella steepleton:azure:242.54:27.97:315.61`. The north-up map includes the road to Blacksalt Strand at X 439.71, Z 11.10 and the road to Faerie’s Brake at X 70.33, Z 642.45. Bank and auction markers follow the vendor placements at X 221, Z 193 and X 243, Z 316.

## The wreck in the harbor

Both harbor views use hour 6. The ship in the view from the pier is a wreck. The light in the screenshot gives the canvas a pink cast. Check apparent colors against the material before describing the object itself.

In build 27322019, follow the MeshFilter and MeshRenderer references of `SM_Prop_Shipwreck_01_Sails`, `_02_Sails` and `_03_Sails` in `Scenes/Glowmere.unity`. All three renderers use `PolygonPirates_Material_01_A`, with white multiplicative tint, zero emission and an untransformed main texture (`Texture2D/Texture_01_A.png`, GUID `24b9be803cd25f446a4c1968c15d7c5b`). For this export, UV0 is a pair of half floats at byte 28 of each 32-byte vertex. Sample at (u, 1 − v) in the PNG. The sail vertices and triangle centroids all sample RGB (192, 175, 151). This is the base color before scene lighting.

## Tracing the three encounter articles

Read both the trigger and the response. Join by character key and scene before quoting a speaker. For a character reminiscing elsewhere, name that place. Check quest descriptions separately from turn-in dialogue so a later revelation does not become knowledge the speaker already has at the beginning.

- Vitheo's Rest. In BloomingSepulcher, the three characters whose keys start with `character:fernalla's wish - ` are separate memories. The first introduces herself at index 0. The second names Balaste as Vitheo's dearest friend at index 1. The third cannot remember her reason for grieving Elwio. Read quest_variants for A Dying Wish parts 1–4, including dialog_on_success for part 3, before describing his role. The shared line of Pamia, Oarik and Balaste is in characters.aggro_msg. It supplies no cause for the repetition.
- In the tomb, use `character:vithean energy:vitheosend:458.45:14.75:323.47`, dialogue index 1. Its keyword is fernalla and its answer names Vitheo. The Soluna placement has a different keyword. Recheck this unusual pairing on the next export.
- Shivering Step. The Gatekeeper, Curator, Crankles and Jack speak at index 0 on ShiveringStep. Kio's remark about the sea belongs to Stowaway. Check ShiverEvent.cs against the spawn requirements and the walkthrough maps. Find The Hider, Warming the Isle and Changing the Lighthouse govern different encounters. The island map spans multiple states.
- Plane of the Willow. Charlotte Darmask speaks at index 1 in FernallaField in response to Fernalla. Attribute the account of the gate to her. Compare the ALostSoul entry in books, page 10 with The Lost Soul Pt. 3 and the fishing location. The author's conjecture about the fate of the gift is a clue. The two siblings' history also appears in SivakayaAndBrax pages 16–17.

## Checking scene objects on build 27322019

Match the spawn and the object in world space. In the exported Unity scene join GameObject names to Transform records. Apply scale, rotation and translation up the parent chain before comparing X, Y and Z. Check the floor and approach in a wide view. A reused model can identify a prop. Establish the building’s purpose separately with dialogue, triggers or a written source.

- In SaltedStrand, `stoneHouse1` at X 457, Z 98 contains the Mathers at X 459, Z 96 and X 458, Z 100. The exterior has dormers and a chimney. Brice drops The Mathers Note. The church achievement trigger is at X 673, Z 338. Its statue is at X 735, Z 338 and the lectern at X 764, Z 277. Compare Yarren’s account of Brice’s discovery with the Old Church Key and the four Chapters of Descent drop tables. The church courtyard lies beyond the doors near X 781. Preserve both character anchors under Stone_house. The former Church bookmark now points to the quest directions.
- In Tutorial, `oven1` at X 109, Z 161 stands behind Failed Cremation at X 109, Z 157. The model establishes the shape of the oven. It does not establish a working crafting station. The coal description identifies it as fuel. Check Woe and Mourning against Broken Key Blade and Broken Key Bow. The Ghostly Key recipe also needs Aetheria and Iron Ore. Plaxitheris drops the mold outside the tomb. The Torn Note names Omen Marrow. The opening draws on Jan Yarrow, Timothy Allorn and Stalzo.
- The Birth of Port Azure describes a partial collapse and explicitly questions the prisoner story. Attribute the account of people buried alive to Hauck.
- Check alternate occupants against the same spawn point. In Brake a cub can replace Grizzlepaw and a drone can replace Tinkles. Gort shares a placement with two kinds of skeleton in Hidden. Acceptor and Ecclesiarch each share a separate placement with ordinary worshippers.

## Roads from Port Azure

- Faerie’s Brake uses Torin Much’s directions and his follow-up on writing about treasure, plus Elizah Vernor’s sighting and her account of the withdrawn patrols. Use the spelling Bassalt Vallano from the display name. The internal key spells it valanno. The two Hidden Hills records share the South Erenshor Road label. The second trigger at Y −380 has no verified surface approach. Keep its exact key in the unverified list. The ordinary road is at X 211, Z 524.
- Blacksalt Strand uses the SaltedStrand dialogue for Gary Truoe, Annaleigh Hephan, Gordon Iverson, Tobin Franklin and Felthir Bumbers. The older table calls Felthir Jumbers. Brice and Cyndreela share the stone house on the coast. Use one house landmark and retain both character links and old anchors. The encounter overrides in mapping.json keep their single placements from promoting them to bosses. Regenerate the roster, Explorer index, links and both character pages together. Use the quest objective for the first passages. Acceptor and Ecclesiarch each have a 20% placement chance. Compare Acceptor with the pale Acolytes and Ecclesiarch with the Prioress. The accepted frames show both rare spawns separately.
- Acceptor, SaltedStrand.unity, world coordinates after parent transforms. Spawn Point (62) is at X 740.17, Z 338.07. SM_Env_Statue_03 is at X 735.07, Z 338.22 on SM_Prop_Statue_Plinth_05. The benches are at X 743. The rare23SaltedStrand11 front capture (02, camera X 736.37) faces away from the statue. Frame 00 shows its base and the wood floor. [KingKoalas identified it as Sivakaya](https://erenshor.wiki.gg/wiki/Acceptor?diff=13996&oldid=11300) on 8 December 2024. Preserve that reading with a qualifier.
- SaltedStrand object 111, MeshFilter 3530, renderer 2509, combined mesh GUID 2bc4293badee20446a6c03bd45896e2c, submesh 12. The geometry shows a hooded, winged figure with a sword. The [Sivakaya article](https://erenshor.wiki.gg/wiki/Sivakaya) illustrates a different statue. The Old Church Key's item lore mentions fading Sivakayan runes. Chapters of Descent, Passage 3 calls her transformation an ascension and opposes the Wisp. SivakayaAndBrax page 12 describes worship in dark churches in general. These sources support the church's association with Sivakaya without explicitly naming the sculpture.
- The cellar opening follows Hauck’s account and the combat line for character:lost king's guard in Undercity. The Aged Interrogation Note belongs with the prisoners and page four with the torturer. Check the cross-zone objectives for lostcellarintel and thelostsoul in Quest areas.
- Keep the illustrated community maps FaeriesBrakeMap.jpg and LostCellarMap.jpg alongside the north-up maps. The three new opening pictures replace two overview crops and an interior view in the local articles only. The older images remain available. No original file was overwritten.

## Public revision review

The original six lists were checked against eligible character placements. Preserve the city districts, dock and village groups, route notes, history, ferry requirements and the Grotto secret. The Port Azure roster now uses Cerynth Duskveil in place of Cerynth Songshade. The export places Spark Beetles in the Brake and cellar, with no eligible city placement. Occuphage is accessible through the island lighthouse and appears in the Island Tomb roster. Confirm those differences with contributors before publication. The older Island Tomb map was commented out in the public source. Keep that decision pending a new route check.

The three later pilots retain the event phases, raid roles and tomb wings. Keep Vitheo’s existing opening. All five downstream passages were prepared from matching local and public page texts. The guardian’s line comes from its combat message. Xjeris and the shell use the raid encounter and aura data. Alice’s greeting and the original quest steps describe the pier, lighthouse and belt.

## Link and route checks on build 27322019

- Compare the generated Acolyte and Prioress drop tables for Chapters of Descent 1 and 2. Acceptor drops 3. Ecclesiarch has a 4.6% chance for 4 and Lazalith drops it at 100% when eligible. Keep the inventory restrictions with the drop rates. The house where Brice drops The Mathers Note is separate from the church.
- For The Lost Soul, compare the captain in The Bonepits, Spectral Torturer and Ghostly Captain with Faded Entry pages 1, 4 and 7 respectively. Darkwarden Ilyth drops Note from Eldoth (item:gen - ilyth's note). A Note from Eldoth is a different item.
- Usable zone_line_connections from Stowaway land in Tutorial at X/Z −75/151, −217/98 and 189/44. The two return triggers are at 198/46 and −216/120. The north-up map places Mourning above Woe. A direction from “the entrance” misses the other approaches.
- In Azure the triggers at 35/315 and 207/334 land in VitheosEnd at 168/526 and 168/322. Keep the separate lighthouse approach. For the Lost Cellar use Hauck’s dig site to orient readers approaching the gate from either direction. These are map and export checks. Confirm the actual walks in play.

## Dialogue and quest link review

- For Stowaway’s Step and the tomb, compare Timothy Allorn 2–3 and Stalzo 0. For Shivering Step use Gatekeeper 0. In Hidden Hills, Finkle Maplebottom 0–2 explains his plans to collect. William Cardigo 0–2 describes the supply route in The Bonepits.
- Valrae Cleary 0–3 gives the advice about roads and the errands in Faerie’s Brake. Compare Gary Truoe 0–1 and Annaleigh Hephan 0–2 on Blacksalt Strand. For the road to Port Azure check Elizah Vernor 0–1 and Torin Much.
- In the Plane of the Willow compare Charlotte Darmask 1–2 and ALostSoul 10. Keep the account of the burial attributed to its speaker.
- In Vitheo’s Rest link each part of A Dying Wish to its numbered quest page. The old quest title with part fragments redirects readers to the first quest. Test the prose links separately from the generated quest list.

### Jaws of Sivakaya and the Blacksalt church

- Compare the actual mesh references. Both Jaws MemoryStatue objects (390 and 3403, NPC name A Memory of Sivakaya) and the two statues 472 and 552 use SM_Env_Statue_03, GUID cff946d03059a7e47b6a698ddbb8cda3. The hooded figure holds a sword. All 8,943 indexed vertex positions match the Blacksalt church submesh within 0.0001 world units after applying the church transform. This supports the player's identification. Reuse alone cannot establish what every instance represents.
- She Sees You refers to a different statue. Follow SivTorchLight.Eye1 and Eye2 to objects 3424 and 3425 and their parent 445. The object name ends in 02, but its MeshFilter uses SM_Env_Statue_01 (d02daffb15141904fb3fbace86e545fb), a winged figure carrying a scythe. JawsSeen.asset explicitly names Sivakaya. The gaze trigger completes JAWSSEEN and removes the wall. It checks player presence, independently of the candle.
- MemorySphere.cs shows the ghost while the player is in range with the Nighthollow Candle in inventory. Both triggers reference the lit candle, GUID 0681bcf14d46615469b99c447cb616d4. The memory at X 1184, Z 235 tells the player to let the guardian gaze upon them. The one at X 1408, Z 109 asks who granted Sivakaya her ascension. Keep their hints separate.
- Compare Larviso Poltir's suspicion that the skull cave was a Sivakayan church with the Nighthollow Candle item lore and SivakayaAndBrax pages 14–15. Brax gave Eldrin Shadowmire the candle to illuminate memories and help the Wisp reverse the corruption. Chapters of Descent, Passage 3 calls that aim treachery and names Azynthi. Preserve these different viewpoints.
