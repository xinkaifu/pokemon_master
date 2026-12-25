"""Domain rules and exact calculation helpers for Pokémon Champions VGC."""

from pokemon_master.domain.stats import (
    MAX_SP_PER_STAT,
    MAX_TOTAL_SP,
    NATURES,
    STAT_KEYS,
    calc_all_stats_lv50,
    calc_champions_pp,
    calc_lv50_benchmarks,
    calc_stat_lv50,
    ev_to_sp,
    parse_sp_spread,
    resolve_nature,
    sp_to_ev,
    validate_sp_spread,
)
from pokemon_master.domain.typechart import (
    STANDARD_TYPES,
    TYPE_ZH,
    build_defensive_chart,
    calc_defensive_matchups,
)

__all__ = [
    "MAX_SP_PER_STAT",
    "MAX_TOTAL_SP",
    "NATURES",
    "STANDARD_TYPES",
    "STAT_KEYS",
    "TYPE_ZH",
    "build_defensive_chart",
    "calc_all_stats_lv50",
    "calc_champions_pp",
    "calc_defensive_matchups",
    "calc_lv50_benchmarks",
    "calc_stat_lv50",
    "ev_to_sp",
    "parse_sp_spread",
    "resolve_nature",
    "sp_to_ev",
    "validate_sp_spread",
]
