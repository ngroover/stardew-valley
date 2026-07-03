"""A heuristic bot that plays the game, plus a Monte Carlo simulation runner.

The bot is deliberately simple: donate and sell for free, keep the farm
running, and send each farmer toward the work their profession is best at,
prioritising whatever the bundles and Grandpa's goals still need.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import data
from .game import Game, GameResult
from .models import Action, Player, Profession


def _index(actions: list[Action]) -> dict[tuple[str, str], Action]:
    return {(a.kind, a.target): a for a in actions}


def free_actions(game: Game, player: Player) -> list[Action]:
    """All free actions worth taking right now: donate what's needed, sell the rest."""
    available = [a for a in game.available_actions(player) if a.free]
    donations = [a for a in available if a.kind == "donate"]
    donated = {a.target for a in donations}
    # Selling a just-donated item's surplus happens on the next pass, once the
    # donation is recorded; only clearly-surplus items are sold this pass.
    sales = [a for a in available if a.kind == "sell" and a.target not in donated]
    return donations + sales


def choose_action(game: Game, player: Player) -> Action:
    """Pick the best non-free action for this player right now."""
    actions = _index(game.available_actions(player))

    def get(kind: str, target: str = "") -> Action | None:
        return actions.get((kind, target))

    # --- Farm upkeep first: dead crops help nobody.
    for kind in ("harvest", "water"):
        if action := get(kind):
            return action

    # Plant bundle crops before anything else, then any seeds we hold.
    crop_bundle_missing = _missing_bundle_items(game, kind="crop")
    for crop_name in sorted(
        (name for name in data.CROPS if game.seeds[name] > 0),
        key=lambda name: (name not in crop_bundle_missing, -data.CROPS[name].growth_rounds),
    ):
        if action := get("plant", crop_name):
            return action

    # Buy seeds for missing bundle crops that can still mature this season.
    # Buy only what the bundle still needs so one crop doesn't drain the
    # gold the others need.
    rounds_left = data.ROUNDS_PER_SEASON - game.round_in_season
    all_missing = [m for b in game.bundles for m in b.missing]
    for crop_name in sorted(
        crop_bundle_missing, key=lambda name: -data.CROPS[name].growth_rounds
    ):
        crop = data.CROPS[crop_name]
        pipeline = game.seeds[crop_name] + sum(
            1 for p in game.plots if p.crop.name == crop_name
        ) + game.inventory[crop_name]
        needed = all_missing.count(crop_name) - pipeline
        if (
            needed > 0
            and crop.season is game.season
            and crop.growth_rounds <= rounds_left
            and get("buy_seed", crop_name)
        ):
            return Action("buy_seed", crop_name, count=needed)

    # Animal bundle: buy the animals whose products we still need, and tend.
    animal_products_missing = _missing_bundle_items(game, kind="animal")
    owned_products = {animal.product for animal in game.animals}
    for animal in data.ANIMALS.values():
        if animal.product in animal_products_missing and animal.product not in owned_products:
            if action := get("buy_animal", animal.name):
                return action
    if animal_products_missing and get("tend"):
        return get("tend")

    # --- Profession specialties aimed at open bundles/goals.
    specialty = _profession_task(game, player, get)
    if specialty is not None:
        return specialty

    # --- Whatever the team still needs, regardless of profession.
    for task in (
        _fish_for_bundle,
        _mine_for_needs,
        _befriend_for_goal,
        _forage_for_goal,
        _animals_for_goal,
    ):
        if action := task(game, player, get):
            return action

    # --- Nothing urgent: earn gold the way this farmer knows best.
    if action := _money_maker(game, player, get):
        return action
    if action := get("tend"):
        return action
    return get("pass") or Action("pass")


def _missing_bundle_items(game: Game, kind: str) -> set[str]:
    missing: set[str] = set()
    for bundle in game.bundles:
        for item in bundle.missing:
            if kind == "crop" and item in data.CROPS:
                missing.add(item)
            elif kind == "animal" and item in {a.product for a in data.ANIMALS.values()}:
                missing.add(item)
            elif kind == "fish" and item in data.FISH:
                missing.add(item)
            elif kind == "mineral" and item in data.MINERALS:
                missing.add(item)
    return missing


def _unmet_goal(game: Game, metric: str) -> bool:
    return any(g.metric == metric and not game.goal_met(g) for g in game.goals)


