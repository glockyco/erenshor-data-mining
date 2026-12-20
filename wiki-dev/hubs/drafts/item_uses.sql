-- Run against the main export in read-only mode. These are review candidates.
-- Keep variants, recipes and door objects distinct. A required slot alone
-- does not establish a trade, a mandatory route or consumption.
WITH required AS (
    SELECT quest_variant_resource_name, item_stable_key, SUM(quantity) AS quantity
    FROM quest_required_items
    GROUP BY quest_variant_resource_name, item_stable_key
), materials AS (
    SELECT recipe_item_stable_key, material_item_stable_key, SUM(material_quantity) AS quantity
    FROM crafting_recipes
    GROUP BY recipe_item_stable_key, material_item_stable_key
), uses(item, relation, context, target, amount, evidence) AS (
    SELECT r.item_stable_key, 'quest requirement', v.resource_name, v.quest_stable_key, r.quantity, q.source_stable_key
    FROM required r
    JOIN quest_variants v ON v.resource_name = r.quest_variant_resource_name
    LEFT JOIN quest_routes q ON q.quest_stable_key = v.quest_stable_key
        AND q.variant_resource_name = v.resource_name AND q.phase = 'completion' AND q.method = 'item_turnin'
    UNION ALL
    SELECT material_item_stable_key, 'ingredient', m.recipe_item_stable_key, reward_item_stable_key, quantity,
           'reward slot ' || reward_slot
    FROM materials m LEFT JOIN crafting_rewards USING (recipe_item_stable_key)
    UNION ALL
    SELECT key_item_stable_key, 'door', scene, stable_key, NULL, NULL FROM doors WHERE key_item_stable_key IS NOT NULL
    UNION ALL
    SELECT input_item_stable_key, 'conversion', mechanic, output_item_stable_key, NULL, zone_stable_key FROM item_conversions
    UNION ALL
    SELECT source_item_stable_key, 'container', pool_stable_key, dropped_item_stable_key, NULL, drop_probability
    FROM item_drops
    UNION ALL
    SELECT stable_key, 'activation', NULL, item_effect_on_click_stable_key, NULL, 'disposable=' || disposable
    FROM items WHERE item_effect_on_click_stable_key IS NOT NULL
    UNION ALL
    SELECT stable_key, 'starts on read', NULL, assign_quest_on_read_stable_key, NULL, NULL
    FROM items WHERE assign_quest_on_read_stable_key IS NOT NULL
    UNION ALL
    SELECT stable_key, 'completes on read', NULL, complete_on_read_stable_key, NULL, NULL
    FROM items WHERE complete_on_read_stable_key IS NOT NULL
    UNION ALL
    SELECT stable_key, 'teaches spell', NULL, teach_spell_stable_key, NULL, NULL
    FROM items WHERE teach_spell_stable_key IS NOT NULL
    UNION ALL
    SELECT stable_key, 'teaches skill', NULL, teach_skill_stable_key, NULL, NULL
    FROM items WHERE teach_skill_stable_key IS NOT NULL
    UNION ALL
    SELECT stable_key, 'furniture set', NULL, NULL, NULL, resource_name FROM items WHERE furniture_set = 1
)
SELECT i.wiki_page_name AS article, u.*
FROM uses u LEFT JOIN items i ON i.stable_key = u.item
ORDER BY article, item, relation, context, target, evidence;
