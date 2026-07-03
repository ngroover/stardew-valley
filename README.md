# Stardew Valley Board Game Simulator

A cooperative board game simulation inspired by *Stardew Valley: The Board
Game*. Play it interactively in your terminal with 1–4 farmers, watch a bot
play a full game, or run thousands of simulated games to study the balance.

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
Fall, and Winter, five weeks each. You **win** by completing all six
Community Center bundles *and* every one of Grandpa's goals before the year
ends. You **lose** if the Joja track fills up first (it advances every week,
faster with big groups) or if winter ends with work unfinished.

### A week (round)

1. An **event card** is revealed: rain waters your crops, storms close the
   beach, festivals bring villagers together, Joja runs a sale...
2. Each farmer takes their actions (two per week; a lone farmer takes four).
3. Watered crops grow, and the Joja track advances.

### Actions

| Where | Action |
|---|---|
| Farm | Plant seeds, water everything, harvest ready crops, tend animals |
| Pierre's General Store | Buy seeds for in-season crops |
| Marnie's Ranch | Buy a Chicken, Cow, or Sheep |
| Beach | Fish — roll a die against the fish's difficulty |
| The Mines | Mine — descend a level and find that depth's mineral |
| Cindersap Forest | Forage a wild seasonal item |
| Pelican Town | Spend time with a villager (+1 heart) |
| anywhere | *Free:* donate an item to a bundle, or sell items for gold |

Crops are season-locked: anything still growing when the season turns will
wilt. A 3-week crop like Pumpkin must be planted in week 1 or 2 — plan ahead
and keep gold in reserve.

### Professions

Each farmer has a profession with a unique edge:

- **Farmer** — each harvest yields one bonus crop
- **Fisher** — +2 on fishing rolls
- **Miner** — +2 on mining rolls
- **Forager** — forages two items at a time

### Difficulty scaling

Bigger teams take more total actions, so the valley demands more of them:
three and four farmers owe **two or three copies** of every bundle item,
chase more (and, at four, doubled) Grandpa goals, and attract Joja's
attention faster. Solo play compensates with four actions per turn — it is
the hardest way to play.

Measured with the built-in bot (500+ games per configuration), win rates
land near **35% solo, 50% for two, ~55–60% for three or four** — losing is
supposed to be common in the valley.

## Project layout

```
stardew_sim/
  models.py    # dataclasses: crops, bundles, goals, players, actions...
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

## Tuning the balance

All the knobs live at the bottom of `stardew_sim/data.py` — seed prices,
event deck, Joja track length, per-player-count scaling tables. After
changing anything, re-run the balance report:

```bash
for p in 1 2 3 4; do python3 -m stardew_sim simulate --games 500 --players $p; done
```