def _profession_task(game, player, get):
    if player.profession is Profession.FISHER:
        return _fish_for_bundle(game, player, get)
    if player.profession is Profession.MINER:
        return _mine_for_needs(game, player, get)
    if player.profession is Profession.FORAGER and _unmet_goal(game, "forages_found"):
        return get("forage")
    return None


def _fish_for_bundle(game, player, get):
    missing = _missing_bundle_items(game, kind="fish")
    if not missing and not _unmet_goal(game, "fish_caught"):
        return None
    targets = sorted(missing or set(data.FISH), key=lambda n: data.FISH[n].difficulty)
    for name in targets:
        if action := get("fish", name):
            return action
    return None


def _mine_for_needs(game, player, get):
    if _missing_bundle_items(game, kind="mineral") or _unmet_goal(game, "mine_depth"):
        return get("mine")
    return None


def _befriend_for_goal(game, player, get):
    if not _unmet_goal(game, "total_hearts"):
        return None
    for villager in sorted(game.villagers, key=lambda v: v.hearts):
        if action := get("befriend", villager.name):
            return action
    return None


def _forage_for_goal(game, player, get):
    return get("forage") if _unmet_goal(game, "forages_found") else None


def _animals_for_goal(game, player, get):
    if not _unmet_goal(game, "animals_owned"):
        return None
    for animal in sorted(data.ANIMALS.values(), key=lambda a: a.cost):
        if action := get("buy_animal", animal.name):
            return action
    return None


GOLD_RESERVE = 250  # keep this much banked for next season's bundle seeds


def _money_maker(game, player, get):
    if player.profession is Profession.FISHER:
        best = max(
            data.FISH.values(),
            key=lambda f: max(0, 7 + player.fishing_bonus - f.difficulty) * f.sell_price,
        )
        return get("fish", best.name)
    if player.profession is Profession.MINER:
        return get("mine")
    if action := _cash_crop(game, get):
        return action
    return get("forage")


def _cash_crop(game, get):
    """With bundle crops secured and spare gold, farm the best in-season crop."""
    rounds_left = data.ROUNDS_PER_SEASON - game.round_in_season
    candidates = sorted(
        (
            c
            for c in data.CROPS.values()
            if c.season is game.season and c.growth_rounds <= rounds_left
        ),
        key=lambda c: -(c.sell_price - c.seed_cost),
    )
    for crop in candidates:
        surplus = game.gold - GOLD_RESERVE
        if surplus >= crop.seed_cost and get("buy_seed", crop.name):
            return Action("buy_seed", crop.name, count=surplus // crop.seed_cost)
    return None


def play_turn(game: Game, player: Player) -> None:
    """Take one full turn (free actions interleaved with real actions)."""
    for _ in range(game.actions_per_turn):
        _take_free_actions(game, player)
        if game.over:
            return
        game.perform(player, choose_action(game, player))
        if game.over:
            return
    _take_free_actions(game, player)


def _take_free_actions(game: Game, player: Player) -> None:
    # Repeat until no free action remains: donations unlock surplus sales.
    for _ in range(100):
        batch = free_actions(game, player)
        if not batch or game.over:
            return
        for action in batch:
            game.perform(player, action)
            if game.over:
                return


def play_game(game: Game) -> GameResult:
    """Drive a game from start to finish with bot players."""
    while not game.over:
        game.start_round()
        for player in game.players:
            if game.over:
                break
            play_turn(game, player)
        game.end_round()
    assert game.result is not None
    return game.result


@dataclass
class SimulationReport:
    games: int = 0
    outcomes: dict[GameResult, int] = field(default_factory=dict)
    total_rounds: int = 0
    total_bundles: int = 0
    total_goals: int = 0

    @property
    def win_rate(self) -> float:
        return self.outcomes.get(GameResult.WIN, 0) / self.games if self.games else 0.0


def simulate(num_games: int, num_players: int = 2, seed: int | None = None) -> SimulationReport:
    """Run `num_games` bot games and aggregate the outcomes."""
    import random

    master = random.Random(seed)
    report = SimulationReport()
    names = [f"Farmer {i + 1}" for i in range(num_players)]
    for _ in range(num_games):
        game = Game(names, seed=master.randrange(2**32))
        result = play_game(game)
        report.games += 1
        report.outcomes[result] = report.outcomes.get(result, 0) + 1
        report.total_rounds += game.round_number
        report.total_bundles += sum(1 for b in game.bundles if b.complete)
        report.total_goals += sum(1 for g in game.goals if game.goal_met(g))
    return report
