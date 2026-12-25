"""Pokémon Champions Level 50 Stat Points (SP) and Move PP calculation kernel.

Aligned bit-for-bit with `smogon/pokemon-showdown/data/mods/champions/scripts.ts`.
"""

from __future__ import annotations

from dataclasses import dataclass

STAT_KEYS: tuple[str, ...] = ("hp", "atk", "def", "spa", "spd", "spe")
MAX_SP_PER_STAT = 32
MAX_TOTAL_SP = 66


@dataclass(frozen=True, slots=True)
class NatureInfo:
    name_en: str
    name_zh: str
    plus: str | None
    minus: str | None


NATURES: dict[str, NatureInfo] = {
    "hardy": NatureInfo("Hardy", "勤奋", None, None),
    "lonely": NatureInfo("Lonely", "怕寂寞", "atk", "def"),
    "brave": NatureInfo("Brave", "勇敢", "atk", "spe"),
    "adamant": NatureInfo("Adamant", "固执", "atk", "spa"),
    "naughty": NatureInfo("Naughty", "顽皮", "atk", "spd"),
    "bold": NatureInfo("Bold", "大胆", "def", "atk"),
    "docile": NatureInfo("Docile", "坦率", None, None),
    "relaxed": NatureInfo("Relaxed", "悠闲", "def", "spe"),
    "impish": NatureInfo("Impish", "淘气", "def", "spa"),
    "lax": NatureInfo("Lax", "乐天", "def", "spd"),
    "timid": NatureInfo("Timid", "胆小", "spe", "atk"),
    "hasty": NatureInfo("Hasty", "急躁", "spe", "def"),
    "serious": NatureInfo("Serious", "认真", None, None),
    "jolly": NatureInfo("Jolly", "爽朗", "spe", "spa"),
    "naive": NatureInfo("Naive", "天真", "spe", "spd"),
    "modest": NatureInfo("Modest", "内敛", "spa", "atk"),
    "mild": NatureInfo("Mild", "慢吞吞", "spa", "def"),
    "quiet": NatureInfo("Quiet", "冷静", "spa", "spe"),
    "bashful": NatureInfo("Bashful", "害羞", None, None),
    "rash": NatureInfo("Rash", "马虎", "spa", "spd"),
    "calm": NatureInfo("Calm", "温和", "spd", "atk"),
    "gentle": NatureInfo("Gentle", "温顺", "spd", "def"),
    "sassy": NatureInfo("Sassy", "自大", "spd", "spe"),
    "careful": NatureInfo("Careful", "慎重", "spd", "spa"),
    "quirky": NatureInfo("Quirky", "浮躁", None, None),
}

_NATURE_ZH_TO_KEY: dict[str, str] = {info.name_zh: key for key, info in NATURES.items()}


def resolve_nature(nature: str) -> NatureInfo:
    """Resolve an English or Chinese nature name to `NatureInfo`."""
    cleaned = nature.strip()
    key = cleaned.lower()
    if key in NATURES:
        return NATURES[key]
    if cleaned in _NATURE_ZH_TO_KEY:
        return NATURES[_NATURE_ZH_TO_KEY[cleaned]]
    raise ValueError(f"Unknown nature: {nature!r}. Expected one of 25 official natures (EN/ZH).")


def validate_sp_spread(sp: dict[str, int], *, allow_under_max: bool = True) -> dict[str, int]:
    """Validate a 6-stat Champions Stat Points mapping (0..32 each, total <= 66)."""
    normalized: dict[str, int] = {}
    for k in STAT_KEYS:
        val = int(sp.get(k, 0))
        if val < 0 or val > MAX_SP_PER_STAT:
            raise ValueError(
                f"Stat Point for '{k}' must be between 0 and {MAX_SP_PER_STAT}, got {val}."
            )
        normalized[k] = val
    total = sum(normalized.values())
    if total > MAX_TOTAL_SP:
        raise ValueError(
            f"Total Stat Points cannot exceed {MAX_TOTAL_SP}, got {total} ({normalized})."
        )
    if not allow_under_max and total != MAX_TOTAL_SP:
        raise ValueError(f"Expected full {MAX_TOTAL_SP} Stat Points, got {total}.")
    return normalized


def parse_sp_spread(spread: str | dict[str, int] | list[int] | tuple[int, ...]) -> dict[str, int]:
    """Parse `'2/32/0/0/0/32'` (HP/Atk/Def/SpA/SpD/Spe), sequence, or dict into a validated SP dict."""
    if isinstance(spread, dict):
        return validate_sp_spread(spread)
    if isinstance(spread, str):
        parts = [p.strip() for p in spread.replace(",", "/").split("/") if p.strip() != ""]
        if len(parts) != 6:
            raise ValueError(
                f"SP spread string must have 6 values (HP/Atk/Def/SpA/SpD/Spe), got {spread!r}."
            )
        values = [int(p) for p in parts]
    else:
        if len(spread) != 6:
            raise ValueError(f"SP spread sequence must have 6 values, got {len(spread)}.")
        values = [int(v) for v in spread]
    return validate_sp_spread(dict(zip(STAT_KEYS, values, strict=True)))


