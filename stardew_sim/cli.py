"""Interactive command-line interface for playing the game."""

from __future__ import annotations

from collections import Counter

from . import data
from .game import Game
from .models import Player

DIVIDER = "=" * 62


def print_status(game: Game) -> None:
    print(DIVIDER)
    print(
        f"  {game.season.value}, week {game.round_in_season}/{data.ROUNDS_PER_SEASON}"
        f"   |   Gold: {game.gold}g   |   Joja track: "
        f"{game.joja}/{data.JOJA_TRACK_LENGTH}"
    )
    if game.event:
        print(f"  Event: {game.event.name} — {game.event.description}")
    print(DIVIDER)

    print("  Community Center bundles:")
    room_shown = None
    for bundle in game.bundles:
        if bundle.room != room_shown:
            room_shown = bundle.room
            print(f"    {room_shown}:")
        if bundle.complete:
            print(f"      [DONE] {bundle.name}")
        else:
            need = Counter(bundle.missing)
            listing = ", ".join(
                f"{n}x {item}" if n > 1 else item for item, n in need.items()
            )
            print(f"      [    ] {bundle.name}: needs {listing}")

    print("  Grandpa's goals:")
    for goal in game.goals:
        mark = "DONE" if game.goal_met(goal) else f"{game.metric_value(goal.metric)}/{goal.target}"
        print(f"    [{mark:>4}] {goal.description}")

    if game.plots:
        crops = ", ".join(
            f"{p.crop.name}({'ready' if p.ready else f'{p.growth}/{p.crop.growth_rounds}'}"
            f"{', watered' if p.watered and not p.ready else ''})"
            for p in game.plots
        )
        print(f"  Farm plots ({len(game.plots)}/{game.farm_plots}): {crops}")
    if game.animals:
        print(f"  Animals: {', '.join(a.name for a in game.animals)}")
    if game.trees:
        orchard = ", ".join(
            f"{t.tree.name}"
            + ("" if t.mature else f" (sapling {t.growth}/{t.MATURE_ROUNDS})")
            for t in game.trees
        )
        print(f"  Orchard: {orchard}")
    held = {k: v for k, v in sorted(game.inventory.items()) if v > 0}
    if held:
        print(f"  Inventory: {', '.join(f'{v}x {k}' for k, v in held.items())}")
    if game.seeds.total():
        print(
            "  Seeds: "
            + ", ".join(f"{v}x {k}" for k, v in sorted(game.seeds.items()) if v > 0)
        )
    print(DIVIDER)


def prompt_action(game: Game, player: Player, remaining: int) -> bool:
    """Prompt for and perform one action; return True if it used an action point."""
    actions = game.available_actions(player)
    print(
        f"\n{player.name} the {player.profession.value} "
        f"({remaining} action{'s' if remaining != 1 else ''} left):"
    )
    for i, action in enumerate(actions, 1):
        print(f"  {i:>2}. {action}")
    while True:
        raw = input("Choose an action number (or 'q' to quit): ").strip().lower()
        if raw == "q":
            raise KeyboardInterrupt
        if raw.isdigit() and 1 <= int(raw) <= len(actions):
            action = actions[int(raw) - 1]
            break
        print("  Please enter a valid number.")
    message = game.perform(player, action)
    print(f"  -> {player.name} {message}")
    return not action.free


def play_interactive(num_players: int, seed: int | None = None) -> Game:
    names = []
    for i in range(num_players):
        name = input(f"Name for farmer {i + 1} (blank for default): ").strip()
        names.append(name or f"Farmer {i + 1}")
    game = Game(names, seed=seed)

    print("\nWelcome to Stardew Valley! Work together to complete every bundle")
    print("and all of Grandpa's goals before Joja takes over or winter ends.\n")
    for player in game.players:
        print(f"  {player.name} is the {player.profession.value}.")

    try:
        while not game.over:
            print(f"\n{game.start_round()}")
            if game.over:
                break
            for player in game.players:
                spent = 0
                while spent < game.actions_per_turn and not game.over:
                    print_status(game)
                    if prompt_action(game, player, game.actions_per_turn - spent):
                        spent += 1
                if game.over:
                    break
            game.end_round()
    except (KeyboardInterrupt, EOFError):
        print("\nGame abandoned. The valley will remember you.")
        return game

    print(f"\n{DIVIDER}\n  {game.result.value}\n{DIVIDER}")
    return game
