"""Game content: crops, fish, mine loot, forage, animals, bundles, goals, events.

Item names, seasons, and bundle contents follow Stardew Valley; prices and
growth times are adapted to the simulator's weekly rounds (the video game's
regrowing crops and quality tiers don't map onto a board game economy).
"""

from __future__ import annotations

from .models import (
    AnimalType,
    Bundle,
    CropType,
    EventCard,
    FishType,
    ForageType,
    Goal,
    MineLootType,
    Season,
    TreeType,
)

SPRING, SUMMER, FALL, WINTER = Season

CROPS: dict[str, CropType] = {
    crop.name: crop
    for crop in [
        # name, seasons, seed cost, growth (weeks), sell price
        CropType("Parsnip", (SPRING,), 20, 1, 35),
        CropType("Garlic", (SPRING,), 40, 1, 60),
        CropType("Green Bean", (SPRING,), 60, 2, 80),
        CropType("Potato", (SPRING,), 50, 2, 100),
        CropType("Kale", (SPRING,), 70, 2, 110),
        CropType("Strawberry", (SPRING,), 100, 2, 120),
        CropType("Cauliflower", (SPRING,), 80, 3, 175),
        CropType("Rhubarb", (SPRING,), 100, 3, 220),
        CropType("Wheat", (SUMMER, FALL), 10, 1, 25),
        CropType("Hot Pepper", (SUMMER,), 40, 1, 45),
        CropType("Tomato", (SUMMER,), 50, 2, 90),
        CropType("Radish", (SUMMER,), 40, 2, 90),
        CropType("Poppy", (SUMMER,), 100, 2, 140),
        CropType("Sunflower", (SUMMER, FALL), 60, 2, 80),
        CropType("Corn", (SUMMER, FALL), 75, 2, 125),
        CropType("Blueberry", (SUMMER,), 80, 2, 150),
        CropType("Red Cabbage", (SUMMER,), 100, 2, 260),
        CropType("Melon", (SUMMER,), 80, 3, 250),
        CropType("Bok Choy", (FALL,), 50, 1, 80),
        CropType("Amaranth", (FALL,), 70, 2, 150),
        CropType("Beet", (FALL,), 20, 1, 100),
        CropType("Eggplant", (FALL,), 20, 2, 70),
        CropType("Yam", (FALL,), 60, 2, 160),
        CropType("Artichoke", (FALL,), 30, 2, 160),
        CropType("Cranberries", (FALL,), 120, 2, 180),
        CropType("Pumpkin", (FALL,), 100, 3, 320),
    ]
}

FISH: dict[str, FishType] = {
    fish.name: fish
    for fish in [
        # name, seasons, waters, difficulty (d6 roll to meet), sell price
        FishType("Sunfish", (SPRING, SUMMER), "river", 3, 30),
        FishType("Chub", (SPRING, SUMMER, FALL, WINTER), "river", 3, 50),
        FishType("Rainbow Trout", (SUMMER,), "river", 4, 65),
        FishType("Shad", (SPRING, SUMMER, FALL), "river", 5, 60),
        FishType("Pike", (SUMMER, WINTER), "river", 6, 100),
        FishType("Catfish", (SPRING, FALL), "river", 7, 200),
        FishType("Tiger Trout", (FALL, WINTER), "river", 6, 150),
        FishType("Salmon", (FALL,), "river", 5, 75),
        FishType("Carp", (SPRING, SUMMER, FALL, WINTER), "lake", 3, 30),
        FishType("Bullhead", (SPRING, SUMMER, FALL, WINTER), "lake", 4, 75),
        FishType("Largemouth Bass", (SPRING, SUMMER, FALL, WINTER), "lake", 5, 100),
        FishType("Sturgeon", (SUMMER, WINTER), "lake", 7, 200),
        FishType("Perch", (WINTER,), "lake", 4, 55),
        FishType("Anchovy", (SPRING, FALL), "ocean", 3, 30),
        FishType("Sardine", (SPRING, FALL, WINTER), "ocean", 3, 40),
        FishType("Red Snapper", (SUMMER, FALL), "ocean", 4, 50),
        FishType("Tilapia", (SUMMER, FALL), "ocean", 4, 75),
        FishType("Tuna", (SUMMER, WINTER), "ocean", 6, 100),
        FishType("Albacore", (FALL, WINTER), "ocean", 5, 75),
        FishType("Pufferfish", (SUMMER,), "ocean", 8, 200),
        FishType("Bream", (SPRING, SUMMER, FALL, WINTER), "night", 4, 45),
        FishType("Eel", (SPRING, FALL), "night", 6, 85),
        FishType("Walleye", (FALL, WINTER), "night", 6, 105),
        FishType("Squid", (WINTER,), "night", 6, 80),
    ]
}

