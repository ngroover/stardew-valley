"""A heuristic bot that plays the game, plus a Monte Carlo simulation runner.

The bot is deliberately simple: donate and sell for free, keep the farm
running, and send each farmer toward the work their profession is best at,
prioritising whatever the dealt bundles and Grandpa's goals still need.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import data
from .game import Game, GameResult
from .models import Action, Player, Profession, Season

GOLD_RESERVE = 250  # keep this much banked for next season's bundle seeds


def _index(actions: list[Action]) -> dict[tuple[str, str], Action]:
    return {(a.kind, a.target): a for a in actions}


def free_actions(game: Game, player: Player) -> list[Action]:
    """All free actions worth taking right now: donate what's needed, sell the rest."""
    available = [a for a in game.available_actions(player) if a.free]
    donations = []
    for a in available:
        if a.kind != "donate":
            continue
        if a.target in data.VAULT_ITEMS:
            # Give the Vault gold only when flush — or when the year is ending.
            amount = data.VAULT_ITEMS[a.target]
            final_season = game.season_index >= data.SEASONS_PER_GAME - 1
            if game.gold - amount >= GOLD_RESERVE or (final_season and game.gold >= amount):
                donations.append(a)
        else:
            donations.append(a)
    donated = {a.target for a in donations}
    # Never sell the raw ingredient of a crafted good a bundle still needs;
    # while the crafting goal is open, hold every ingredient for the workshop.
    protected = {
        data.RECIPES[output][0]
        for output in _missing_bundle_items(game, data.RECIPES)
    }
    if _unmet_goal(game, "goods_crafted"):
        protected |= {ingredient for ingredient, _ in data.RECIPES.values()}
    # Selling a just-donated item's surplus happens on the next pass, once the
    # donation is recorded; only clearly-surplus items are sold this pass.
    sales = [
        a
        for a in available
        if a.kind == "sell" and a.target not in donated and a.target not in protected
    ]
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
    crop_bundle_missing = _missing_bundle_items(game, data.CROPS)
    for crop_name in sorted(
        (name for name in data.CROPS if game.seeds[name] > 0),
        key=lambda name: (name not in crop_bundle_missing, -data.CROPS[name].growth_rounds),
    ):
        if action := get("plant", crop_name):
            return action

    # Buy seeds for missing bundle crops that can still mature in time.
    # Buy only what the bundle still needs so one crop doesn't drain the
    # gold the others need.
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
            and game.season in crop.seasons
            and crop.growth_rounds <= _crop_rounds_left(game, crop)
            and get("buy_seed", crop_name)
        ):
            return Action("buy_seed", crop_name, count=needed)

    # Craft bundle goods as soon as their ingredient is on hand.
    craft_missing = {m for m in all_missing if m in data.RECIPES}
    for output in sorted(craft_missing):
        if action := get("craft", output):
            return action

    # Tap the forest trees for owed resins.
    for resin in sorted(m for m in all_missing if m in data.TAPS):
        if game.inventory[resin] == 0 and (action := get("tap", resin)):
            return action

    # The Traveling Cart is rare: grab owed forage (and craft ingredients)
    # while it's here, especially anything out of season.
    cart_wanted = {m for m in all_missing if m in _forage_names()}
    for output in {m for m in all_missing if m in data.RECIPES}:
        ingredient = data.RECIPES[output][0]
        if ingredient in _forage_names() and game.inventory[ingredient] == 0:
            cart_wanted.add(ingredient)
    this_season = {f.name for f in data.FORAGE[game.season]}
    for item in sorted(cart_wanted, key=lambda n: (n in this_season, n)):
        if game.inventory[item] == 0 and (action := get("cart_buy", item)):
            return action

    # Plant saplings for owed orchard fruit.
    fruit_to_tree = {t.fruit: t for t in data.TREES.values()}
    fruit_missing = {m for m in all_missing if m in fruit_to_tree}
    for fruit in sorted(fruit_missing):
        tree = fruit_to_tree[fruit]
        if not any(p.tree.name == tree.name for p in game.trees):
            if action := get("buy_sapling", tree.name):
                return action

    # Animal bundle: buy the animals whose products we still need — either
    # donated directly or as the ingredient of a crafted good we owe.
    animal_products = {p for a in data.ANIMALS.values() for p in a.products}
    animal_products_missing = {m for m in all_missing if m in animal_products}
    for output in craft_missing:
        ingredient = data.RECIPES[output][0]
        if ingredient in animal_products and game.inventory[ingredient] == 0:
            animal_products_missing.add(ingredient)
    owned_products = {p for animal in game.animals for p in animal.products}
    for animal in sorted(data.ANIMALS.values(), key=lambda a: a.cost):
        if set(animal.products) & (animal_products_missing - owned_products):
            if action := get("buy_animal", animal.name):
                return action
    ripe_needed = fruit_missing & {t.tree.fruit for t in game.ripe_trees()}
    if (animal_products_missing or ripe_needed) and get("tend"):
        return get("tend")

    # --- Season-critical gathering: these items vanish when the season turns.
    if action := _forage_for_bundle_window(game, player, get):
        return action

    # --- Profession specialties aimed at open bundles/goals.
    specialty = _profession_task(game, player, get)
    if specialty is not None:
        return specialty

    # --- Whatever the team still needs, regardless of profession.
    for task in (
        _fish_for_bundle,
        _mine_for_needs,
        _hunt_for_needs,
        _farm_for_goal,
        _craft_for_goal,
        _trees_for_goal,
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


def _missing_bundle_items(game: Game, catalog) -> set[str]:
    """Names from `catalog` still owed to any dealt bundle."""
    return {
        item for bundle in game.bundles for item in bundle.missing if item in catalog
    }


def _crop_rounds_left(game: Game, crop) -> int:
    """Watering rounds this crop can still get before it would wilt."""
    left = data.ROUNDS_PER_SEASON - game.round_in_season
    next_index = game.season_index + 1
    if next_index < data.SEASONS_PER_GAME and list(Season)[next_index] in crop.seasons:
        left += data.ROUNDS_PER_SEASON
    return left


def _unmet_goal(game: Game, metric: str) -> bool:
    return any(g.metric == metric and not game.goal_met(g) for g in game.goals)


def _profession_task(game, player, get):
    if player.profession is Profession.FISHER:
        return _fish_for_bundle(game, player, get)
    if player.profession is Profession.MINER:
        return _mine_for_needs(game, player, get) or _hunt_for_needs(game, player, get)
    if player.profession is Profession.FORAGER and (
        _unmet_goal(game, "forages_found")
        or _missing_bundle_items(game, _forage_names())
    ):
        return get("forage")
    return None


def _forage_names() -> set[str]:
    return {f.name for items in data.FORAGE.values() for f in items}


def _forage_for_bundle_window(game, player, get):
    """Forage while this season's bundle forageables can still be found —
    including forage owed as the ingredient of a crafted good (Wine needs
    a Grape)."""
    this_season = {f.name for f in data.FORAGE[game.season]}
    if _missing_bundle_items(game, this_season):
        return get("forage")
    for output in _missing_bundle_items(game, data.RECIPES):
        ingredient = data.RECIPES[output][0]
        if ingredient in this_season and game.inventory[ingredient] == 0:
            return get("forage")
    return None


def _fish_for_bundle(game, player, get):
    missing = _missing_bundle_items(game, data.FISH)
    # Fish owed indirectly, as the ingredient of a dish a bundle still needs.
    for output in _missing_bundle_items(game, data.RECIPES):
        ingredient = data.RECIPES[output][0]
        if ingredient in data.FISH and game.inventory[ingredient] == 0:
            missing.add(ingredient)
    if not missing and not _unmet_goal(game, "fish_caught"):
        return None
    in_season = {f.name for f in game.fish_in_season()}

    def windows_left(name: str) -> int:
        """Season windows this fish still has before the year ends."""
        return sum(1 for s in data.FISH[name].seasons if s.order >= game.season_index)

    # Chase the fish about to leave for the year before the easy ones.
    targets = sorted(
        (missing & in_season) or in_season,
        key=lambda n: (windows_left(n), data.FISH[n].difficulty),
    )
    for name in targets:
        if action := get("fish", name):
            return action
    return None


def _dig_deeper(game, get):
    """Mine targeting the most valuable loot reachable on the next descent."""
    unlocked = [
        m for m in data.MINE_LOOT.values() if m.min_depth <= game.mine_depth + 1
    ]
    best = max(unlocked, key=lambda m: m.sell_price)
    return get("mine", best.name)


def _mine_for_needs(game, player, get):
    missing = _missing_bundle_items(game, data.MINE_LOOT)
    # Ores owed indirectly, as the ingredient of a bar a bundle still needs.
    for output in _missing_bundle_items(game, data.RECIPES):
        ingredient = data.RECIPES[output][0]
        if ingredient in data.MINE_LOOT and game.inventory[ingredient] == 0:
            missing.add(ingredient)
    for name in sorted(missing, key=lambda n: data.MINE_LOOT[n].min_depth):
        if action := get("mine", name):
            return action
    if missing or _unmet_goal(game, "mine_depth"):
        return _dig_deeper(game, get)  # descend toward still-locked loot
    return None


def _hunt_for_needs(game, player, get):
    missing = _missing_bundle_items(game, data.MONSTER_LOOT)
    for name in sorted(missing, key=lambda n: data.MONSTER_LOOT[n].min_depth):
        if action := get("hunt", name):
            return action
    if missing:
        return _dig_deeper(game, get)  # the loot lives deeper down
    if _unmet_goal(game, "monster_loot_found"):
        for name in sorted(data.MONSTER_LOOT, key=lambda n: data.MONSTER_LOOT[n].min_depth):
            if action := get("hunt", name):
                return action
        return _dig_deeper(game, get)
    return None


def _farm_for_goal(game, player, get):
    """Plant quick, cheap crops to work toward the harvest-count goal."""
    if not _unmet_goal(game, "crops_harvested"):
        return None
    in_pipeline = len(game.plots) + game.seeds.total()
    needed = max(
        g.target - game.metric_value(g.metric)
        for g in game.goals
        if g.metric == "crops_harvested"
    )
    if in_pipeline >= needed:
        return None
    candidates = sorted(
        (
            c
            for c in game.crops_in_season()
            if c.growth_rounds <= _crop_rounds_left(game, c)
        ),
        key=lambda c: (c.growth_rounds, c.seed_cost),
    )
    for crop in candidates:
        if game.gold >= crop.seed_cost and get("buy_seed", crop.name):
            count = min(needed - in_pipeline, game.gold // crop.seed_cost)
            return Action("buy_seed", crop.name, count=max(1, count))
    return None


def _craft_for_goal(game, player, get):
    """Work toward the crafting goal: craft what's on hand, else raise inputs."""
    if not _unmet_goal(game, "goods_crafted"):
        return None
    for output in data.RECIPES:
        if action := get("craft", output):
            return action
    if game.animals and (action := get("tend")):
        return action  # products become craftable next turn
    for animal in sorted(data.ANIMALS.values(), key=lambda a: a.cost):
        if action := get("buy_animal", animal.name):
            return action
    return None


def _trees_for_goal(game, player, get):
    if not _unmet_goal(game, "trees_owned"):
        return None
    for tree in sorted(data.TREES.values(), key=lambda t: t.cost):
        if action := get("buy_sapling", tree.name):
            return action
    return None


def _befriend_for_goal(game, player, get):
    if not _unmet_goal(game, "total_hearts"):
        return None
    for villager in sorted(game.villagers, key=lambda v: v.hearts):
        if action := get("befriend", villager.name):
            return action
    return None


def _forage_for_goal(game, player, get):
    if _unmet_goal(game, "forages_found") or _missing_bundle_items(game, _forage_names()):
        return get("forage")
    return None


def _animals_for_goal(game, player, get):
    if not _unmet_goal(game, "animals_owned"):
        return None
    for animal in sorted(data.ANIMALS.values(), key=lambda a: a.cost):
        if action := get("buy_animal", animal.name):
            return action
    return None


def _money_maker(game, player, get):
    if player.profession is Profession.FISHER:
        in_season = game.fish_in_season()
        best = max(
            in_season,
            key=lambda f: max(0, 7 + player.fishing_bonus - f.difficulty) * f.sell_price,
        )
        return get("fish", best.name)
    if player.profession is Profession.MINER:
        return _dig_deeper(game, get)
    if action := _cash_crop(game, get):
        return action
    return get("forage")


def _cash_crop(game, get):
    """With bundle crops secured and spare gold, farm the best in-season crop."""
    candidates = sorted(
        (
            c
            for c in game.crops_in_season()
            if c.growth_rounds <= _crop_rounds_left(game, c)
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
