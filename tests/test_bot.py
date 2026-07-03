"""Tests for the autoplay bot and simulation runner."""

import unittest

from stardew_sim import data
from stardew_sim.bot import choose_action, play_game, simulate
from stardew_sim.game import Game, GameResult


class TestBot(unittest.TestCase):
    def test_bot_always_finds_an_action(self):
        game = Game(["A", "B"], seed=1)
        game.start_round()
        for player in game.players:
            action = choose_action(game, player)
            self.assertIsNotNone(action)

    def test_bot_games_terminate(self):
        for seed in range(10):
            game = Game(["A", "B", "C"], seed=seed)
            result = play_game(game)
            self.assertIsInstance(result, GameResult)
            # a game can never exceed the full calendar
            max_rounds = data.SEASONS_PER_GAME * data.ROUNDS_PER_SEASON
            self.assertLessEqual(game.round_number, max_rounds)

    def test_bot_donates_needed_items(self):
        game = Game(["A", "B"], seed=3)
        play_game(game)
        donated = set().union(*(b.donated for b in game.bundles))
        self.assertGreater(len(donated), 0, "bot never donated anything")

    def test_simulation_report(self):
        report = simulate(20, num_players=2, seed=99)
        self.assertEqual(report.games, 20)
        self.assertEqual(sum(report.outcomes.values()), 20)
        self.assertGreaterEqual(report.win_rate, 0.0)
        self.assertLessEqual(report.win_rate, 1.0)

    def test_simulation_is_reproducible(self):
        a = simulate(15, num_players=2, seed=5)
        b = simulate(15, num_players=2, seed=5)
        self.assertEqual(a.outcomes, b.outcomes)


if __name__ == "__main__":
    unittest.main()