# Ores, minerals, and gems, by the mine level where they first appear.
MINE_LOOT: dict[str, MineLootType] = {
    loot.name: loot
    for loot in [
        MineLootType("Copper Ore", 1, 15),
        MineLootType("Quartz", 1, 25),
        MineLootType("Earth Crystal", 2, 50),
        MineLootType("Topaz", 2, 80),
        MineLootType("Amethyst", 3, 100),
        MineLootType("Iron Ore", 4, 30),
        MineLootType("Frozen Geode", 5, 100),
        MineLootType("Frozen Tear", 5, 75),
        MineLootType("Jade", 5, 200),
        MineLootType("Red Mushroom", 6, 75),
        MineLootType("Aquamarine", 6, 180),
        MineLootType("Gold Ore", 7, 60),
        MineLootType("Fire Quartz", 8, 100),
        MineLootType("Ruby", 8, 250),
        MineLootType("Emerald", 9, 250),
        MineLootType("Purple Mushroom", 9, 250),
        MineLootType("Diamond", 10, 300),
        MineLootType("Prismatic Shard", 12, 500),
    ]
}

# Monster drops, gathered with the hunt action once the mines are entered.
MONSTER_LOOT: dict[str, MineLootType] = {
    loot.name: loot
    for loot in [
        MineLootType("Slime", 1, 5),
        MineLootType("Bat Wing", 3, 30),
        MineLootType("Solar Essence", 6, 40),
        MineLootType("Void Essence", 8, 50),
    ]
}

FORAGE: dict[Season, tuple[ForageType, ...]] = {
    SPRING: (
        ForageType("Wild Horseradish", SPRING, 50),
        ForageType("Daffodil", SPRING, 30),
        ForageType("Leek", SPRING, 60),
        ForageType("Dandelion", SPRING, 40),
    ),
    SUMMER: (
        ForageType("Grape", SUMMER, 80),
        ForageType("Spice Berry", SUMMER, 80),
        ForageType("Sweet Pea", SUMMER, 50),
        ForageType("Fiddlehead Fern", SUMMER, 90),
        ForageType("Sea Urchin", SUMMER, 160),
    ),
    FALL: (
        ForageType("Common Mushroom", FALL, 40),
        ForageType("Wild Plum", FALL, 80),
        ForageType("Hazelnut", FALL, 90),
        ForageType("Blackberry", FALL, 25),
    ),
    WINTER: (
        ForageType("Winter Root", WINTER, 70),
        ForageType("Crystal Fruit", WINTER, 150),
        ForageType("Snow Yam", WINTER, 100),
        ForageType("Crocus", WINTER, 60),
        ForageType("Nautilus Shell", WINTER, 120),
    ),
}

ANIMALS: dict[str, AnimalType] = {
    animal.name: animal
    for animal in [
        AnimalType("Chicken", cost=200, products=("Egg",)),
        AnimalType("Duck", cost=400, products=("Duck Egg", "Duck Feather")),
        AnimalType("Cow", cost=400, products=("Milk",)),
        AnimalType("Sheep", cost=400, products=("Wool",)),
        AnimalType("Goat", cost=500, products=("Goat Milk",)),
        AnimalType("Rabbit", cost=600, products=("Wool", "Rabbit's Foot")),
        AnimalType("Pig", cost=800, products=("Truffle",)),
    ]
}

ANIMAL_PRODUCT_PRICES: dict[str, int] = {
    "Egg": 50,
    "Duck Egg": 80,
    "Duck Feather": 120,
    "Milk": 100,
    "Wool": 120,
    "Goat Milk": 150,
    "Rabbit's Foot": 250,
    "Truffle": 300,
}

# Fruit trees: saplings from Pierre's mature in 3 weeks, then bear one fruit
# per week (collected while tending) during their season.
TREES: dict[str, TreeType] = {
    tree.name: tree
    for tree in [
        TreeType("Cherry", cost=250, fruit="Cherry", season=SPRING, fruit_price=80),
        TreeType("Apricot", cost=200, fruit="Apricot", season=SPRING, fruit_price=60),
        TreeType("Orange", cost=250, fruit="Orange", season=SUMMER, fruit_price=100),
        TreeType("Peach", cost=300, fruit="Peach", season=SUMMER, fruit_price=140),
        TreeType("Apple", cost=250, fruit="Apple", season=FALL, fruit_price=100),
        TreeType("Pomegranate", cost=300, fruit="Pomegranate", season=FALL, fruit_price=140),
    ]
}

ORCHARD_LIMIT = 6

