"""DuckDB builder, validation engine, and Python query SDK for Pokémon Champions VGC."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb
import polars as pl

from pokemon_master.clean.champions_merger import build_champions_tables, normalize_alias_key
from pokemon_master.db.schema import SCHEMA_DDL
from pokemon_master.domain.stats import (
    STAT_KEYS,
    calc_all_stats_lv50,
    parse_sp_spread,
    resolve_nature,
)
from pokemon_master.domain.typechart import TYPE_ZH

DEFAULT_RAW_DIR = Path("data/raw/showdown")
DEFAULT_DB_PATH = Path("data/champions_dex.duckdb")

_TABLE_INSERT_ORDER: tuple[str, ...] = (
    "sync_metadata",
    "type_effectiveness",
    "abilities",
    "items",
    "moves",
    "species",
    "species_lv50_benchmarks",
    "learnsets",
    "aliases",
)


def build_champions_duckdb(
    raw_dir: Path = DEFAULT_RAW_DIR,
    db_path: Path = DEFAULT_DB_PATH,
) -> dict[str, int]:
    """Build or rebuild `champions_dex.duckdb` from synced Showdown + Champions Mod files."""
    tables = build_champions_tables(raw_dir)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    wal_path = db_path.with_suffix(db_path.suffix + ".wal")
    if wal_path.exists():
        wal_path.unlink()

    counts: dict[str, int] = {}
    with duckdb.connect(str(db_path)) as con:
        con.execute(SCHEMA_DDL)
        for tname in _TABLE_INSERT_ORDER:
            rows = tables[tname]
            counts[tname] = len(rows)
            if not rows:
                continue
            df = pl.DataFrame(rows, infer_schema_length=None)
            con.register("_tmp_df", df)
            cols = ", ".join(df.columns)
            con.execute(f"INSERT INTO {tname} ({cols}) SELECT {cols} FROM _tmp_df")
            con.unregister("_tmp_df")
    return counts


@dataclass(slots=True)
class ValidationCheck:
    name: str
    passed: bool
    detail: str


class ChampionsDex:
    """Read-only high-accuracy query interface over `champions_dex.duckdb`."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        if not self.db_path.exists():
            raise FileNotFoundError(
                f"Champions database not found at {self.db_path}. Run `uv run pm sync` first."
            )
        self._con = duckdb.connect(str(self.db_path), read_only=True)

    def close(self) -> None:
        self._con.close()

    def __enter__(self) -> ChampionsDex:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _query_pl(self, sql: str, params: list[Any] | None = None) -> pl.DataFrame:
        with self._con.cursor() as cur:
            arrow_tbl = (
                cur.sql(sql, params=params).to_arrow_table()
                if params is not None
                else cur.sql(sql).to_arrow_table()
            )
        res = pl.from_arrow(arrow_tbl)
        assert isinstance(res, pl.DataFrame)
        return res

    def metadata(self) -> dict[str, Any]:
        df = self._query_pl("SELECT * FROM sync_metadata LIMIT 1")
        return df.to_dicts()[0] if len(df) else {}

    def resolve_id(self, query: str, entity_type: str) -> str:
        """Resolve an English/Chinese name or ID to its canonical Showdown ID."""
        key = normalize_alias_key(query)
        with self._con.cursor() as cur:
            rows = cur.execute(
                "SELECT target_id FROM aliases WHERE alias_key = ? AND entity_type = ?",
                [key, entity_type],
            ).fetchall()
            if rows:
                return str(rows[0][0])

            # Fallback substring suggestions
            suggestions = cur.execute(
                """
                SELECT DISTINCT target_id
                FROM aliases
                WHERE entity_type = ? AND alias_key LIKE ?
                ORDER BY length(alias_key) ASC
                LIMIT 5
                """,
                [entity_type, f"%{key}%"],
            ).fetchall()
        hint = f" Did you mean: {', '.join(r[0] for r in suggestions)}?" if suggestions else ""
        raise KeyError(f"Could not find {entity_type} matching {query!r}.{hint}")

    def get_species(self, query: str) -> dict[str, Any]:
        """Fetch full Pokémon static dossier: base stats, Lv.50 benchmarks, abilities, Mega links, and matchups."""
        sp_id = self.resolve_id(query, "species")
        sp_df = self._query_pl("SELECT * FROM species WHERE species_id = ?", [sp_id])
        sp = sp_df.to_dicts()[0]

        bm_df = self._query_pl(
            "SELECT * FROM species_lv50_benchmarks WHERE species_id = ?", [sp_id]
        )
        benchmarks = bm_df.to_dicts()[0]

        # Resolve ability details
        abilities_out: list[dict[str, Any]] = []
        for slot_label, col in (
            ("0", "ability_0_id"),
            ("1", "ability_1_id"),
            ("H", "ability_h_id"),
            ("S", "ability_s_id"),
        ):
            aid = sp.get(col)
            if not aid:
                continue
            ab_df = self._query_pl(
                "SELECT ability_id, name_en, name_zh, is_champions_legal, short_desc FROM abilities WHERE ability_id = ?",
                [aid],
            )
            if len(ab_df):
                abilities_out.append({"slot": slot_label, **ab_df.to_dicts()[0]})

        # Resolve required Mega Stone if applicable
        req_item = None
        if sp.get("required_item_id"):
            it_df = self._query_pl(
                "SELECT item_id, name_en, name_zh, is_champions_legal FROM items WHERE item_id = ?",
                [sp["required_item_id"]],
            )
            if len(it_df):
                req_item = it_df.to_dicts()[0]

        # Related forms (base + Mega / regional forms sharing base_species_id)
        rel_df = self._query_pl(
            """
            SELECT s.species_id, s.name_en, s.name_zh, s.forme, s.is_mega, s.required_item_id,
                   s.type1, s.type2, s.hp, s.atk, s.def, s.spa, s.spd, s.spe, s.bst,
                   s.ability_0_id, s.is_champions_legal, b.max_spe_pos, b.max_spe_neutral
            FROM species s
            JOIN species_lv50_benchmarks b USING (species_id)
            WHERE s.base_species_id = ? AND s.species_id != ?
            ORDER BY s.is_champions_legal DESC, s.is_mega DESC, s.species_id
            """,
            [sp["base_species_id"], sp_id],
        )

        # Defensive type matchups
        types = [sp["type1"]] + ([sp["type2"]] if sp.get("type2") else [])
        placeholders = ", ".join("?" for _ in types)
        match_rows = self._con.execute(
            f"""
            SELECT attacking_type, exp(sum(ln(NULLIF(multiplier, 0)))) AS mult,
                   min(multiplier) AS min_m
            FROM type_effectiveness
            WHERE defending_type IN ({placeholders})
            GROUP BY attacking_type
            ORDER BY attacking_type
            """,
            types,
        ).fetchall()
        matchups: dict[str, float] = {}
        for atk_t, prod_m, min_m in match_rows:
            matchups[str(atk_t)] = 0.0 if min_m == 0.0 else float(round(prod_m, 4))

        return {
            **sp,
            "abilities": abilities_out,
            "required_item": req_item,
            "lv50_benchmarks": benchmarks,
            "defensive_matchups": matchups,
            "type_zh_map": TYPE_ZH,
            "related_forms": rel_df.to_dicts(),
        }

    def calc_stats(
        self,
        species_query: str,
        nature: str = "Serious",
        sp_spread: str | dict[str, int] | list[int] | tuple[int, ...] = "0/0/0/0/0/0",
    ) -> dict[str, Any]:
        """Compute exact Champions Lv.50 stats for a Pokémon given Nature (EN/ZH) and 66-SP spread."""
        sp_info = self.get_species(species_query)
        nat = resolve_nature(nature)
        sp_map = parse_sp_spread(sp_spread)
        base_stats = {k: int(sp_info[k]) for k in STAT_KEYS}
        final_stats = calc_all_stats_lv50(base_stats, nat, sp_map, species_id=sp_info["species_id"])
        return {
            "species_id": sp_info["species_id"],
            "name_en": sp_info["name_en"],
            "name_zh": sp_info["name_zh"],
            "is_champions_legal": sp_info["is_champions_legal"],
            "nature_en": nat.name_en,
            "nature_zh": nat.name_zh,
            "nature_plus": nat.plus,
            "nature_minus": nat.minus,
            "base_stats": base_stats,
            "sp_spread": sp_map,
            "total_sp": sum(sp_map.values()),
            "lv50_stats": final_stats,
        }

    def get_move(self, query: str) -> dict[str, Any]:
        mv_id = self.resolve_id(query, "move")
        df = self._query_pl("SELECT * FROM moves WHERE move_id = ?", [mv_id])
        return df.to_dicts()[0]

    def get_item(self, query: str) -> dict[str, Any]:
        it_id = self.resolve_id(query, "item")
        df = self._query_pl("SELECT * FROM items WHERE item_id = ?", [it_id])
        return df.to_dicts()[0]

    def get_ability(self, query: str) -> dict[str, Any]:
        ab_id = self.resolve_id(query, "ability")
        df = self._query_pl("SELECT * FROM abilities WHERE ability_id = ?", [ab_id])
        return df.to_dicts()[0]

    def get_learnset(self, species_query: str, *, legal_only: bool = True) -> pl.DataFrame:
        """Return Champions movepool DataFrame for a Pokémon."""
        sp_id = self.resolve_id(species_query, "species")
        where_legal = "AND m.is_champions_legal = TRUE" if legal_only else ""
        return self._query_pl(
            f"""
            SELECT m.move_id, m.name_zh, m.name_en, m.type, m.type_zh, m.category,
                   m.base_power, m.base_power_gen9_orig, m.is_power_modified,
                   m.accuracy, m.always_hits, m.raw_pp, m.champions_pp,
                   m.priority, m.target, m.is_spread_doubles, m.short_desc
            FROM learnsets l
            JOIN moves m USING (move_id)
            WHERE l.species_id = ? {where_legal}
            ORDER BY m.category, m.base_power DESC, m.name_en
            """,
            [sp_id],
        )

    def can_learn(self, species_query: str, move_query: str) -> bool:
        sp_id = self.resolve_id(species_query, "species")
        mv_id = self.resolve_id(move_query, "move")
        with self._con.cursor() as cur:
            rows = cur.execute(
                """
                SELECT 1
                FROM learnsets l
                JOIN moves m USING (move_id)
                WHERE l.species_id = ? AND l.move_id = ? AND m.is_champions_legal = TRUE
                """,
                [sp_id, mv_id],
            ).fetchall()
        return len(rows) > 0

    def speed_tiers(
        self, *, include_megas: bool = True, include_battle_only: bool = False
    ) -> pl.DataFrame:
        """Return Level 50 speed benchmark table across all Champions-legal Pokémon."""
        conds = ["s.is_champions_legal = TRUE"]
        if not include_megas:
            conds.append("s.is_mega = FALSE")
        if not include_battle_only:
            conds.append("(s.battle_only = FALSE OR s.is_mega = TRUE)")
        where_sql = " AND ".join(conds)
        return self._query_pl(
            f"""
            SELECT s.species_id, s.dex_num, s.name_zh, s.name_en, s.is_mega,
                   s.spe AS base_spe,
                   b.max_spe_pos, b.max_spe_neutral, b.base_spe_0, b.min_spe_neg,
                   b.tailwind_max_spe, b.scarf_max_spe
            FROM species s
            JOIN species_lv50_benchmarks b USING (species_id)
            WHERE {where_sql}
            ORDER BY s.spe DESC, s.name_en ASC
            """
        )

    def list_modified_moves(self, *, legal_only: bool = True) -> pl.DataFrame:
        """List moves whose Base Power was changed in Pokémon Champions compared to mainline Gen 9."""
        cond = "AND is_champions_legal = TRUE" if legal_only else ""
        return self._query_pl(
            f"""
            SELECT move_id, name_zh, name_en, type_zh, category,
                   base_power_gen9_orig, base_power, champions_pp, accuracy
            FROM moves
            WHERE is_power_modified = TRUE {cond}
            ORDER BY name_en
            """
        )

    def validate_integrity(self) -> list[ValidationCheck]:
        """Run end-to-end static database integrity checks."""
        checks: list[ValidationCheck] = []

        # 1. Legal species count sanity
        legal_sp = self._con.execute(
            "SELECT count(*), sum(CASE WHEN is_mega THEN 1 ELSE 0 END) FROM species WHERE is_champions_legal"
        ).fetchone()
        sp_cnt, mega_cnt = int(legal_sp[0]), int(legal_sp[1] or 0)
        checks.append(
            ValidationCheck(
                "Champions 合法宝可梦与 Mega 数量校验",
                sp_cnt >= 300 and mega_cnt >= 40,
                f"合法物种形态共 {sp_cnt} 个（其中合法 Mega 形态 {mega_cnt} 个）",
            )
        )

        # 2. Zero dangling abilities on legal species
        bad_ab = self._con.execute(
            """
            WITH sp_ab AS (
                SELECT species_id, ability_0_id AS aid FROM species WHERE is_champions_legal AND ability_0_id IS NOT NULL
                UNION ALL
                SELECT species_id, ability_1_id FROM species WHERE is_champions_legal AND ability_1_id IS NOT NULL
                UNION ALL
                SELECT species_id, ability_h_id FROM species WHERE is_champions_legal AND ability_h_id IS NOT NULL
            )
            SELECT count(*)
            FROM sp_ab
            LEFT JOIN abilities a ON sp_ab.aid = a.ability_id
            WHERE a.ability_id IS NULL OR NOT a.is_champions_legal
            """
        ).fetchone()[0]
        checks.append(
            ValidationCheck(
                "合法宝可梦特性引用 100% 闭环且合法",
                bad_ab == 0,
                f"异常或缺失特性引用数: {bad_ab}",
            )
        )

        # 3. Every legal Mega form has a valid Champions-legal Mega Stone (except Rayquaza if present)
        bad_mega = self._con.execute(
            """
            SELECT count(*)
            FROM species s
            LEFT JOIN items i ON s.required_item_id = i.item_id
            WHERE s.is_champions_legal AND s.is_mega
              AND s.species_id != 'rayquazamega'
              AND (i.item_id IS NULL OR NOT i.is_champions_legal OR NOT i.is_mega_stone)
            """
        ).fetchone()[0]
        checks.append(
            ValidationCheck(
                "所有合法 Mega 形态与实机可用 Mega 石双向闭环",
                bad_mega == 0,
                f"缺失或非法 Mega 石关联数: {bad_mega}",
            )
        )

        # 4. Every legal species has a non-empty Champions learnset with 100% legal moves
        no_learnset = self._con.execute(
            """
            SELECT count(*)
            FROM species s
            LEFT JOIN (SELECT species_id, count(*) AS cnt FROM learnsets GROUP BY species_id) l
              USING (species_id)
            WHERE s.is_champions_legal AND COALESCE(l.cnt, 0) = 0
            """
        ).fetchone()[0]
        bad_learn_mv = self._con.execute(
            """
            SELECT count(*)
            FROM learnsets l
            JOIN species s USING (species_id)
            LEFT JOIN moves m USING (move_id)
            WHERE s.is_champions_legal AND (m.move_id IS NULL OR NOT m.is_champions_legal)
            """
        ).fetchone()[0]
        checks.append(
            ValidationCheck(
                "所有合法宝可梦独立技能池完整且无非法招式混入",
                no_learnset == 0 and bad_learn_mv == 0,
                f"空技能池物种数: {no_learnset}, 非法招式混入数: {bad_learn_mv}",
            )
        )

        # 5. Bilingual coverage check (every legal species, move, item, ability has non-empty Chinese name)
        untranslated = self._con.execute(
            """
            SELECT
              (SELECT count(*) FROM species WHERE is_champions_legal AND (name_zh IS NULL OR name_zh = name_en)) +
              (SELECT count(*) FROM moves WHERE is_champions_legal AND (name_zh IS NULL OR name_zh = name_en)) +
              (SELECT count(*) FROM items WHERE is_champions_legal AND (name_zh IS NULL OR name_zh = name_en)) +
              (SELECT count(*) FROM abilities WHERE is_champions_legal AND (name_zh IS NULL OR name_zh = name_en))
            """
        ).fetchone()[0]
        checks.append(
            ValidationCheck(
                "合法宝可梦/招式/道具/特性 100% 中英文双语覆盖",
                untranslated == 0,
                f"未汉化条目数: {untranslated}",
            )
        )

        # 6. Champions PP formula invariant (all legal moves >1 PP have champions_pp in {8, 12, 16, 20} unless no_pp_boosts)
        bad_pp = self._con.execute(
            """
            SELECT count(*)
            FROM moves
            WHERE is_champions_legal AND raw_pp > 1 AND NOT no_pp_boosts
              AND champions_pp NOT IN (8, 12, 16, 20)
            """
        ).fetchone()[0]
        checks.append(
            ValidationCheck(
                "Champions 实机 PP 自动封顶与折算规则 (8/12/16/20)",
                bad_pp == 0,
                f"不符合实机 PP 规则招式数: {bad_pp}",
            )
        )

        return checks
