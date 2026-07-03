"""Tests for the game engine rules."""

import unittest
from collections import Counter

from stardew_sim import data
from stardew_sim.game import Game, GameResult, ITEM_PRICES
from stardew_sim.models import (
    Action,
    EventCard,
    PlantedTree,
    Profession,
    Season,
    Villager,
)


def make_game(players=("Ann", "Bob"), seed=7):
    game = Game(list(players), seed=seed)
    # Rule tests need specific bundles present, so pin the full set rather
    # than relying on the random deal.
    game.bundles = data.make_bundles()
    return game


def force_event(game, effect, name="Test Event"):
    game.event = EventCard(name, "forced by test", effect)


class TestSetup(unittest.TestCase):
    def test_player_count_validation(self):
        with self.assertRaises(ValueError):
            Game([])
        with self.assertRaises(ValueError):
            Game([f"P{i}" for i in range(5)])

    def test_professions_assigned_in_order(self):
        game = Game(["A", "B", "C", "D"])
        self.assertEqual(
            [p.profession for p in game.players],
            [Profession.FARMER, Profession.FISHER, Profession.MINER, Profession.FORAGER],
        )

    def test_setup_draws_distinct_goals_scaled_by_players(self):
        for count in range(1, 5):
            game = Game([f"P{i}" for i in range(count)], seed=1)
            expected = data.GOALS_BY_PLAYERS[count]
            self.assertEqual(len(game.goals), expected)
            self.assertEqual(len({g.metric for g in game.goals}), expected)

    def test_bundles_dealt_by_player_count(self):
        for count in range(1, 5):
            game = Game([f"P{i}" for i in range(count)], seed=1)
            self.assertEqual(len(game.bundles), data.BUNDLES_DEALT_BY_PLAYERS[count])

    def test_seeded_games_are_reproducible(self):
        game_a, game_b = Game(["A"], seed=123), Game(["A"], seed=123)
        self.assertEqual(game_a.goals, game_b.goals)
        self.assertEqual(
            [b.name for b in game_a.bundles], [b.name for b in game_b.bundles]
        )


class TestFarming(unittest.TestCase):
    def setUp(self):
        self.game = make_game()
        self.game.start_round()
        force_event(self.game, "none")
        self.player = self.game.players[1]  # the Fisher: no harvest bonus

    def test_buy_plant_water_grow_harvest(self):
        game, player = self.game, self.player
        game.gold = 100
        game.perform(player, Action("buy_seed", "Parsnip"))
        self.assertGreater(game.seeds["Parsnip"], 0)
        game.perform(player, Action("plant", "Parsnip"))
        planted = len(game.plots)
        self.assertGreater(planted, 0)
        game.perform(player, Action("water"))
        self.assertTrue(all(p.watered for p in game.plots))
        game.end_round()
        self.assertTrue(all(p.ready for p in game.plots))  # parsnips grow in 1 round
        game.start_round()
        force_event(game, "none")
        game.perform(player, Action("harvest"))
        self.assertEqual(game.inventory["Parsnip"], planted)
        self.assertEqual(game.stats["crops_harvested"], planted)
        self.assertEqual(len(game.plots), 0)

    def test_unwatered_crops_do_not_grow(self):
        game = self.game
        game.seeds["Parsnip"] = 1
        game.perform(self.player, Action("plant", "Parsnip"))
        game.end_round()
        self.assertEqual(game.plots[0].growth, 0)

    def test_rain_waters_all_crops(self):
        game = self.game
        game.seeds["Parsnip"] = 1
        game.perform(self.player, Action("plant", "Parsnip"))
        game.end_round()
        game.rng = _ForcedChoiceRandom("Rain")
        game.start_round()
        self.assertTrue(game.plots[0].watered)

    def test_cannot_plant_out_of_season(self):
        game = self.game
        game.seeds["Pumpkin"] = 1  # a Fall crop, but it's Spring
        game.perform(self.player, Action("plant", "Pumpkin"))
        self.assertEqual(len(game.plots), 0)
        self.assertEqual(game.seeds["Pumpkin"], 1)

    def test_plot_capacity_is_enforced(self):
        game = self.game
        game.seeds["Parsnip"] = game.farm_plots + 5
        game.perform(self.player, Action("plant", "Parsnip"))
        self.assertEqual(len(game.plots), game.farm_plots)
        self.assertEqual(game.seeds["Parsnip"], 5)

    def test_farmer_harvest_bonus(self):
        game = self.game
        farmer = game.players[0]
        self.assertIs(farmer.profession, Profession.FARMER)
        game.seeds["Parsnip"] = 2
        game.perform(farmer, Action("plant", "Parsnip"))
        for plant in game.plots:
            plant.growth = plant.crop.growth_rounds
        game.perform(farmer, Action("harvest"))
        self.assertEqual(game.inventory["Parsnip"], 3)  # 2 planted + 1 bonus

    def test_single_season_crops_wilt_at_season_change(self):
        game = self.game
        game.seeds["Cauliflower"] = 1
        game.perform(self.player, Action("plant", "Cauliflower"))
        game.round_in_season = data.ROUNDS_PER_SEASON
        game.end_round()
        self.assertIs(game.season, Season.SUMMER)
        self.assertEqual(len(game.plots), 0)

    def test_multi_season_crops_survive_season_change(self):
        game = self.game
        game.season_index = 1  # Summer
        game.seeds["Corn"] = 1  # Corn grows in Summer and Fall
        game.perform(self.player, Action("plant", "Corn"))
        game.round_in_season = data.ROUNDS_PER_SEASON
        game.end_round()
        self.assertIs(game.season, Season.FALL)
        self.assertEqual(len(game.plots), 1)

    def test_fairy_event_matures_a_crop(self):
        game = self.game
        game.seeds["Cauliflower"] = 1
        game.perform(self.player, Action("plant", "Cauliflower"))
        game.rng = _ForcedChoiceRandom("Crop Fairy")
        game.start_round()
        self.assertTrue(game.plots[0].ready)


