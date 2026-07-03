"""The game engine: state, rules, turn structure, and win/loss conditions."""

from __future__ import annotations

import math
import random
from collections import Counter
from enum import Enum

from . import data
from .models import (
    Action,
    AnimalType,
    Bundle,
    EventCard,
    Goal,
    Location,
    PlantedCrop,
    PlantedTree,
    Player,
    Profession,
    Season,
    Villager,
)

# Item name -> sell price, across every obtainable item.
ITEM_PRICES: dict[str, int] = {
    **{name: crop.sell_price for name, crop in data.CROPS.items()},
    **{name: fish.sell_price for name, fish in data.FISH.items()},
    **{name: loot.sell_price for name, loot in data.MINE_LOOT.items()},
    **{name: loot.sell_price for name, loot in data.MONSTER_LOOT.items()},
    **data.ANIMAL_PRODUCT_PRICES,
    **{f.name: f.sell_price for forage in data.FORAGE.values() for f in forage},
    **{output: price for output, (_, price) in data.RECIPES.items()},
    **{tree.fruit: tree.fruit_price for tree in data.TREES.values()},
    **data.TAPS,
}


class GameResult(Enum):
    WIN = "The valley is saved! All bundles and Grandpa's goals are complete."
    LOSS_JOJA = "JojaMart has taken over Pelican Town."
    LOSS_TIME = "Winter has ended and the Community Center stands unfinished."


