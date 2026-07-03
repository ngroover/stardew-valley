"""Game content: crops, fish, minerals, forage, animals, bundles, goals, events."""

from __future__ import annotations

from .models import (
    AnimalType,
    Bundle,
    CropType,
    EventCard,
    FishType,
    ForageType,
    Goal,
    MineralType,
    Season,
)

CROPS: dict[str, CropType] = {
    crop.name: crop
    for crop in [
        CropType("Parsnip", Season.SPRING, seed_cost=20, growth_rounds=1, sell_price=40),
        CropType("Potato", Season.SPRING, seed_cost=50, growth_rounds=2, sell_price=100),
        CropType("Cauliflower", Season.SPRING, seed_cost=80, growth_rounds=3, sell_price=200),
        CropType("Wheat", Season.SUMMER, seed_cost=10, growth_rounds=1, sell_price=30),
        CropType("Blueberry", Season.SUMMER, seed_cost=80, growth_rounds=2, sell_price=170),
        CropType("Melon", Season.SUMMER, seed_cost=80, growth_rounds=3, sell_price=250),
        CropType("Corn", Season.FALL, seed_cost=50, growth_rounds=2, sell_price=110),
        CropType("Cranberry", Season.FALL, seed_cost=120, growth_rounds=2, sell_price=180),
        CropType("Pumpkin", Season.FALL, seed_cost=100, growth_rounds=3, sell_price=320),
    ]
}

FISH: dict[str, FishType] = {
    fish.name: fish
    for fish in [
        FishType("Anchovy", difficulty=3, sell_price=30),
        FishType("Sardine", difficulty=3, sell_price=40),
        FishType("Salmon", difficulty=5, sell_price=80),
        FishType("Tuna", difficulty=5, sell_price=100),
        FishType("Catfish", difficulty=6, sell_price=200),
        FishType("Pufferfish", difficulty=7, sell_price=250),
    ]
}

MINERALS: dict[str, MineralType] = {
    mineral.name: mineral
    for mineral in [
        MineralType("Quartz", min_depth=1, sell_price=25),
        MineralType("Amethyst", min_depth=3, sell_price=60),
        MineralType("Ruby", min_depth=5, sell_price=150),
        MineralType("Diamond", min_depth=7, sell_price=300),
    ]
}

FORAGE: dict[Season, tuple[ForageType, ...]] = {
    Season.SPRING: (
        ForageType("Leek", Season.SPRING, 30),
        ForageType("Daffodil", Season.SPRING, 25),
    ),
    Season.SUMMER: (
        ForageType("Grape", Season.SUMMER, 60),
        ForageType("Spice Berry", Season.SUMMER, 50),
    ),
    Season.FALL: (
        ForageType("Hazelnut", Season.FALL, 70),
        ForageType("Blackberry", Season.FALL, 45),
    ),
    Season.WINTER: (
        ForageType("Winter Root", Season.WINTER, 70),
        ForageType("Crystal Fruit", Season.WINTER, 100),
    ),
}

ANIMALS: dict[str, AnimalType] = {
    animal.name: animal
    for animal in [
        AnimalType("Chicken", cost=200, product="Egg", product_price=50),
        AnimalType("Cow", cost=400, product="Milk", product_price=100),
        AnimalType("Sheep", cost=400, product="Wool", product_price=120),
    ]
}

VILLAGER_NAMES = ("Lewis", "Robin", "Linus", "Abigail")

STONE_PRICE = 10  # consolation prize for a failed mining roll


def make_bundles(copies: dict[str, int] | None = None) -> list[Bundle]:
    """Build the six bundles.

    `copies` scales how many of each item a bundle owes: per-bundle-name
    entries override the "all" entry (default 1 copy of everything).
    """
    copies = copies or {}
    contents = [
        ("Spring Crops Bundle", ("Parsnip", "Potato", "Cauliflower")),
        ("Summer Crops Bundle", ("Wheat", "Blueberry", "Melon")),
        ("Fall Crops Bundle", ("Corn", "Cranberry", "Pumpkin")),
        ("Fish Bundle", ("Sardine", "Salmon", "Tuna")),
        ("Minerals Bundle", ("Quartz", "Amethyst", "Diamond")),
        ("Animal Bundle", ("Egg", "Milk", "Wool")),
    ]
    return [
        Bundle(name, items * copies.get(name, copies.get("all", 1)))
        for name, items in contents
    ]


# Descriptions are templates; {n} is filled with the (possibly scaled) target.
GOAL_POOL: tuple[Goal, ...] = (
    Goal("gold_earned", 3000, "Earn {n}g over the course of the game"),
    Goal("crops_harvested", 10, "Harvest {n} crops"),
    Goal("fish_caught", 5, "Catch {n} fish"),
    Goal("mine_depth", 6, "Reach level {n} of the mines"),
    Goal("total_hearts", 8, "Earn {n} hearts with the villagers"),
    Goal("animals_owned", 3, "Own {n} farm animals"),
    Goal("minerals_found", 5, "Find {n} minerals"),
    Goal("forages_found", 6, "Forage {n} wild items"),
)

# Difficulty scales with the number of farmers: a lone farmer works longer
# days, while bigger teams owe larger bundles, chase more of Grandpa's
# goals, and (with a full table) attract Joja's attention faster.
ACTIONS_PER_TURN_BY_PLAYERS = {1: 4, 2: 2, 3: 2, 4: 2}
GOALS_BY_PLAYERS = {1: 4, 2: 4, 3: 5, 4: 6}
# Note: the Minerals Bundle can never ask for 3+ copies — Quartz is only
# found on mine levels 1-2, so at most two can exist per game.
BUNDLE_COPIES_BY_PLAYERS: dict[int, dict[str, int]] = {
    1: {},
    2: {},
    3: {"all": 2},
    4: {"all": 2, "Fish Bundle": 3, "Animal Bundle": 3},
}
FARM_PLOTS_BY_PLAYERS = {1: 6, 2: 6, 3: 9, 4: 8}
FAST_JOJA_PLAYERS = 3  # with this many players or more, Joja advances extra on even rounds
GOAL_FACTOR_BY_PLAYERS = {1: 1.0, 2: 1.0, 3: 1.0, 4: 2.0}

EVENT_DECK: tuple[EventCard, ...] = (
    EventCard("Rain", "Rain waters every planted crop.", "rain"),
    EventCard("Sunny Day", "A calm, pleasant day. No effect.", "none"),
    EventCard("Perfect Weather", "Another beautiful day. No effect.", "none"),
    EventCard("Joja Sale", "JojaMart lures shoppers: the Joja track advances an extra step this round.", "joja"),
    EventCard("Storm", "A wild storm — no fishing this round.", "no_fishing"),
    EventCard("Mine Collapse", "Falling rocks — no mining this round.", "no_mining"),
    EventCard("Festival", "A town festival! Befriending grants an extra heart this round.", "festival"),
    EventCard("Lucky Day", "The spirits are happy: +1 to every die roll this round.", "luck"),
    EventCard("Bountiful Harvest", "Harvest actions yield one bonus crop this round.", "bounty"),
    EventCard("Traveling Cart", "Bargain seeds! Seeds cost half price this round.", "seed_sale"),
)

SEASONS_PER_GAME = 4
ROUNDS_PER_SEASON = 5

STARTING_GOLD_BY_PLAYERS = {1: 200, 2: 200, 3: 275, 4: 250}
JOJA_TRACK_LENGTH = 24