# Tapping forest trees: once per resin per week, a guaranteed yield.
TAPS: dict[str, int] = {"Maple Syrup": 200, "Oak Resin": 150}

CART_MARKUP = 2  # the Traveling Cart sells forage at this multiple of its price

VILLAGER_NAMES = (
    "Abigail", "Alex", "Elliott", "Emily", "Haley", "Harvey",
    "Leah", "Maru", "Penny", "Sam", "Sebastian", "Shane",
    "Lewis", "Linus",
)

STONE_PRICE = 10  # consolation prize for a failed mining roll

# Crafting: the farm's furnace and artisan machines turn one input into one
# output (adapted from the video game's multi-input, timed machines).
# output -> (input, sell price of the output)
RECIPES: dict[str, tuple[str, int]] = {
    "Copper Bar": ("Copper Ore", 60),
    "Iron Bar": ("Iron Ore", 120),
    "Gold Bar": ("Gold Ore", 250),
    "Mayonnaise": ("Egg", 90),
    "Duck Mayonnaise": ("Duck Egg", 150),
    "Cheese": ("Milk", 180),
    "Goat Cheese": ("Goat Milk", 250),
    "Cloth": ("Wool", 220),
    "Truffle Oil": ("Truffle", 450),
    "Fried Egg": ("Egg", 60),
    "Maki Roll": ("Carp", 220),
    "Wine": ("Grape", 240),
}

# The Vault asks for gold, not items.
VAULT_TIERS = (400, 800, 1200)
VAULT_ITEMS: dict[str, int] = {f"{amount}g Donation": amount for amount in VAULT_TIERS}


def make_bundles() -> list[Bundle]:
    """Every Community Center bundle; each game deals a subset of these."""
    contents = [
        ("Crafts Room", "Spring Foraging Bundle",
         ("Wild Horseradish", "Daffodil", "Leek", "Dandelion")),
        ("Crafts Room", "Summer Foraging Bundle",
         ("Grape", "Spice Berry", "Sweet Pea")),
        ("Crafts Room", "Fall Foraging Bundle",
         ("Common Mushroom", "Wild Plum", "Hazelnut", "Blackberry")),
        ("Crafts Room", "Winter Foraging Bundle",
         ("Winter Root", "Crystal Fruit", "Snow Yam", "Crocus")),
        ("Pantry", "Spring Crops Bundle",
         ("Parsnip", "Green Bean", "Cauliflower", "Potato")),
        ("Pantry", "Summer Crops Bundle",
         ("Tomato", "Hot Pepper", "Blueberry", "Melon")),
        ("Pantry", "Fall Crops Bundle",
         ("Corn", "Eggplant", "Pumpkin", "Yam")),
        ("Pantry", "Animal Bundle",
         ("Egg", "Duck Egg", "Milk", "Goat Milk", "Wool")),
        ("Pantry", "Artisan Bundle",
         ("Truffle Oil", "Cloth", "Goat Cheese", "Cheese")),
        ("Fish Tank", "River Fish Bundle",
         ("Sunfish", "Catfish", "Shad", "Tiger Trout")),
        ("Fish Tank", "Lake Fish Bundle",
         ("Largemouth Bass", "Carp", "Bullhead", "Sturgeon")),
        ("Fish Tank", "Ocean Fish Bundle",
         ("Sardine", "Tuna", "Red Snapper", "Tilapia")),
        ("Fish Tank", "Night Fishing Bundle",
         ("Walleye", "Bream", "Eel")),
        ("Boiler Room", "Blacksmith's Bundle",
         ("Copper Bar", "Iron Bar", "Gold Bar")),
        ("Boiler Room", "Geologist's Bundle",
         ("Quartz", "Earth Crystal", "Frozen Tear", "Fire Quartz")),
        ("Boiler Room", "Adventurer's Bundle",
         ("Slime", "Bat Wing", "Solar Essence", "Void Essence")),
        ("Bulletin Board", "Chef's Bundle",
         ("Maple Syrup", "Fiddlehead Fern", "Truffle", "Poppy", "Maki Roll", "Fried Egg")),
        ("Bulletin Board", "Dye Bundle",
         ("Red Mushroom", "Sea Urchin", "Sunflower", "Duck Feather", "Aquamarine", "Red Cabbage")),
        ("Bulletin Board", "Field Research Bundle",
         ("Purple Mushroom", "Nautilus Shell", "Chub", "Frozen Geode")),
        ("Bulletin Board", "Fodder Bundle",
         ("Wheat", "Wheat", "Wheat", "Wheat", "Corn", "Corn")),
        ("Bulletin Board", "Enchanter's Bundle",
         ("Oak Resin", "Wine", "Rabbit's Foot", "Pomegranate")),
        ("Vault", "Vault Bundle", tuple(VAULT_ITEMS)),
    ]
    return [Bundle(name, room, items) for room, name, items in contents]


