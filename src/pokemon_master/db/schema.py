"""DuckDB schema DDL for the Pokémon Champions VGC static ground-truth database."""

from __future__ import annotations

SCHEMA_DDL = """
CREATE OR REPLACE TABLE sync_metadata (
    showdown_repo VARCHAR,
    showdown_commit VARCHAR,
    synced_at_utc VARCHAR,
    built_at_utc VARCHAR,
    legal_species_count INTEGER,
    legal_moves_count INTEGER,
    legal_items_count INTEGER,
    legal_abilities_count INTEGER
);

CREATE OR REPLACE TABLE type_effectiveness (
    attacking_type VARCHAR NOT NULL,
    defending_type VARCHAR NOT NULL,
    multiplier DOUBLE NOT NULL,
    PRIMARY KEY (attacking_type, defending_type)
);

CREATE OR REPLACE TABLE abilities (
    ability_id VARCHAR PRIMARY KEY,
    num INTEGER,
    name_en VARCHAR NOT NULL,
    name_zh VARCHAR NOT NULL,
    rating DOUBLE,
    is_champions_legal BOOLEAN NOT NULL,
    is_nonstandard VARCHAR,
    short_desc_zh VARCHAR,
    short_desc VARCHAR,
    full_desc VARCHAR
);

CREATE OR REPLACE TABLE items (
    item_id VARCHAR PRIMARY KEY,
    num INTEGER,
    name_en VARCHAR NOT NULL,
    name_zh VARCHAR NOT NULL,
    is_mega_stone BOOLEAN NOT NULL,
    mega_stone_map_json VARCHAR,
    mega_evolves_from VARCHAR,
    mega_evolves_to VARCHAR,
    fling_power INTEGER,
    sprite_num INTEGER,
    is_champions_legal BOOLEAN NOT NULL,
    is_nonstandard VARCHAR,
    short_desc_zh VARCHAR,
    short_desc VARCHAR,
    full_desc VARCHAR
);

CREATE OR REPLACE TABLE moves (
    move_id VARCHAR PRIMARY KEY,
    num INTEGER,
    name_en VARCHAR NOT NULL,
    name_zh VARCHAR NOT NULL,
    type VARCHAR NOT NULL,
    type_zh VARCHAR NOT NULL,
    category VARCHAR NOT NULL,
    base_power INTEGER NOT NULL,
    base_power_gen9_orig INTEGER NOT NULL,
    is_power_modified BOOLEAN NOT NULL,
    accuracy INTEGER,
    always_hits BOOLEAN NOT NULL,
    raw_pp INTEGER NOT NULL,
    capped_pp INTEGER NOT NULL,
    champions_pp INTEGER NOT NULL,
    no_pp_boosts BOOLEAN NOT NULL,
    priority INTEGER NOT NULL,
    target VARCHAR NOT NULL,
    is_spread_doubles BOOLEAN NOT NULL,
    flags_json VARCHAR NOT NULL,
    is_champions_legal BOOLEAN NOT NULL,
    is_nonstandard VARCHAR,
    short_desc_zh VARCHAR,
    short_desc VARCHAR,
    full_desc VARCHAR
);

CREATE OR REPLACE TABLE species (
    species_id VARCHAR PRIMARY KEY,
    dex_num INTEGER NOT NULL,
    name_en VARCHAR NOT NULL,
    name_zh VARCHAR NOT NULL,
    base_species_id VARCHAR NOT NULL,
    forme VARCHAR,
    is_mega BOOLEAN NOT NULL,
    battle_only BOOLEAN NOT NULL,
    required_item_id VARCHAR,
    changes_from_id VARCHAR,
    type1 VARCHAR NOT NULL,
    type2 VARCHAR,
    type1_zh VARCHAR NOT NULL,
    type2_zh VARCHAR,
    hp INTEGER NOT NULL,
    atk INTEGER NOT NULL,
    def INTEGER NOT NULL,
    spa INTEGER NOT NULL,
    spd INTEGER NOT NULL,
    spe INTEGER NOT NULL,
    bst INTEGER NOT NULL,
    ability_0_id VARCHAR,
    ability_1_id VARCHAR,
    ability_h_id VARCHAR,
    ability_s_id VARCHAR,
    weight_kg DOUBLE NOT NULL,
    height_m DOUBLE NOT NULL,
    tier VARCHAR,
    doubles_tier VARCHAR,
    is_champions_legal BOOLEAN NOT NULL,
    is_nonstandard VARCHAR
);

CREATE OR REPLACE TABLE species_lv50_benchmarks (
    species_id VARCHAR PRIMARY KEY,
    hp_0 INTEGER NOT NULL,
    hp_32 INTEGER NOT NULL,
    atk_0 INTEGER NOT NULL,
    atk_32_neutral INTEGER NOT NULL,
    atk_32_pos INTEGER NOT NULL,
    def_0 INTEGER NOT NULL,
    def_32_neutral INTEGER NOT NULL,
    def_32_pos INTEGER NOT NULL,
    spa_0 INTEGER NOT NULL,
    spa_32_neutral INTEGER NOT NULL,
    spa_32_pos INTEGER NOT NULL,
    spd_0 INTEGER NOT NULL,
    spd_32_neutral INTEGER NOT NULL,
    spd_32_pos INTEGER NOT NULL,
    min_spe_neg INTEGER NOT NULL,
    base_spe_0 INTEGER NOT NULL,
    max_spe_neutral INTEGER NOT NULL,
    max_spe_pos INTEGER NOT NULL,
    tailwind_max_spe INTEGER NOT NULL,
    scarf_max_spe INTEGER NOT NULL,
    minus1_max_spe INTEGER NOT NULL
);

CREATE OR REPLACE TABLE learnsets (
    species_id VARCHAR NOT NULL,
    move_id VARCHAR NOT NULL,
    learn_sources VARCHAR NOT NULL,
    is_inherited_from_base BOOLEAN NOT NULL,
    PRIMARY KEY (species_id, move_id)
);

CREATE OR REPLACE TABLE aliases (
    alias_key VARCHAR NOT NULL,
    entity_type VARCHAR NOT NULL,
    target_id VARCHAR NOT NULL,
    is_primary BOOLEAN NOT NULL,
    PRIMARY KEY (alias_key, entity_type)
);
"""
