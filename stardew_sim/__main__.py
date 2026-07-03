"""Command-line entry point: python -m stardew_sim {play,demo,simulate}"""

from __future__ import annotations

import argparse

from .bot import play_game, simulate
from .cli import play_interactive
from .game import Game, GameResult


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="stardew_sim", description="Stardew Valley board game simulator"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_play = sub.add_parser("play", help="play an interactive game")
    p_play.add_argument("--players", type=int, default=2, choices=range(1, 5))
    p_play.add_argument("--seed", type=int, default=None)

    p_demo = sub.add_parser("demo", help="watch the bot play one full game")
    p_demo.add_argument("--players", type=int, default=2, choices=range(1, 5))
    p_demo.add_argument("--seed", type=int, default=None)

    p_sim = sub.add_parser("simulate", help="run many bot games and report win rates")
    p_sim.add_argument("--games", type=int, default=200)
    p_sim.add_argument("--players", type=int, default=2, choices=range(1, 5))
    p_sim.add_argument("--seed", type=int, default=None)

    args = parser.parse_args()

    if args.command == "play":
        play_interactive(args.players, seed=args.seed)
    elif args.command == "demo":
        names = [f"Farmer {i + 1}" for i in range(args.players)]
        game = Game(names, seed=args.seed)
        play_game(game)
        print("\n".join(game.log))
        print(f"\nResult after {game.round_number} rounds: {game.result.value}")
    elif args.command == "simulate":
        report = simulate(args.games, num_players=args.players, seed=args.seed)
        print(f"Simulated {report.games} games with {args.players} player(s):")
        for result in GameResult:
            count = report.outcomes.get(result, 0)
            print(f"  {result.name:<10} {count:>5}  ({count / report.games:6.1%})")
        from . import data

        goals = data.GOALS_BY_PLAYERS[args.players]
        dealt = data.BUNDLES_DEALT_BY_PLAYERS[args.players]
        print(f"  Average bundles completed: {report.total_bundles / report.games:.1f}/{dealt}")
        print(f"  Average goals met:         {report.total_goals / report.games:.1f}/{goals}")


if __name__ == "__main__":
    main()