class TestFishingAndMining(unittest.TestCase):
    def setUp(self):
        self.game = make_game()
        self.game.start_round()
        force_event(self.game, "none")

    def test_fisher_bonus_applies(self):
        fisher = self.game.players[1]
        self.assertIs(fisher.profession, Profession.FISHER)
        self.assertEqual(fisher.fishing_bonus, 2)
        self.assertEqual(self.game.players[0].fishing_bonus, 0)

    def test_successful_catch_adds_fish(self):
        game = self.game
        game.rng = _ForcedRollRandom(6)
        game.perform(game.players[0], Action("fish", "Sardine"))
        self.assertEqual(game.inventory["Sardine"], 1)
        self.assertEqual(game.stats["fish_caught"], 1)

    def test_failed_catch_adds_nothing(self):
        game = self.game
        game.rng = _ForcedRollRandom(1)
        game.perform(game.players[0], Action("fish", "Catfish"))
        self.assertEqual(game.inventory["Catfish"], 0)

    def test_out_of_season_fish_cannot_be_caught(self):
        game = self.game  # it is Spring; Pufferfish is Summer-only
        offered = {a.target for a in game.available_actions(game.players[0]) if a.kind == "fish"}
        self.assertNotIn("Pufferfish", offered)
        self.assertIn("Sardine", offered)
        game.rng = _ForcedRollRandom(6)
        message = game.perform(game.players[0], Action("fish", "Pufferfish"))
        self.assertIn("can't catch", message)
        self.assertEqual(game.inventory["Pufferfish"], 0)

    def test_storm_blocks_fishing(self):
        force_event(self.game, "no_fishing")
        kinds = {a.kind for a in self.game.available_actions(self.game.players[0])}
        self.assertNotIn("fish", kinds)
        message = self.game.perform(self.game.players[0], Action("fish", "Sardine"))
        self.assertIn("storm", message)
        self.assertEqual(self.game.inventory["Sardine"], 0)

    def test_mining_success_descends_and_finds_loot(self):
        game = self.game
        game.rng = _ForcedRollRandom(6)
        game.perform(game.players[0], Action("mine", "Quartz"))
        self.assertEqual(game.mine_depth, 1)
        self.assertEqual(game.inventory["Quartz"], 1)
        self.assertEqual(game.stats["minerals_found"], 1)

    def test_mining_untargeted_takes_best_value_loot(self):
        game = self.game
        game.mine_depth = 9
        game.rng = _ForcedRollRandom(6)
        game.perform(game.players[0], Action("mine"))
        self.assertEqual(game.mine_depth, 10)
        self.assertEqual(game.inventory["Diamond"], 1)  # best value at level 10

    def test_mining_locked_target_falls_back(self):
        game = self.game
        game.rng = _ForcedRollRandom(6)
        game.perform(game.players[0], Action("mine", "Diamond"))  # needs level 10
        self.assertEqual(game.inventory["Diamond"], 0)
        self.assertEqual(game.inventory["Quartz"], 1)  # best available at level 1

    def test_mining_middling_roll_earns_stone_gold(self):
        game = self.game
        game.rng = _ForcedRollRandom(3)
        gold_before = game.gold
        game.perform(game.players[0], Action("mine"))
        self.assertEqual(game.gold, gold_before + data.STONE_PRICE)
        self.assertEqual(game.mine_depth, 0)

    def test_hunting_requires_entering_the_mines(self):
        game = self.game
        game.rng = _ForcedRollRandom(6)
        message = game.perform(game.players[0], Action("hunt", "Slime"))
        self.assertIn("must enter the mines", message)
        game.mine_depth = 1
        game.perform(game.players[0], Action("hunt", "Slime"))
        self.assertEqual(game.inventory["Slime"], 1)
        self.assertEqual(game.stats["monster_loot_found"], 1)

    def test_luck_event_boosts_rolls(self):
        game = self.game
        force_event(game, "luck")
        game.rng = _ForcedRollRandom(2)  # 2 + luck 1 = 3, enough for a Sardine
        game.perform(game.players[0], Action("fish", "Sardine"))
        self.assertEqual(game.inventory["Sardine"], 1)

    def test_meteorite_event_boosts_mining(self):
        game = self.game
        force_event(game, "meteorite")
        game.rng = _ForcedRollRandom(2)  # 2 + meteorite 2 = 4: success
        game.perform(game.players[0], Action("mine", "Quartz"))
        self.assertEqual(game.mine_depth, 1)

    def test_events_are_seasonal(self):
        # Rain never appears in Winter; the Night Market only appears there.
        winter = {e.name for e in data.EVENT_DECK if not e.seasons or Season.WINTER in e.seasons}
        self.assertNotIn("Rain", winter)
        self.assertIn("Night Market", winter)
        spring = {e.name for e in data.EVENT_DECK if not e.seasons or Season.SPRING in e.seasons}
        self.assertIn("Rain", spring)
        self.assertNotIn("Night Market", spring)


