"""Unit tests for Pokémon Champions Level 50 66-SP stat and Move PP formulas."""

from __future__ import annotations

import pytest

from pokemon_master.domain import (
    NATURES,
    calc_all_stats_lv50,
    calc_champions_pp,
    calc_stat_lv50,
    ev_to_sp,
    parse_sp_spread,
    resolve_nature,
    sp_to_ev,
)


def test_all_25_natures_bilingual_resolution() -> None:
    assert len(NATURES) == 25
    assert resolve_nature("Adamant").plus == "atk"
    assert resolve_nature("Adamant").minus == "spa"
    assert resolve_nature("固执") == resolve_nature("adamant")
    assert resolve_nature("爽朗") == resolve_nature("Jolly")
    assert resolve_nature("胆小") == resolve_nature("Timid")
    assert resolve_nature("认真").plus is None
    with pytest.raises(ValueError, match="Unknown nature"):
        resolve_nature("NotANature")


def test_sp_spread_validation_and_bounds() -> None:
    sp = parse_sp_spread("2/32/0/0/0/32")
    assert sum(sp.values()) == 66
    assert sp["hp"] == 2 and sp["atk"] == 32 and sp["spe"] == 32

    with pytest.raises(ValueError, match="between 0 and 32"):
        parse_sp_spread("0/33/0/0/0/32")

    with pytest.raises(ValueError, match="cannot exceed 66"):
        parse_sp_spread("4/32/0/0/0/32")


def test_ev_sp_roundtrip_at_lv50_breakpoints() -> None:
    assert ev_to_sp(0) == 0
    assert sp_to_ev(0) == 0
    assert ev_to_sp(4) == 1 and sp_to_ev(1) == 4
    assert ev_to_sp(12) == 2 and sp_to_ev(2) == 12
    assert ev_to_sp(124) == 16 and sp_to_ev(16) == 124
    assert ev_to_sp(252) == 32 and sp_to_ev(32) == 252
    for sp in range(0, 33):
        assert ev_to_sp(sp_to_ev(sp)) == sp


def test_known_champions_lv50_benchmarks() -> None:
    # 1. Mega Garchomp Z: Base 108 / 130 / 85 / 141 / 85 / 151
    # Max Speed (+Spe, 32 SP): floor((151 + 32 + 20) * 1.1) = floor(203 * 1.1) = 223
    garchomp_mz = {"hp": 108, "atk": 130, "def": 85, "spa": 141, "spd": 85, "spe": 151}
    res = calc_all_stats_lv50(garchomp_mz, "Timid", "2/0/0/32/0/32")
    assert res["hp"] == 108 + 2 + 75 == 185
    assert res["atk"] == int((130 + 0 + 20) * 0.9) == 135
    assert res["spa"] == 141 + 32 + 20 == 193
    assert res["spe"] == 223

    # 2. Heatran (from Pikalytics Reg M-D SP benchmark example): Base Spe = 77
    # Neutral 0 SP -> 77 + 20 = 97; Neutral 4 SP -> 101; Neutral 15 SP -> 112 (224 in Tailwind > 223)
    assert calc_stat_lv50("spe", 77, 0, "Modest") == 97
    assert calc_stat_lv50("spe", 77, 4, "Modest") == 101
    assert calc_stat_lv50("spe", 77, 15, "Modest") == 112

    # 3. Sneasler: Base 80 / 130 / 60 / 40 / 80 / 120
    sneasler = {"hp": 80, "atk": 130, "def": 60, "spa": 40, "spd": 80, "spe": 120}
    adamant_set = calc_all_stats_lv50(sneasler, "固执", "2/32/0/0/0/32")
    assert adamant_set == {"hp": 157, "atk": 200, "def": 80, "spa": 54, "spd": 100, "spe": 172}
    jolly_set = calc_all_stats_lv50(sneasler, "爽朗", "2/32/0/0/0/32")
    assert jolly_set == {"hp": 157, "atk": 182, "def": 80, "spa": 54, "spd": 100, "spe": 189}

    # 4. Shedinja edge case: HP always 1
    assert calc_stat_lv50("hp", 1, 32, "Adamant", species_id="shedinja") == 1


def test_champions_pp_formula() -> None:
    # scripts.ts: cap raw PP at 20, then (pp // 5 + 1) * 4 unless 1 PP or noPPBoosts
    assert calc_champions_pp(5) == (5, 8)
    assert calc_champions_pp(10) == (10, 12)
    assert calc_champions_pp(15) == (15, 16)
    assert calc_champions_pp(20) == (20, 20)
    assert calc_champions_pp(30) == (20, 20)
    assert calc_champions_pp(40) == (20, 20)
    assert calc_champions_pp(1) == (1, 1)
    assert calc_champions_pp(5, no_pp_boosts=True) == (5, 5)
