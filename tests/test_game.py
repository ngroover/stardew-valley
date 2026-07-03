"""Tests for the game engine rules."""

import unittest
from collections import Counter

from stardew_sim import data
from stardew_sim.game import Game, GameResult, ITEM_PRICES
from stardew_sim.models import Action, EventCard, Profession, Season, Villager


def make_game(players=("Ann", "Bob"), seed=7):
    return Game(list(players), seed=seed)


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

    def test_seeded_games_are_reproducible(self):
        goals_a = Game(["A"], seed=123).goals
        goals_b = Game(["A"], seed=123).goals
        self.assertEqual(goals_a, goals_b)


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

    def test_crops_wilt_at_season_change(self):
        game = self.game
        game.seeds["Cauliflower"] = 1
        game.perform(self.player, Action("plant", "Cauliflower"))
        game.round_in_season = data.ROUNDS_PER_SEASON
        game.end_round()
        self.assertIs(game.season, Season.SUMMER)
        self.assertEqual(len(game.plots), 0)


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
        game.perform(game.players[0], Action("fish", "Pufferfish"))
        self.assertEqual(game.inventory["Pufferfish"], 0)

    def test_storm_blocks_fishing(self):
        force_event(self.game, "no_fishing")
        kinds = {a.kind for a in self.game.available_actions(self.game.players[0])}
        self.assertNotIn("fish", kinds)
        message = self.game.perform(self.game.players[0], Action("fish", "Sardine"))
        self.assertIn("storm", message)
        self.assertEqual(self.game.inventory["Sardine"], 0)

    def test_mining_success_descends_and_finds_tier_mineral(self):
        game = self.game
        game.rng = _ForcedRollRandom(6)
        game.perform(game.players[0], Action("mine"))
        self.assertEqual(game.mine_depth, 1)
        self.assertEqual(game.inventory["Quartz"], 1)
        game.mine_depth = 6  # next success reaches diamond depth
        game.perform(game.players[0], Action("mine"))
        self.assertEqual(game.inventory["Diamond"], 1)

    def test_mining_middling_roll_earns_stone_gold(self):
        game = self.game
        game.rng = _ForcedRollRandom(3)
        gold_before = game.gold
        game.perform(game.players[0], Action("mine"))
        self.assertEqual(game.gold, gold_before + data.STONE_PRICE)
        self.assertEqual(game.mine_depth, 0)

    def test_luck_event_boosts_rolls(self):
        game = self.game
        force_event(game, "luck")
        game.rng = _ForcedRollRandom(2)  # 2 + luck 1 = 3, enough for a Sardine
        game.perform(game.players[0], Action("fish", "Sardine"))
        self.assertEqual(game.inventory["Sardine"], 1)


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
        self.game.perform(self.player, Action("befriend", "Robin"))
        robin = next(v for v in self.game.villagers if v.name == "Robin")
        self.assertEqual(robin.hearts, 2)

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

    def test_selling_earns_listed_price(self):
        game = self.game
        game.inventory["Melon"] = 2
        gold_before = game.gold
        game.perform(self.player, Action("sell", "Melon"))
        self.assertEqual(game.gold, gold_before + 2 * ITEM_PRICES["Melon"])
        self.assertEqual(game.stats["gold_earned"], 2 * ITEM_PRICES["Melon"])
        self.assertEqual(game.inventory["Melon"], 0)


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
        fish_bundle = next(b for b in game.bundles if b.name == "Fish Bundle")
        self.assertIn("Sardine", fish_bundle.donated)
        self.assertEqual(game.inventory["Sardine"], 0)

    def test_donating_unneeded_item_does_nothing(self):
        game = self.game
        game.inventory["Sardine"] = 2
        game.perform(self.player, Action("donate", "Sardine"))
        game.perform(self.player, Action("donate", "Sardine"))
        self.assertEqual(game.inventory["Sardine"], 1)  # second donation refused

    def test_win_when_bundles_and_goals_complete(self):
        game = self.game
        for bundle in game.bundles:
            bundle.donated = Counter(bundle.required)
        for goal in game.goals:
            if goal.metric == "mine_depth":
                game.mine_depth = goal.target
            elif goal.metric == "total_hearts":
                game.villagers[0].hearts = 4
                game.villagers[1].hearts = 4
            elif goal.metric == "animals_owned":
                game.animals = [data.ANIMALS["Chicken"]] * goal.target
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

    def test_every_bundle_item_has_a_price(self):
        for bundle in self.game.bundles:
            for item in bundle.required:
                self.assertIn(item, ITEM_PRICES)


class _ForcedRollRandom:
    """Stub RNG returning a fixed die roll."""

    def __init__(self, roll):
        self.roll = roll

    def randint(self, a, b):
        return self.roll

    def choice(self, seq):
        return seq[0]


class _ForcedChoiceRandom:
    """Stub RNG whose choice() picks the item with the given name."""

    def __init__(self, name):
        self.name = name

    def choice(self, seq):
        return next(item for item in seq if getattr(item, "name", item) == self.name)

    def randint(self, a, b):
        return a


if __name__ == "__main__":
    unittest.main()