class TestTownAndAnimals(unittest.TestCase):
    def setUp(self):
        self.game = make_game()
        self.game.start_round()
        force_event(self.game, "none")
        self.player = self.game.players[0]

    def test_befriend_gains_heart_up_to_cap(self):
        game, player = self.game, self.player
        for _ in range(Villager.MAX_HEARTS + 2):
            game.perform(player, Action("befriend", "Lewis"))
        lewis = next(v for v in game.villagers if v.name == "Lewis")
        self.assertEqual(lewis.hearts, Villager.MAX_HEARTS)
        self.assertEqual(game.metric_value("total_hearts"), Villager.MAX_HEARTS)

    def test_festival_doubles_hearts(self):
        force_event(self.game, "festival")
        self.game.perform(self.player, Action("befriend", "Abigail"))
        abigail = next(v for v in self.game.villagers if v.name == "Abigail")
        self.assertEqual(abigail.hearts, 2)

    def test_buy_and_tend_animals(self):
        game, player = self.game, self.player
        game.gold = 700
        game.perform(player, Action("buy_animal", "Chicken"))
        game.perform(player, Action("buy_animal", "Cow"))
        self.assertEqual(game.gold, 100)
        game.perform(player, Action("tend"))
        self.assertEqual(game.inventory["Egg"], 1)
        self.assertEqual(game.inventory["Milk"], 1)
        # tending twice in one round yields nothing extra
        game.perform(player, Action("tend"))
        self.assertEqual(game.inventory["Egg"], 1)

    def test_multi_product_animals(self):
        game = self.game
        game.gold = 1000
        game.perform(self.player, Action("buy_animal", "Duck"))
        game.perform(self.player, Action("buy_animal", "Rabbit"))
        game.perform(self.player, Action("tend"))
        for product in ("Duck Egg", "Duck Feather", "Wool", "Rabbit's Foot"):
            self.assertEqual(game.inventory[product], 1, product)

    def test_tapping_once_per_resin_per_week(self):
        game = self.game
        game.perform(self.player, Action("tap", "Maple Syrup"))
        self.assertEqual(game.inventory["Maple Syrup"], 1)
        game.perform(self.player, Action("tap", "Maple Syrup"))
        self.assertEqual(game.inventory["Maple Syrup"], 1)  # tappers empty
        game.perform(self.player, Action("tap", "Oak Resin"))
        self.assertEqual(game.inventory["Oak Resin"], 1)
        game.end_round()
        game.start_round()
        force_event(game, "none")
        game.perform(self.player, Action("tap", "Maple Syrup"))
        self.assertEqual(game.inventory["Maple Syrup"], 2)  # refilled weekly

    def test_sapling_matures_and_fruits_in_season(self):
        game = self.game  # it is Spring
        game.gold = 300
        game.perform(self.player, Action("buy_sapling", "Cherry"))
        self.assertEqual(len(game.trees), 1)
        for _ in range(PlantedTree.MATURE_ROUNDS):
            self.assertEqual(game.ripe_trees(), [])
            game.end_round()
            game.start_round()
            force_event(game, "none")
        self.assertTrue(game.trees[0].mature)
        self.assertEqual(len(game.ripe_trees()), 1)  # Cherry fruits in Spring
        game.perform(self.player, Action("tend"))
        self.assertEqual(game.inventory["Cherry"], 1)

    def test_out_of_season_trees_bear_no_fruit(self):
        game = self.game  # Spring: an Apple tree fruits in Fall
        game.trees = [PlantedTree(data.TREES["Apple"], growth=PlantedTree.MATURE_ROUNDS)]
        self.assertEqual(game.ripe_trees(), [])
        message = game.perform(self.player, Action("tend"))
        self.assertIn("no animals or ripe fruit trees", message)

    def test_orchard_capacity(self):
        game = self.game
        game.gold = 10000
        for _ in range(data.ORCHARD_LIMIT + 2):
            game.perform(self.player, Action("buy_sapling", "Cherry"))
        self.assertEqual(len(game.trees), data.ORCHARD_LIMIT)

    def test_traveling_cart_sells_any_seasons_forage(self):
        game = self.game  # it is Spring
        force_event(game, "cart")
        game.gold = 1000
        offered = {a.target for a in game.available_actions(self.player) if a.kind == "cart_buy"}
        self.assertIn("Winter Root", offered)  # out-of-season goods available
        gold_before = game.gold
        game.perform(self.player, Action("cart_buy", "Winter Root"))
        self.assertEqual(game.inventory["Winter Root"], 1)
        self.assertEqual(
            game.gold, gold_before - ITEM_PRICES["Winter Root"] * data.CART_MARKUP
        )

    def test_cart_closed_on_other_weeks(self):
        game = self.game
        force_event(game, "none")
        game.gold = 1000
        message = game.perform(self.player, Action("cart_buy", "Winter Root"))
        self.assertIn("isn't in the valley", message)
        self.assertEqual(game.inventory["Winter Root"], 0)

    def test_crafting_converts_ingredients(self):
        game = self.game
        game.inventory["Milk"] = 2
        game.perform(self.player, Action("craft", "Cheese"))
        self.assertEqual(game.inventory["Cheese"], 2)
        self.assertEqual(game.inventory["Milk"], 0)
        self.assertEqual(game.stats["goods_crafted"], 2)

    def test_smelting_ore_into_bars(self):
        game = self.game
        game.inventory["Gold Ore"] = 1
        game.perform(self.player, Action("craft", "Gold Bar"))
        self.assertEqual(game.inventory["Gold Bar"], 1)
        self.assertEqual(game.inventory["Gold Ore"], 0)

    def test_crafting_without_ingredients_does_nothing(self):
        game = self.game
        message = game.perform(self.player, Action("craft", "Cheese"))
        self.assertIn("has no Milk", message)
        self.assertEqual(game.inventory["Cheese"], 0)

    def test_craft_actions_offered_only_with_ingredients(self):
        game = self.game
        offered = {a.target for a in game.available_actions(self.player) if a.kind == "craft"}
        self.assertEqual(offered, set())
        game.inventory["Wool"] = 1
        offered = {a.target for a in game.available_actions(self.player) if a.kind == "craft"}
        self.assertEqual(offered, {"Cloth"})

    def test_recipe_outputs_are_priced_above_inputs(self):
        for output, (ingredient, price) in data.RECIPES.items():
            self.assertGreater(price, ITEM_PRICES[ingredient], output)

    def test_selling_earns_listed_price(self):
        game = self.game
        game.inventory["Melon"] = 2
        gold_before = game.gold
        game.perform(self.player, Action("sell", "Melon"))
        self.assertEqual(game.gold, gold_before + 2 * ITEM_PRICES["Melon"])
        self.assertEqual(game.stats["gold_earned"], 2 * ITEM_PRICES["Melon"])
        self.assertEqual(game.inventory["Melon"], 0)

    def test_night_market_boosts_sales(self):
        game = self.game
        force_event(game, "market")
        game.inventory["Melon"] = 1
        gold_before = game.gold
        game.perform(self.player, Action("sell", "Melon"))
        expected = ITEM_PRICES["Melon"] + ITEM_PRICES["Melon"] // 2
        self.assertEqual(game.gold, gold_before + expected)