# Descriptions are templates; {n} is filled with the (possibly scaled) target.
GOAL_POOL: tuple[Goal, ...] = (
    Goal("gold_earned", 3000, "Earn {n}g over the course of the game"),
    Goal("crops_harvested", 10, "Harvest {n} crops"),
    Goal("fish_caught", 6, "Catch {n} fish"),
    Goal("mine_depth", 8, "Reach level {n} of the mines"),
    Goal("total_hearts", 10, "Earn {n} hearts with the villagers"),
    Goal("animals_owned", 4, "Own {n} farm animals"),
    Goal("minerals_found", 6, "Find {n} ores, minerals, or gems"),
    Goal("forages_found", 8, "Forage {n} wild items"),
    Goal("monster_loot_found", 3, "Collect {n} monster trophies in the mines"),
    Goal("goods_crafted", 4, "Craft {n} artisan goods or metal bars"),
    Goal("trees_owned", 3, "Grow {n} fruit trees in the orchard"),
)

# Difficulty scales with the number of farmers: a lone farmer works longer
# days, while bigger teams are dealt more bundle cards, chase more of
# Grandpa's goals, and attract Joja's attention faster.
ACTIONS_PER_TURN_BY_PLAYERS = {1: 4, 2: 2, 3: 2, 4: 2}
GOALS_BY_PLAYERS = {1: 4, 2: 4, 3: 5, 4: 6}
BUNDLES_DEALT_BY_PLAYERS = {1: 4, 2: 5, 3: 11, 4: 15}
FARM_PLOTS_BY_PLAYERS = {1: 6, 2: 6, 3: 8, 4: 8}
FAST_JOJA_PLAYERS = 99  # disabled: big teams are dealt more bundles instead
GOAL_FACTOR_BY_PLAYERS = {1: 0.75, 2: 0.75, 3: 1.0, 4: 1.25}

EVENT_DECK: tuple[EventCard, ...] = (
    # year-round weather and news
    EventCard("Rain", "Rain waters every planted crop.", "rain", (SPRING, SUMMER, FALL)),
    EventCard("Sunny Day", "A calm, pleasant day. No effect.", "none"),
    EventCard("Perfect Weather", "Another beautiful day. No effect.", "none"),
    EventCard("Joja Sale", "JojaMart lures shoppers: the Joja track advances an extra step this round.", "joja"),
    EventCard("Storm", "A wild storm — no fishing this round.", "no_fishing"),
    EventCard("Mine Collapse", "Falling rocks — no mining or hunting this round.", "no_mining"),
    EventCard("Lucky Day", "The spirits are happy: +1 to every die roll this round.", "luck"),
    EventCard("Traveling Cart",
              "Seeds are half price, and the cart sells wild goods from every season at a markup.",
              "cart"),
    EventCard("Meteorite", "A meteorite fell in the night: +2 to mining rolls this round.", "meteorite"),
    EventCard("Crop Fairy", "A fairy visits the farm: one growing crop matures instantly.", "fairy",
              (SPRING, SUMMER, FALL)),
    # seasonal festivals
    EventCard("Egg Festival", "Festival stalls sell seeds at half price this round.", "seed_sale", (SPRING,)),
    EventCard("Flower Dance", "Dance together: befriending grants an extra heart this round.", "festival", (SPRING,)),
    EventCard("Luau", "The whole town shares soup: befriending grants an extra heart this round.", "festival", (SUMMER,)),
    EventCard("Moonlight Jellies", "A dazzling night at the docks: +1 to every die roll this round.", "luck", (SUMMER,)),
    EventCard("Stardew Valley Fair", "Fair prizes! Harvest actions yield one bonus crop this round.", "bounty", (FALL,)),
    EventCard("Spirit's Eve", "A spooky maze raises spirits: +1 to every die roll this round.", "luck", (FALL,)),
    EventCard("Festival of Ice", "Ice-fishing contest: +2 to fishing rolls this round.", "ice_fishing", (WINTER,)),
    EventCard("Night Market", "Merchant boats pay a premium: sales earn 50% more this round.", "market", (WINTER,)),
    EventCard("Feast of the Winter Star", "Secret gifts: befriending grants an extra heart this round.", "festival", (WINTER,)),
)

SEASONS_PER_GAME = 4
ROUNDS_PER_SEASON = 5

STARTING_GOLD_BY_PLAYERS = {1: 200, 2: 200, 3: 275, 4: 250}
JOJA_TRACK_LENGTH = 24
