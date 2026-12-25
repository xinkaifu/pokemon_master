---
name: champions-dex
description: Query and validate the Pokémon Champions VGC static ground-truth DuckDB database (species, new Mega forms, exact Lv.50 66-SP stats, Champions move power/PP patches, curated learnsets, and items/abilities in Chinese and English).
---
# Pokémon Champions Static Ground-Truth Database (`champions-dex`)

Use this skill whenever answering questions, verifying in-game numbers, or building data/modeling pipelines in `pokemon_master`.

## Key Commands

Run from `/home/antigravity/xinkaifu/pokemon_master`:

```bash
# Sync/rebuild DuckDB from smogon/pokemon-showdown (+ data/mods/champions) & official Chinese translations
uv run pm sync          # add --force to re-download latest upstream commit
uv run pm daily-check   # compare baseline vs upstream Showdown, auto-sync, and generate morning report

# Run all 6 database integrity checks + pytest suite
uv run pm validate
uv run pytest

# Cross-check any Pokémon, Mega form, 66-SP training spread, or move (EN or ZH)
uv run pm inspect "超级烈咬陆鲨Z"
uv run pm calc "大狃拉" --nature 固执 --sp 2/32/0/0/0/32
uv run pm moves "长毛巨魔"
uv run pm move "守住"
uv run pm modified-moves
```

## Python SDK

```python
from pokemon_master.db import ChampionsDex

with ChampionsDex() as dex:
    sp = dex.get_species("Garchomp-Mega-Z")
    stats = dex.calc_stats("大狃拉", nature="Adamant", sp_spread="2/32/0/0/0/32")
    learnset_df = dex.get_learnset("炽焰咆哮虎")
    speed_df = dex.speed_tiers()
```

## Domain Invariants
- **Level 50 Stat Points (SP)**: Fixed 31 IVs; `0..32` SP per stat, `66` total SP (`HP = Base + SP + 75`; other stats `floor(floor((Base + SP + 20) * NatureMult) / 100)`).
- **Champions Battle PP**: Raw PP > 20 is capped to 20, then converted via `(pp // 5 + 1) * 4` (`8 / 12 / 16 / 20 PP`) unless `noPPBoosts`.
- **Curated Movepools & Legality**: Always respect `is_champions_legal` and `learnsets` derived from `data/mods/champions/` rather than mainline Gen 9 transfer movepools.