class TestBundlesAndEndings(unittest.TestCase):
    def setUp(self):
        self.game = make_game()
        self.game.start_round()
        force_event(self.game, "none")
        self.player = self.game.players[0]

    def test_donation_fills_bundle(self):
        game = self.game
        game.inventory["Sardine"] = 1
        game.perform(self.player, Action("donate", "Sardine"))
        bundle = next(b for b in game.bundles if b.name == "Ocean Fish Bundle")
        self.assertEqual(bundle.donated["Sardine"], 1)
        self.assertEqual(game.inventory["Sardine"], 0)

    def test_donating_unneeded_item_does_nothing(self):
        game = self.game
        game.inventory["Sardine"] = 2
        game.perform(self.player, Action("donate", "Sardine"))
        game.perform(self.player, Action("donate", "Sardine"))
        self.assertEqual(game.inventory["Sardine"], 1)  # second donation refused

    def test_vault_takes_gold_donations(self):
        game = self.game
        item = next(iter(data.VAULT_ITEMS))
        amount = data.VAULT_ITEMS[item]
        game.gold = amount - 1
        game.perform(self.player, Action("donate", item))
        self.assertEqual(game.gold, amount - 1)  # refused: can't afford
        game.gold = amount + 50
        game.perform(self.player, Action("donate", item))
        self.assertEqual(game.gold, 50)
        vault = next(b for b in game.bundles if b.name == "Vault Bundle")
        self.assertEqual(vault.donated[item], 1)

    def test_win_when_bundles_and_goals_complete(self):
        game = self.game
        for bundle in game.bundles:
            bundle.donated = Counter(bundle.required)
        for goal in game.goals:
            if goal.metric == "mine_depth":
                game.mine_depth = goal.target
            elif goal.metric == "total_hearts":
                for villager in game.villagers:
                    villager.hearts = Villager.MAX_HEARTS
            elif goal.metric == "animals_owned":
                game.animals = [data.ANIMALS["Chicken"]] * goal.target
            elif goal.metric == "trees_owned":
                game.trees = [PlantedTree(data.TREES["Apple"])] * goal.target
            else:
                game.stats[goal.metric] = goal.target
        game.perform(self.player, Action("pass"))
        self.assertIs(game.result, GameResult.WIN)

    def test_joja_track_loss(self):
        game = self.game
        game.joja = data.JOJA_TRACK_LENGTH - 1
        game.end_round()
        self.assertIs(game.result, GameResult.LOSS_JOJA)

    def test_time_runs_out_after_winter(self):
        game = self.game
        game.season_index = data.SEASONS_PER_GAME - 1
        game.round_in_season = data.ROUNDS_PER_SEASON
        game.end_round()
        self.assertIs(game.result, GameResult.LOSS_TIME)

    def test_every_bundle_item_is_obtainable(self):
        for bundle in data.make_bundles():
            for item in bundle.required:
                if item in data.VAULT_ITEMS:
                    continue  # gold donations have no sell price
                self.assertIn(item, ITEM_PRICES, f"{item} has no price")

    def test_bundle_fish_are_catchable_in_some_season(self):
        for bundle in data.make_bundles():
            for item in bundle.required:
                if item in data.FISH:
                    self.assertTrue(data.FISH[item].seasons)


class _ForcedRollRandom:
    """Stub RNG returning a fixed die roll."""

    def __init__(self, roll):
        self.roll = roll

    def randint(self, a, b):
        return self.roll

    def choice(self, seq):
        return seq[0]


class _ForcedChoiceRandom:
    """Stub RNG whose choice() picks the item with the given name (if present)."""

    def __init__(self, name):
        self.name = name

    def choice(self, seq):
        matches = [item for item in seq if getattr(item, "name", item) == self.name]
        return matches[0] if matches else seq[0]

    def randint(self, a, b):
        return a


if __name__ == "__main__":
    unittest.main()
