# Sources for the two zone articles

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
