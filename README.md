# Stardew Valley Board Game Simulator

A cooperative board game simulation inspired by *Stardew Valley: The Board
Game*, stocked with content from Stardew Valley itself: the Community
Center's rooms and bundles, season-locked crops, seasonal fish across four
waters, the mine's ore-and-gem ladder, monster hunting, farm animals, wild
forage, villagers, and festival events.

Play it interactively in your terminal with 1–4 farmers, watch a bot play a
full game, or run thousands of simulated games to study the balance.

Pure Python 3.11+, no dependencies.

## Quick start

```bash
# Play an interactive game (2 farmers by default)
python3 -m stardew_sim play --players 2

# Watch the bot play one full game, with the complete event log
python3 -m stardew_sim demo --players 2 --seed 42

# Run a Monte Carlo balance report
python3 -m stardew_sim simulate --games 500 --players 3

# Run the tests
python3 -m unittest discover -s tests
```

Every command accepts `--seed` for reproducible games.

## The game

You and your fellow farmers work together through one year — Spring, Summer,
Fall, and Winter, five weeks each. At setup, the game deals a hand of
**Community Center bundle cards** (more cards for bigger teams) and a set of
**Grandpa's goals**. You **win** by completing every dealt bundle *and*
every goal before the year ends. You **lose** if the Joja track fills up
first, or if winter ends with work unfinished.

### A week (round)

1. An **event card** is revealed. Some are year-round weather (rain waters
   your crops, storms close the waters, a meteorite cracks open the mines);
   others are that season's festivals — the Egg Festival, the Luau, the
   Stardew Valley Fair, the Night Market...
2. Each farmer takes their actions (two per week; a lone farmer takes four).
3. Watered crops grow, and the Joja track advances.

### Actions

| Where | Action |
|---|---|
| Farm | Plant seeds, water everything, harvest ready crops, tend the farm, craft and cook |
| Pierre's General Store | Buy seeds for in-season crops, and fruit tree saplings |
| Marnie's Ranch | Buy a Chicken, Duck, Cow, Goat, Sheep, Rabbit, or Pig |
| The waters | Fish the river, lake, ocean, or night waters — roll against the fish's difficulty |
| The Mines | Mine (descend a level and take loot unlocked at that depth) or hunt monsters for their drops |
| Cindersap Forest | Forage two wild seasonal items (the Forager takes three), or tap the trees for Maple Syrup and Oak Resin |
| Pelican Town | Spend time with a villager (+1 heart) |
| anywhere | *Free:* donate items (or gold, for the Vault) to bundles, or sell for gold |

**Crafting and cooking**: the farm's furnace, machines, and kitchen turn
what you have into what the Center wants — ores smelt into bars for the
Blacksmith's Bundle; Milk, Goat Milk, Wool, Eggs, and Truffles become
Cheese, Goat Cheese, Cloth, Mayonnaise, and Truffle Oil; a Grape becomes
Wine, a Carp becomes a Maki Roll, an Egg becomes a Fried Egg. One action
converts everything of one kind you're holding, always at a profit.

**The orchard**: saplings from Pierre's mature in three weeks and then bear
fruit — Cherries and Apricots in spring, Oranges and Peaches in summer,
Apples and Pomegranates in fall — collected while tending the farm. Ducks
shed Duck Feathers, and Rabbits give Wool and the occasional Rabbit's Foot.

**The Traveling Cart**: when its event card turns up, it sells seeds at
half price and wild goods from *every* season at double price — the only
way to buy an out-of-season forageable you missed.

Everything is seasonal: crops wilt when their season ends (Corn and Wheat
span two seasons), each fish has its own calendar, and every season has its
own forage. A 3-week crop like Pumpkin must be planted by week 2 — plan
ahead and keep gold in reserve.

### The Community Center

Bundle cards are dealt from the Center's six rooms:

- **Crafts Room** — Spring/Summer/Fall/Winter Foraging bundles
- **Pantry** — Spring/Summer/Fall Crops, Animal, and Artisan bundles
- **Fish Tank** — River, Lake, Ocean, and Night Fishing bundles
- **Boiler Room** — Blacksmith's (smelted bars), Geologist's (minerals),
  and Adventurer's (monster loot) bundles
- **Bulletin Board** — Chef's (cooking and fine ingredients), Dye (colorful
  finds from every corner of the valley), Field Research, Fodder, and
  Enchanter's (Oak Resin, Wine, a Rabbit's Foot, a Pomegranate) bundles
- **Vault** — three escalating donations of pure gold

All 22 bundles of the Community Center are in the deck.

### The Mines

Each successful mining roll descends one level and yields loot unlocked at
that depth — from Copper Ore and Quartz near the surface, through Amethyst,
Jade, and Gold Ore, down to Diamonds at level 10 and a Prismatic Shard at
level 12. Once inside, farmers can instead hunt monsters for Slime, Bat
Wings, Solar Essence, and Void Essence.

### Professions

Each farmer has a profession with a unique edge:

- **Farmer** — each harvest yields one bonus crop
- **Fisher** — +2 on fishing rolls
- **Miner** — +2 on mining and hunting rolls
- **Forager** — forages three items at a time

### Difficulty scaling

Bigger teams take more total actions, so they are dealt more bundle cards
(a full table gets 15 of the 22) and chase more, and larger, Grandpa goals;
a lone farmer takes four actions per turn and a smaller hand. Measured with
the built-in bot (500 games per configuration), win rates land near
**42–47% across every player count** — losing is supposed to be common in
the valley.

## Project layout

```
stardew_sim/
  models.py    # dataclasses: crops, fish, bundles, goals, players, actions...
  data.py      # all game content and tuning constants
  game.py      # the engine: turn structure, rules, win/loss
  bot.py       # heuristic autoplayer + Monte Carlo simulate()
  cli.py       # interactive terminal interface
  __main__.py  # `python3 -m stardew_sim {play,demo,simulate}`
tests/         # unittest suite covering rules, endings, and the bot
```

The engine is driver-agnostic: `Game` exposes `start_round()`,
`available_actions(player)`, `perform(player, action)`, and `end_round()`,
so new frontends (web UI, smarter bots, RL agents) only need to implement
the loop shown in `game.py`'s docstring.

## Fidelity notes

Item names, seasons, bundle contents, and the shape of the year follow
Stardew Valley; prices and growth times are adapted to the simulator's
weekly rounds and small co-op economy. Deliberate simplifications: crafting
and cooking are one-input/one-output with no machine timers (a Maki Roll
needs one Carp; Wine needs one Grape), tapping needs no placed tappers, and
there are no quality tiers or crop regrowth. Adding content is a one-line
change in `data.py`.

## Tuning the balance

All the knobs live at the bottom of `stardew_sim/data.py` — seed prices,
the event deck, Joja track length, per-player-count scaling tables. After
changing anything, re-run the balance report:

```bash
for p in 1 2 3 4; do python3 -m stardew_sim simulate --games 500 --players $p; done
```
