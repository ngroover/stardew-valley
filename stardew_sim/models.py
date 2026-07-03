"""Core data types for the Stardew Valley board game simulator."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from enum import Enum


class Season(Enum):
    SPRING = "Spring"
    SUMMER = "Summer"
    FALL = "Fall"
    WINTER = "Winter"

    @property
    def order(self) -> int:
        return list(Season).index(self)


class Location(Enum):
    FARM = "Farm"
    GENERAL_STORE = "Pierre's General Store"
    RANCH = "Marnie's Ranch"
    BEACH = "Beach"
    MINES = "The Mines"
    FOREST = "Cindersap Forest"
    TOWN = "Pelican Town"


class Profession(Enum):
    FARMER = "Farmer"
    FISHER = "Fisher"
    MINER = "Miner"
    FORAGER = "Forager"


@dataclass(frozen=True)
class CropType:
    name: str
    seasons: tuple[Season, ...]  # multi-season crops (Corn, Wheat) span two
    seed_cost: int
    growth_rounds: int
    sell_price: int


@dataclass(frozen=True)
class FishType:
    name: str
    seasons: tuple[Season, ...]  # when this fish can be caught
    waters: str  # river / lake / ocean / night — flavor and bundle grouping
    difficulty: int  # roll of d6 + bonuses must meet or beat this
    sell_price: int


@dataclass(frozen=True)
class MineLootType:
    """Anything found in the mines: ores, minerals, gems, or monster drops."""

    name: str
    min_depth: int  # mine level required before this can be found
    sell_price: int


@dataclass(frozen=True)
class ForageType:
    name: str
    season: Season
    sell_price: int


@dataclass(frozen=True)
class AnimalType:
    name: str
    cost: int
    products: tuple[str, ...]  # everything this animal yields per tending


@dataclass(frozen=True)
class TreeType:
    name: str  # the fruit's name; the sapling is f"{name} Sapling"
    cost: int
    fruit: str
    season: Season  # the season this tree bears fruit
    fruit_price: int


@dataclass
class PlantedTree:
    tree: TreeType
    growth: int = 0

    MATURE_ROUNDS = 3

    @property
    def mature(self) -> bool:
        return self.growth >= self.MATURE_ROUNDS


@dataclass
class PlantedCrop:
    crop: CropType
    growth: int = 0
    watered: bool = False

    @property
    def ready(self) -> bool:
        return self.growth >= self.crop.growth_rounds


@dataclass
class Villager:
    name: str
    hearts: int = 0

    MAX_HEARTS = 4


@dataclass
class Bundle:
    """A Community Center bundle, belonging to one of the Center's rooms.

    `required` may list an item more than once."""

    name: str
    room: str
    required: tuple[str, ...]
    donated: Counter[str] = field(default_factory=Counter)

    @property
    def complete(self) -> bool:
        need = Counter(self.required)
        return all(self.donated[item] >= n for item, n in need.items())

    @property
    def missing(self) -> tuple[str, ...]:
        need = Counter(self.required)
        need.subtract(self.donated)
        return tuple(item for item, n in need.items() for _ in range(max(0, n)))


@dataclass(frozen=True)
class Goal:
    """One of Grandpa's goals: reach `target` on the named game metric."""

    metric: str  # key understood by Game.metric_value()
    target: int
    description: str


@dataclass(frozen=True)
class EventCard:
    name: str
    description: str
    effect: str  # keyword handled by the game engine
    seasons: tuple[Season, ...] = ()  # empty means any season


@dataclass
class Player:
    name: str
    profession: Profession
    location: Location = Location.FARM

    @property
    def fishing_bonus(self) -> int:
        return 2 if self.profession is Profession.FISHER else 0

    @property
    def mining_bonus(self) -> int:
        return 2 if self.profession is Profession.MINER else 0


@dataclass(frozen=True)
class Action:
    """A single choice a player can make on their turn.

    `kind` is the verb; `target` optionally names a crop/fish/mineral/etc.
    Free actions (selling, donating) do not consume an action point.
    """

    kind: str
    target: str = ""
    free: bool = False
    label: str = ""
    count: int = 0  # for buy_seed: how many to buy (0 = as many as fit)

    def __str__(self) -> str:
        return self.label or (f"{self.kind} {self.target}".strip())