class Game:
    """A single cooperative game.

    Drivers (CLI or bot) run the loop:

        game = Game(["Alice", "Bob"], seed=42)
        while not game.over:
            game.start_round()
            for player in game.players:
                for _ in range(game.actions_per_turn):
                    ...choose from game.available_actions(player)...
                    game.perform(player, action)
                    if game.over: break
            game.end_round()
    """

    def __init__(self, player_names: list[str], seed: int | None = None):
        if not 1 <= len(player_names) <= 4:
            raise ValueError("Stardew Valley supports 1-4 players")
        self.rng = random.Random(seed)

        professions = list(Profession)
        self.players = [
            Player(name, professions[i % len(professions)])
            for i, name in enumerate(player_names)
        ]
        self.actions_per_turn = data.ACTIONS_PER_TURN_BY_PLAYERS[len(self.players)]
        self.farm_plots = data.FARM_PLOTS_BY_PLAYERS[len(self.players)]

        self.gold = data.STARTING_GOLD_BY_PLAYERS[len(self.players)]
        self.inventory: Counter[str] = Counter()
        self.seeds: Counter[str] = Counter()
        self.plots: list[PlantedCrop] = []
        self.animals: list[AnimalType] = []
        self.trees: list[PlantedTree] = []
        self.taps_used: set[str] = set()
        self.villagers = [Villager(name) for name in data.VILLAGER_NAMES]
        # Like the board game, each playthrough deals a subset of bundle cards.
        all_bundles = data.make_bundles()
        dealt = set(
            b.name
            for b in self.rng.sample(
                all_bundles, data.BUNDLES_DEALT_BY_PLAYERS[len(self.players)]
            )
        )
        self.bundles: list[Bundle] = [b for b in all_bundles if b.name in dealt]
        factor = data.GOAL_FACTOR_BY_PLAYERS[len(self.players)]
        self.goals: list[Goal] = [
            Goal(
                g.metric,
                math.ceil(g.target * factor),
                g.description.format(n=f"{math.ceil(g.target * factor):,}"),
            )
            for g in self.rng.sample(
                data.GOAL_POOL, data.GOALS_BY_PLAYERS[len(self.players)]
            )
        ]

        self.mine_depth = 0
        self.joja = 0
        self.stats: Counter[str] = Counter()

        self.season_index = 0
        self.round_in_season = 0  # 1-based once a round starts
        self.event: EventCard | None = None
        self.animals_tended = False
        self.result: GameResult | None = None
        self.log: list[str] = []

    # ------------------------------------------------------------------ state

    @property
    def over(self) -> bool:
        return self.result is not None

    @property
    def season(self) -> Season:
        return list(Season)[min(self.season_index, data.SEASONS_PER_GAME - 1)]

    @property
    def round_number(self) -> int:
        """Overall round number, 1-based."""
        return self.season_index * data.ROUNDS_PER_SEASON + self.round_in_season

    @property
    def free_plots(self) -> int:
        return self.farm_plots - len(self.plots)

    def metric_value(self, metric: str) -> int:
        if metric == "mine_depth":
            return self.mine_depth
        if metric == "total_hearts":
            return sum(v.hearts for v in self.villagers)
        if metric == "animals_owned":
            return len(self.animals)
        if metric == "trees_owned":
            return len(self.trees)
        return self.stats[metric]

    def ripe_trees(self) -> list[PlantedTree]:
        return [t for t in self.trees if t.mature and t.tree.season is self.season]

    def crops_in_season(self) -> list:
        return [c for c in data.CROPS.values() if self.season in c.seasons]

    def fish_in_season(self) -> list:
        return [f for f in data.FISH.values() if self.season in f.seasons]

    def goal_met(self, goal: Goal) -> bool:
        return self.metric_value(goal.metric) >= goal.target

    def _event_is(self, effect: str) -> bool:
        return self.event is not None and self.event.effect == effect

    @property
    def luck(self) -> int:
        return 1 if self._event_is("luck") else 0

    def seed_price(self, crop_name: str) -> int:
        price = data.CROPS[crop_name].seed_cost
        on_sale = self._event_is("seed_sale") or self._event_is("cart")
        return max(1, price // 2) if on_sale else price

    def sell_price(self, item: str) -> int:
        price = ITEM_PRICES[item]
        return price + price // 2 if self._event_is("market") else price

    # ------------------------------------------------------------- round flow

    def start_round(self) -> str:
        if self.over:
            raise RuntimeError("game is over")
        self.round_in_season += 1
        self.animals_tended = False
        self.taps_used = set()
        deck = [e for e in data.EVENT_DECK if not e.seasons or self.season in e.seasons]
        self.event = self.rng.choice(deck)
        message = f"Event: {self.event.name} — {self.event.description}"
        if self.event.effect == "rain":
            for plant in self.plots:
                plant.watered = True
        elif self.event.effect == "fairy":
            growing = [p for p in self.plots if not p.ready]
            if growing:
                lucky = self.rng.choice(growing)
                lucky.growth = lucky.crop.growth_rounds
                message += f" (The fairy chose the {lucky.crop.name}.)"
        elif self.event.effect == "joja":
            self._advance_joja(1)
            if self.over:
                message += f" {GameResult.LOSS_JOJA.value}"
        self._log(f"— {self.season.value}, week {self.round_in_season}. {message}")
        return message

    def end_round(self) -> None:
        if self.over:
            return
        for plant in self.plots:
            if plant.watered and not plant.ready:
                plant.growth += 1
            plant.watered = False
        for tree in self.trees:
            if not tree.mature:
                tree.growth += 1
        steps = 1
        if len(self.players) >= data.FAST_JOJA_PLAYERS and self.round_number % 2 == 0:
            steps = 2  # a bustling farm draws Joja's attention
        self._advance_joja(steps)
        if self.over:
            return
        if self.round_in_season >= data.ROUNDS_PER_SEASON:
            self._change_season()

    def _change_season(self) -> None:
        self.season_index += 1
        self.round_in_season = 0
        if self.season_index >= data.SEASONS_PER_GAME:
            self.result = GameResult.LOSS_TIME
            self._log(GameResult.LOSS_TIME.value)
            return
        # Ready crops and multi-season crops (Corn, Wheat) survive the change.
        def survives(p: PlantedCrop) -> bool:
            return p.ready or self.season in p.crop.seasons

        wilted = [p for p in self.plots if not survives(p)]
        self.plots = [p for p in self.plots if survives(p)]
        if wilted:
            self._log(
                f"The season changed to {self.season.value}: "
                f"{len(wilted)} unharvested crop(s) wilted."
            )
        else:
            self._log(f"The season changed to {self.season.value}.")

    def _advance_joja(self, steps: int) -> None:
        self.joja += steps
        if self.joja >= data.JOJA_TRACK_LENGTH and not self.over:
            self.result = GameResult.LOSS_JOJA
            self._log(GameResult.LOSS_JOJA.value)

    def _check_win(self) -> None:
        if self.over:
            return
        if all(b.complete for b in self.bundles) and all(map(self.goal_met, self.goals)):
            self.result = GameResult.WIN
            self._log(GameResult.WIN.value)

    # ---------------------------------------------------------------- actions

    def available_actions(self, player: Player) -> list[Action]:
        actions: list[Action] = []
        in_season = self.crops_in_season()

        # Farm
        for crop in in_season:
            if self.seeds[crop.name] > 0 and self.free_plots > 0:
                actions.append(Action("plant", crop.name, label=f"Plant {crop.name} seeds"))
        if any(not p.watered and not p.ready for p in self.plots):
            actions.append(Action("water", label="Water the crops"))
        if any(p.ready for p in self.plots):
            actions.append(Action("harvest", label="Harvest ready crops"))
        if (self.animals or self.ripe_trees()) and not self.animals_tended:
            actions.append(
                Action("tend", label="Tend the farm (collect animal products and ripe fruit)")
            )
        for output, (ingredient, _) in data.RECIPES.items():
            if self.inventory[ingredient] > 0:
                actions.append(
                    Action(
                        "craft",
                        output,
                        label=f"Craft {output} from {ingredient} (all held)",
                    )
                )

        # Pierre's General Store
        for crop in in_season:
            if self.gold >= self.seed_price(crop.name) and self.free_plots > 0:
                actions.append(
                    Action(
                        "buy_seed",
                        crop.name,
                        label=f"Buy {crop.name} seeds ({self.seed_price(crop.name)}g each)",
                    )
                )

        # Pierre's saplings
        if len(self.trees) < data.ORCHARD_LIMIT:
            for tree in data.TREES.values():
                if self.gold >= tree.cost:
                    actions.append(
                        Action(
                            "buy_sapling",
                            tree.name,
                            label=(
                                f"Buy a {tree.name} Sapling ({tree.cost}g, "
                                f"fruits in {tree.season.value})"
                            ),
                        )
                    )

        # Marnie's Ranch
        for animal in data.ANIMALS.values():
            if self.gold >= animal.cost:
                actions.append(
                    Action(
                        "buy_animal",
                        animal.name,
                        label=f"Buy a {animal.name} ({animal.cost}g)",
                    )
                )

        # Fishing (river, lake, ocean, and night waters)
        if not self._event_is("no_fishing"):
            for fish in self.fish_in_season():
                actions.append(
                    Action(
                        "fish",
                        fish.name,
                        label=(
                            f"Fish for {fish.name} "
                            f"({fish.waters}, difficulty {fish.difficulty})"
                        ),
                    )
                )

        # Mines: dig for the loot unlocked at the next level down
        if not self._event_is("no_mining"):
            for loot in data.MINE_LOOT.values():
                if loot.min_depth <= self.mine_depth + 1:
                    actions.append(
                        Action(
                            "mine",
                            loot.name,
                            label=f"Mine for {loot.name} (descend to level {self.mine_depth + 1})",
                        )
                    )
            for loot in data.MONSTER_LOOT.values():
                if loot.min_depth <= self.mine_depth and self.mine_depth >= 1:
                    actions.append(
                        Action(
                            "hunt",
                            loot.name,
                            label=f"Hunt monsters for {loot.name} (level {self.mine_depth})",
                        )
                    )

        # Forest
        actions.append(Action("forage", label="Forage in the forest"))
        for resin in data.TAPS:
            if resin not in self.taps_used:
                actions.append(
                    Action("tap", resin, label=f"Tap the trees for {resin} (once a week)")
                )

        # The Traveling Cart, when it visits, sells any season's wild goods.
        if self._event_is("cart"):
            for forage in (f for group in data.FORAGE.values() for f in group):
                price = forage.sell_price * data.CART_MARKUP
                if self.gold >= price:
                    actions.append(
                        Action(
                            "cart_buy",
                            forage.name,
                            label=f"Buy {forage.name} from the Traveling Cart ({price}g)",
                        )
                    )

        # Town
        for villager in self.villagers:
            if villager.hearts < Villager.MAX_HEARTS:
                actions.append(
                    Action(
                        "befriend",
                        villager.name,
                        label=f"Befriend {villager.name} ({villager.hearts} hearts)",
                    )
                )

        # Free actions: donate and sell
        for item, count in sorted(self.inventory.items()):
            if count <= 0:
                continue
            bundle = self._bundle_needing(item)
            if bundle is not None:
                actions.append(
                    Action(
                        "donate",
                        item,
                        free=True,
                        label=f"Donate {item} to the {bundle.name} (free)",
                    )
                )
            actions.append(
                Action(
                    "sell",
                    item,
                    free=True,
                    label=f"Sell {count}x {item} ({self.sell_price(item)}g each, free)",
                )
            )
        for item, amount in data.VAULT_ITEMS.items():
            if self.gold >= amount and self._bundle_needing(item) is not None:
                actions.append(
                    Action(
                        "donate",
                        item,
                        free=True,
                        label=f"Donate {amount}g to the Vault (free)",
                    )
                )

        actions.append(Action("pass", label="Pass (do nothing)"))
        return actions

    def perform(self, player: Player, action: Action) -> str:
        if self.over:
            raise RuntimeError("game is over")
        handler = getattr(self, f"_do_{action.kind}", None)
        if handler is None:
            raise ValueError(f"unknown action: {action.kind}")
        message = handler(player, action)
        self._log(f"{player.name}: {message}")
        self._check_win()
        return message

    def _bundle_needing(self, item: str) -> Bundle | None:
        for bundle in self.bundles:
            if item in bundle.missing:
                return bundle
        return None

    def _gain_gold(self, amount: int) -> None:
        self.gold += amount
        self.stats["gold_earned"] += amount

    def _roll(self, bonus: int) -> int:
        return self.rng.randint(1, 6) + bonus + self.luck

    # Each handler takes (player, target) and returns a log message.

    def _do_plant(self, player: Player, action: Action) -> str:
        crop_name = action.target
        player.location = Location.FARM
        crop = data.CROPS[crop_name]
        if self.season not in crop.seasons:
            return f"can't plant {crop_name} in {self.season.value}."
        count = min(self.seeds[crop_name], self.free_plots)
        if count <= 0:
            return f"has no {crop_name} seeds to plant (or no free plots)."
        self.seeds[crop_name] -= count
        self.plots.extend(PlantedCrop(crop) for _ in range(count))
        return f"planted {count}x {crop_name}."

    def _do_water(self, player: Player, action: Action) -> str:
        player.location = Location.FARM
        thirsty = [p for p in self.plots if not p.watered and not p.ready]
        for plant in thirsty:
            plant.watered = True
        return f"watered {len(thirsty)} crop(s)." if thirsty else "found nothing to water."

    def _do_harvest(self, player: Player, action: Action) -> str:
        player.location = Location.FARM
        ready = [p for p in self.plots if p.ready]
        if not ready:
            return "found nothing ready to harvest."
        self.plots = [p for p in self.plots if not p.ready]
        gathered: Counter[str] = Counter(p.crop.name for p in ready)
        bonus = (1 if player.profession is Profession.FARMER else 0) + (
            1 if self._event_is("bounty") else 0
        )
        if bonus:
            best = max(gathered, key=lambda name: data.CROPS[name].sell_price)
            gathered[best] += bonus
        self.inventory.update(gathered)
        total = sum(gathered.values())
        self.stats["crops_harvested"] += total
        listing = ", ".join(f"{n}x {name}" for name, n in sorted(gathered.items()))
        return f"harvested {listing}."

    def _do_tend(self, player: Player, action: Action) -> str:
        player.location = Location.FARM
        ripe = self.ripe_trees()
        if not self.animals and not ripe:
            return "has no animals or ripe fruit trees to tend."
        if self.animals_tended:
            return "already tended the farm this week."
        self.animals_tended = True
        products: Counter[str] = Counter()
        for animal in self.animals:
            products.update(animal.products)
        products.update(tree.tree.fruit for tree in ripe)
        self.inventory.update(products)
        listing = ", ".join(f"{n}x {name}" for name, n in sorted(products.items()))
        return f"tended the farm and collected {listing}."

    def _do_tap(self, player: Player, action: Action) -> str:
        resin = action.target
        player.location = Location.FOREST
        if resin not in data.TAPS:
            return f"can't tap the trees for {resin}."
        if resin in self.taps_used:
            return f"the {resin} tappers are empty until next week."
        self.taps_used.add(resin)
        self.inventory[resin] += 1
        return f"tapped the trees and collected {resin}."

    def _do_cart_buy(self, player: Player, action: Action) -> str:
        item = action.target
        if not self._event_is("cart"):
            return "the Traveling Cart isn't in the valley this week."
        if item not in ITEM_PRICES or not any(
            f.name == item for group in data.FORAGE.values() for f in group
        ):
            return f"the cart doesn't stock {item}."
        price = ITEM_PRICES[item] * data.CART_MARKUP
        if self.gold < price:
            return f"can't afford {item} from the cart ({price}g)."
        self.gold -= price
        self.inventory[item] += 1
        return f"bought {item} from the Traveling Cart for {price}g."

    def _do_buy_sapling(self, player: Player, action: Action) -> str:
        player.location = Location.GENERAL_STORE
        tree = data.TREES[action.target]
        if len(self.trees) >= data.ORCHARD_LIMIT:
            return "the orchard has no room for another tree."
        if self.gold < tree.cost:
            return f"can't afford a {tree.name} Sapling ({tree.cost}g)."
        self.gold -= tree.cost
        self.trees.append(PlantedTree(tree))
        return (
            f"planted a {tree.name} Sapling — it will bear fruit each "
            f"{tree.season.value} once grown."
        )

    def _do_craft(self, player: Player, action: Action) -> str:
        output = action.target
        if output not in data.RECIPES:
            return f"doesn't know how to craft {output}."
        ingredient, _ = data.RECIPES[output]
        count = self.inventory[ingredient]
        if count <= 0:
            return f"has no {ingredient} to craft with."
        player.location = Location.FARM
        self.inventory[ingredient] = 0
        self.inventory[output] += count
        self.stats["goods_crafted"] += count
        return f"crafted {count}x {output} from {ingredient}."

    def _do_buy_seed(self, player: Player, action: Action) -> str:
        crop_name = action.target
        player.location = Location.GENERAL_STORE
        price = self.seed_price(crop_name)
        if self.season not in data.CROPS[crop_name].seasons:
            return f"can't buy {crop_name} seeds out of season."
        room = self.free_plots - self.seeds.total()
        wanted = action.count if action.count > 0 else max(room, 1)
        count = min(wanted, self.gold // price)
        if count <= 0:
            return f"can't afford {crop_name} seeds ({price}g)."
        self.gold -= count * price
        self.seeds[crop_name] += count
        return f"bought {count}x {crop_name} seeds for {count * price}g."

    def _do_buy_animal(self, player: Player, action: Action) -> str:
        animal_name = action.target
        player.location = Location.RANCH
        animal = data.ANIMALS[animal_name]
        if self.gold < animal.cost:
            return f"can't afford a {animal.name} ({animal.cost}g)."
        self.gold -= animal.cost
        self.animals.append(animal)
        return f"bought a {animal.name}! It will produce {' and '.join(animal.products)}."

    def _do_fish(self, player: Player, action: Action) -> str:
        fish_name = action.target
        player.location = Location.BEACH
        if self._event_is("no_fishing"):
            return "can't fish during the storm."
        fish = data.FISH[fish_name]
        if self.season not in fish.seasons:
            return f"can't catch {fish.name} in {self.season.value}."
        bonus = player.fishing_bonus + (2 if self._event_is("ice_fishing") else 0)
        roll = self._roll(bonus)
        if roll >= fish.difficulty:
            self.inventory[fish.name] += 1
            self.stats["fish_caught"] += 1
            return f"rolled {roll} and caught a {fish.name}!"
        return f"rolled {roll} — the {fish.name} got away."

    def _mining_bonus(self, player: Player) -> int:
        return player.mining_bonus + (2 if self._event_is("meteorite") else 0)

    def _do_mine(self, player: Player, action: Action) -> str:
        player.location = Location.MINES
        if self._event_is("no_mining"):
            return "can't mine — the tunnel has collapsed."
        roll = self._roll(self._mining_bonus(player))
        if roll >= 4:
            self.mine_depth += 1
            unlocked = [
                m for m in data.MINE_LOOT.values() if m.min_depth <= self.mine_depth
            ]
            target = data.MINE_LOOT.get(action.target)
            found = (
                target
                if target is not None and target.min_depth <= self.mine_depth
                else max(unlocked, key=lambda m: m.sell_price)
            )
            self.inventory[found.name] += 1
            self.stats["minerals_found"] += 1
            return f"rolled {roll}, descended to level {self.mine_depth} and found {found.name}!"
        if roll >= 2:
            self._gain_gold(data.STONE_PRICE)
            return f"rolled {roll} and hauled out stone worth {data.STONE_PRICE}g."
        return f"rolled {roll} — a rockslide! Found nothing."

    def _do_hunt(self, player: Player, action: Action) -> str:
        player.location = Location.MINES
        if self._event_is("no_mining"):
            return "can't hunt — the tunnel has collapsed."
        if self.mine_depth < 1:
            return "must enter the mines before hunting monsters."
        roll = self._roll(self._mining_bonus(player))
        if roll >= 4:
            unlocked = [
                m for m in data.MONSTER_LOOT.values() if m.min_depth <= self.mine_depth
            ]
            target = data.MONSTER_LOOT.get(action.target)
            found = (
                target
                if target is not None and target.min_depth <= self.mine_depth
                else max(unlocked, key=lambda m: m.sell_price)
            )
            self.inventory[found.name] += 1
            self.stats["monster_loot_found"] += 1
            return f"rolled {roll} and claimed a {found.name} from the monsters!"
        return f"rolled {roll} — the monsters drove them back empty-handed."

    def _do_forage(self, player: Player, action: Action) -> str:
        player.location = Location.FOREST
        draws = 3 if player.profession is Profession.FORAGER else 2
        found = [self.rng.choice(data.FORAGE[self.season]) for _ in range(draws)]
        for item in found:
            self.inventory[item.name] += 1
        self.stats["forages_found"] += len(found)
        return f"foraged {', '.join(item.name for item in found)}."

    def _do_befriend(self, player: Player, action: Action) -> str:
        villager_name = action.target
        player.location = Location.TOWN
        villager = next(v for v in self.villagers if v.name == villager_name)
        gain = 2 if self._event_is("festival") else 1
        before = villager.hearts
        villager.hearts = min(Villager.MAX_HEARTS, villager.hearts + gain)
        gained = villager.hearts - before
        if gained == 0:
            return f"visited {villager.name}, already a dear friend (max hearts)."
        return f"spent time with {villager.name} (+{gained} heart, now {villager.hearts})."

    def _do_donate(self, player: Player, action: Action) -> str:
        item = action.target
        bundle = self._bundle_needing(item)
        if bundle is None:
            return f"the Community Center doesn't need {item}."
        if item in data.VAULT_ITEMS:  # the Vault takes gold, not goods
            amount = data.VAULT_ITEMS[item]
            if self.gold < amount:
                return f"can't afford the {amount}g Vault donation."
            self.gold -= amount
        else:
            if self.inventory[item] <= 0:
                return f"has no {item} to donate."
            self.inventory[item] -= 1
        bundle.donated[item] += 1
        note = " Bundle complete!" if bundle.complete else ""
        return f"donated {item} to the {bundle.name}.{note}"

    def _do_sell(self, player: Player, action: Action) -> str:
        item = action.target
        count = self.inventory[item]
        if count <= 0:
            return f"has no {item} to sell."
        self.inventory[item] = 0
        earnings = count * self.sell_price(item)
        self._gain_gold(earnings)
        return f"sold {count}x {item} for {earnings}g."

    def _do_pass(self, player: Player, action: Action) -> str:
        return "took a moment to enjoy the valley."

    def _log(self, message: str) -> None:
        self.log.append(message)