def ev_to_sp(ev: int) -> int:
    """Convert legacy Level 50 Effort Value (0..252) to Champions Stat Points (0..32)."""
    if ev < 0 or ev > 255:
        raise ValueError(f"EV out of range (0..255): {ev}")
    if ev == 0:
        return 0
    return min(MAX_SP_PER_STAT, (ev + 4) // 8)


def sp_to_ev(sp: int) -> int:
    """Convert Champions Stat Points (0..32) to legacy Level 50 Effort Value (0 or 8*SP - 4)."""
    if sp < 0 or sp > MAX_SP_PER_STAT:
        raise ValueError(f"SP out of range (0..{MAX_SP_PER_STAT}): {sp}")
    return 0 if sp == 0 else (8 * sp - 4)


def _trunc16(n: int) -> int:
    """16-bit unsigned truncation matching Showdown `this.trunc(val, 16)`."""
    return n & 0xFFFF


def calc_stat_lv50(
    stat_name: str,
    base_stat: int,
    sp: int = 0,
    nature: str | NatureInfo = "Serious",
    *,
    species_id: str | None = None,
) -> int:
    """Calculate exact Level 50 stat in Pokémon Champions (`mods/champions/scripts.ts`)."""
    if stat_name not in STAT_KEYS:
        raise ValueError(f"Invalid stat name: {stat_name!r}")
    if sp < 0 or sp > MAX_SP_PER_STAT:
        raise ValueError(f"SP must be in 0..{MAX_SP_PER_STAT}, got {sp}")

    if stat_name == "hp":
        if species_id == "shedinja" or base_stat == 1:
            return 1
        return base_stat + sp + 75

    nat = resolve_nature(nature) if isinstance(nature, str) else nature
    stat = base_stat + sp + 20
    if nat.plus == stat_name and nat.minus != stat_name:
        stat = _trunc16(stat * 110) // 100
    elif nat.minus == stat_name and nat.plus != stat_name:
        stat = _trunc16(stat * 90) // 100
    return stat


def calc_all_stats_lv50(
    base_stats: dict[str, int],
    nature: str | NatureInfo = "Serious",
    sp_spread: str | dict[str, int] | list[int] | tuple[int, ...] = (0, 0, 0, 0, 0, 0),
    *,
    species_id: str | None = None,
) -> dict[str, int]:
    """Calculate all six Level 50 stats for a Pokémon given nature and Stat Points."""
    sp_map = parse_sp_spread(sp_spread)
    nat = resolve_nature(nature) if isinstance(nature, str) else nature
    return {
        k: calc_stat_lv50(k, int(base_stats[k]), sp_map[k], nat, species_id=species_id)
        for k in STAT_KEYS
    }


def calc_lv50_benchmarks(
    base_stats: dict[str, int], *, species_id: str | None = None
) -> dict[str, int]:
    """Precompute key Level 50 stat and speed benchmarks for instant lookup."""
    min_spe_neg = calc_stat_lv50("spe", base_stats["spe"], 0, "Brave", species_id=species_id)
    base_spe_0 = calc_stat_lv50("spe", base_stats["spe"], 0, "Serious", species_id=species_id)
    max_spe_neutral = calc_stat_lv50("spe", base_stats["spe"], 32, "Serious", species_id=species_id)
    max_spe_pos = calc_stat_lv50("spe", base_stats["spe"], 32, "Jolly", species_id=species_id)

    return {
        "hp_0": calc_stat_lv50("hp", base_stats["hp"], 0, "Serious", species_id=species_id),
        "hp_32": calc_stat_lv50("hp", base_stats["hp"], 32, "Serious", species_id=species_id),
        "atk_0": calc_stat_lv50("atk", base_stats["atk"], 0, "Serious", species_id=species_id),
        "atk_32_neutral": calc_stat_lv50(
            "atk", base_stats["atk"], 32, "Serious", species_id=species_id
        ),
        "atk_32_pos": calc_stat_lv50(
            "atk", base_stats["atk"], 32, "Adamant", species_id=species_id
        ),
        "def_0": calc_stat_lv50("def", base_stats["def"], 0, "Serious", species_id=species_id),
        "def_32_neutral": calc_stat_lv50(
            "def", base_stats["def"], 32, "Serious", species_id=species_id
        ),
        "def_32_pos": calc_stat_lv50("def", base_stats["def"], 32, "Bold", species_id=species_id),
        "spa_0": calc_stat_lv50("spa", base_stats["spa"], 0, "Serious", species_id=species_id),
        "spa_32_neutral": calc_stat_lv50(
            "spa", base_stats["spa"], 32, "Serious", species_id=species_id
        ),
        "spa_32_pos": calc_stat_lv50("spa", base_stats["spa"], 32, "Modest", species_id=species_id),
        "spd_0": calc_stat_lv50("spd", base_stats["spd"], 0, "Serious", species_id=species_id),
        "spd_32_neutral": calc_stat_lv50(
            "spd", base_stats["spd"], 32, "Serious", species_id=species_id
        ),
        "spd_32_pos": calc_stat_lv50("spd", base_stats["spd"], 32, "Calm", species_id=species_id),
        "min_spe_neg": min_spe_neg,
        "base_spe_0": base_spe_0,
        "max_spe_neutral": max_spe_neutral,
        "max_spe_pos": max_spe_pos,
        "tailwind_max_spe": max_spe_pos * 2,
        "scarf_max_spe": (max_spe_pos * 3) // 2,
        "minus1_max_spe": (max_spe_pos * 2) // 3,
    }


def calc_champions_pp(raw_pp: int, *, no_pp_boosts: bool = False) -> tuple[int, int]:
    """Calculate Champions capped base PP and actual in-battle PP (`scripts.ts`).

    In Champions:
    1. `init()` caps any move with `pp > 20` down to `20`.
    2. `calculatePP(move)` computes `move.noPPBoosts ? move.pp : (move.pp / 5 + 1) * 4`
       (except 1-PP special moves or `noPPBoosts: true`).
    Returns `(capped_base_pp, champions_battle_pp)`.
    """
    if raw_pp <= 1:
        return (raw_pp, raw_pp)
    capped = min(int(raw_pp), 20)
    if no_pp_boosts:
        return (capped, capped)
    battle_pp = (capped // 5 + 1) * 4
    return (capped, battle_pp)
