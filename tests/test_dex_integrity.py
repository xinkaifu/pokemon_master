"""End-to-end integration and source cross-check tests against `champions_dex.duckdb`."""

from __future__ import annotations

import random

import pytest

from pokemon_master.clean import parse_showdown_ts_table, to_id
from pokemon_master.db import DEFAULT_DB_PATH, DEFAULT_RAW_DIR, ChampionsDex


@pytest.fixture(scope="module")
def dex() -> ChampionsDex:
    with ChampionsDex(DEFAULT_DB_PATH) as instance:
        yield instance


def test_all_database_integrity_invariants_pass(dex: ChampionsDex) -> None:
    checks = dex.validate_integrity()
    assert len(checks) >= 6
    for chk in checks:
        assert chk.passed, f"{chk.name} failed: {chk.detail}"


def test_bilingual_species_and_new_champions_megas(dex: ChampionsDex) -> None:
    # Base + Mega + Mega-Z linkage for Garchomp
    garchomp = dex.get_species("烈咬陆鲨")
    assert garchomp["species_id"] == "garchomp"
    assert garchomp["is_champions_legal"] is True
    rel_ids = {r["species_id"] for r in garchomp["related_forms"]}
    assert {"garchompmega", "garchompmegaz"} <= rel_ids

    gmz = dex.get_species("超级烈咬陆鲨Z")
    assert gmz["species_id"] == "garchompmegaz"
    assert gmz["is_champions_legal"] is True
    assert gmz["type1"] == "Dragon" and gmz["type2"] is None
    assert (gmz["hp"], gmz["atk"], gmz["def"], gmz["spa"], gmz["spd"], gmz["spe"]) == (
        108,
        130,
        85,
        141,
        85,
        151,
    )
    assert gmz["abilities"][0]["ability_id"] == "levitate"
    assert gmz["abilities"][0]["name_zh"] == "飘浮"
    assert gmz["required_item"]["item_id"] == "garchompitez"
    assert gmz["lv50_benchmarks"]["max_spe_pos"] == 223

    # Mega Chandelure
    cm = dex.get_species("Chandelure-Mega")
    assert cm["name_zh"] == "超级水晶灯火灵"
    assert cm["is_champions_legal"] is True
    assert cm["spa"] == 175
    assert cm["abilities"][0]["ability_id"] == "infiltrator"

    # Typo alias support: 大纽拉 -> 大狃拉 (Sneasler)
    sneasler = dex.get_species("大纽拉")
    assert sneasler["species_id"] == "sneasler"
    assert sneasler["name_zh"] == "大狃拉"

    # Non-Champions species properly flagged illegal (e.g., Flutter Mane is Past in Champions)
    fm = dex.get_species("振翼发")
    assert fm["species_id"] == "fluttermane"
    assert fm["is_champions_legal"] is False


def test_champions_move_patches_and_curated_learnsets(dex: ChampionsDex) -> None:
    # First Impression buffed 90 -> 100 BP in Champions, raw PP 10 -> Champions PP 12
    fi = dex.get_move("迎头一击")
    assert fi["move_id"] == "firstimpression"
    assert fi["base_power_gen9_orig"] == 90
    assert fi["base_power"] == 100
    assert fi["is_power_modified"] is True
    assert fi["champions_pp"] == 12
    assert fi["priority"] == 2

    # Protect was nerfed in Champions from base 10 PP -> base 5 PP (8 battle PP), priority +4
    protect = dex.get_move("守住")
    assert protect["raw_pp"] == 5
    assert protect["champions_pp"] == 8
    assert protect["priority"] == 4

    # Champions curated learnset check: Grimmsnarl lost Thunder Wave in Champions
    assert dex.can_learn("长毛巨魔", "灵魂冲击") is True
    assert dex.can_learn("长毛巨魔", "击掌奇袭") is True
    assert dex.can_learn("长毛巨魔", "电磁波") is False

    # Excluded Gen 9 item check: Ability Shield is Past in Champions, Garchompite Z is legal
    assert dex.get_item("特性护具")["is_champions_legal"] is False
    assert dex.get_item("Garchompite Z")["is_champions_legal"] is True


def test_random_sample_cross_check_against_raw_showdown_files(dex: ChampionsDex) -> None:
    """Cross-verify 30 deterministic sample legal Pokémon directly against raw Showdown TS tables."""
    raw_pokedex = parse_showdown_ts_table((DEFAULT_RAW_DIR / "pokedex.ts").read_text())
    raw_c_learn = parse_showdown_ts_table((DEFAULT_RAW_DIR / "champions_learnsets.ts").read_text())

    tiers_df = dex.speed_tiers(include_megas=True)
    all_ids = tiers_df["species_id"].to_list()
    rng = random.Random(20261225)
    sample_ids = rng.sample(all_ids, min(30, len(all_ids)))

    for sid in sample_ids:
        db_sp = dex.get_species(sid)
        raw_sp = raw_pokedex[sid]
        for stat in ("hp", "atk", "def", "spa", "spd", "spe"):
            assert db_sp[stat] == raw_sp["baseStats"][stat], f"Mismatch on {sid}.{stat}"
        assert db_sp["weight_kg"] == float(raw_sp.get("weightkg", 0.0))

        # Verify learnset count matches raw champions_learnsets (either direct or inherited base)
        raw_ls = (raw_c_learn.get(sid) or {}).get("learnset")
        if raw_ls is None:
            parent = to_id(raw_sp.get("changesFrom") or raw_sp.get("baseSpecies"))
            raw_ls = (raw_c_learn.get(parent) or {}).get("learnset")
        assert raw_ls is not None
        db_ls = dex.get_learnset(sid, legal_only=True)
        assert set(db_ls["move_id"].to_list()) == set(raw_ls.keys()), f"Learnset mismatch on {sid}"
