"""Export Pokémon Champions static DuckDB ground truth into a compact JSON bundle for the Web App."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pypinyin import Style, lazy_pinyin

from pokemon_master.clean import DEFAULT_BASELINE_PATH, load_baseline_meta
from pokemon_master.db import DEFAULT_DB_PATH, ChampionsDex
from pokemon_master.domain import NATURES, STAT_KEYS, TYPE_ZH

DEFAULT_WEB_DATA_PATH = Path("web/src/data/champions_dex.json")

# Curated VGC Doubles tactical move categories (for instant in-battle move watchlists)
_SPEED_CONTROL_MOVES: frozenset[str] = frozenset(
    {
        "tailwind",
        "trickroom",
        "icywind",
        "electroweb",
        "thunderwave",
        "glare",
        "stunspore",
        "scaryface",
        "stringshot",
        "cottonspore",
        "rocktomb",
        "bulldoze",
        "lowsweep",
        "drumbeating",
        "quash",
        "afteryou",
        "agility",
        "dragondance",
        "quiverdance",
        "shiftgear",
        "shellsmash",
        "trailblaze",
        "flamecharge",
        "scaleshot",
        "esperwing",
        "rapidspin",
        "rockpolish",
        "autotomize",
    }
)

_PROTECT_MOVES: frozenset[str] = frozenset(
    {
        "protect",
        "detect",
        "wideguard",
        "quickguard",
        "craftyshield",
        "matblock",
        "endure",
        "substitute",
        "spikyshield",
        "kingsshield",
        "banefulbunker",
        "silktrap",
        "burningbulwark",
        "obstruct",
    }
)

_DISRUPT_SUPPORT_MOVES: frozenset[str] = frozenset(
    {
        "followme",
        "ragepowder",
        "allyswitch",
        "spotlight",
        "taunt",
        "encore",
        "torment",
        "disable",
        "imprison",
        "spore",
        "sleeppowder",
        "hypnosis",
        "darkvoid",
        "yawn",
        "sing",
        "grasswhistle",
        "willowisp",
        "partingshot",
        "snarl",
        "strugglebug",
        "breakingswipe",
        "spiritbreak",
        "skittersmack",
        "mysticalfire",
        "chillingwater",
        "charm",
        "faketears",
        "screech",
        "featherdance",
        "eerieimpulse",
        "clearsmog",
        "haze",
        "perishsong",
        "trick",
        "switcheroo",
        "knockoff",
        "helpinghand",
        "coaching",
        "decorate",
        "pollenpuff",
        "healpulse",
        "lifedew",
        "floralhealing",
        "lunarblessing",
        "reflect",
        "lightscreen",
        "auroraveil",
        "safeguard",
        "mist",
        "sunnyday",
        "raindance",
        "sandstorm",
        "snowscape",
        "electricterrain",
        "grassyterrain",
        "mistyterrain",
        "psychicterrain",
        "gravity",
        "leechseed",
        "synthesis",
        "recover",
        "roost",
        "moonlight",
        "morningsun",
        "slackoff",
        "softboiled",
        "shoreup",
        "strengthsap",
        "wish",
    }
)

_PIVOT_MOVES: frozenset[str] = frozenset(
    {
        "uturn",
        "voltswitch",
        "flipturn",
        "partingshot",
        "teleport",
        "batonpass",
        "chillyreception",
        "shedtail",
    }
)

_SPECIAL_PRIORITY_MOVES: frozenset[str] = frozenset(
    {
        "fakeout",
        "firstimpression",
        "suckerpunch",
        "extremespeed",
        "aquajet",
        "bulletpunch",
        "machpunch",
        "iceshard",
        "shadowsneak",
        "quickattack",
        "accelerock",
        "vacuumwave",
        "waterShuriken".lower(),
        "jetpunch",
        "grassyglide",
        "feint",
        "upperhand",
        "thunderclap",
        "helpinghand",
    }
)


def _pinyin_tokens(zh_text: str) -> tuple[str, str]:
    """Return `(full_pinyin, first_letters)` for Chinese instant search."""
    full = "".join(lazy_pinyin(zh_text, style=Style.NORMAL)).lower()
    initials = "".join(lazy_pinyin(zh_text, style=Style.FIRST_LETTER)).lower()
    return full, initials


def _classify_move_tags(mv: dict[str, Any]) -> list[str]:
    mid = str(mv["move_id"])
    pri = int(mv["priority"])
    cat = str(mv["category"])
    tags: list[str] = []
    if mid in _PROTECT_MOVES:
        tags.append("protect")
    if mid in _SPECIAL_PRIORITY_MOVES or (
        pri > 0 and mid not in _PROTECT_MOVES and cat != "Status"
    ):
        tags.append("priority")
    if mid in _SPEED_CONTROL_MOVES:
        tags.append("speed")
    if mid in _DISRUPT_SUPPORT_MOVES:
        tags.append("disrupt")
    if mid in _PIVOT_MOVES:
        tags.append("pivot")
    if mv.get("is_spread_doubles") and cat != "Status":
        tags.append("spread")
    return tags


def export_web_json(
    db_path: Path = DEFAULT_DB_PATH,
    out_path: Path = DEFAULT_WEB_DATA_PATH,
    baseline_path: Path = DEFAULT_BASELINE_PATH,
) -> dict[str, Any]:
    """Export all Champions-legal static data to a compact JSON bundle for the Web App."""
    baseline = load_baseline_meta(baseline_path) or {}
    with ChampionsDex(db_path) as dex:
        meta = dex.metadata()

        # Load all legal species
        sp_df = dex._query_pl(
            """
            SELECT *
            FROM species
            WHERE is_champions_legal = TRUE
            ORDER BY dex_num ASC, is_mega ASC, species_id ASC
            """
        )
        sp_rows = sp_df.to_dicts()

        # Load abilities & items lookup
        ab_map = {
            r["ability_id"]: r
            for r in dex._query_pl(
                "SELECT ability_id, name_zh, name_en, short_desc_zh, short_desc FROM abilities"
            ).to_dicts()
        }
        it_map = {
            r["item_id"]: r
            for r in dex._query_pl(
                "SELECT item_id, name_zh, name_en, sprite_num FROM items"
            ).to_dicts()
        }

        # Load defensive type effectiveness
        te_rows = dex._query_pl(
            "SELECT attacking_type, defending_type, multiplier FROM type_effectiveness"
        ).to_dicts()
        def_chart: dict[str, dict[str, float]] = {}
        for r in te_rows:
            def_chart.setdefault(r["defending_type"], {})[r["attacking_type"]] = float(
                r["multiplier"]
            )

        # Load aliases per legal species
        alias_df = dex._query_pl(
            "SELECT alias_key, target_id FROM aliases WHERE entity_type = 'species'"
        )
        aliases_by_sp: dict[str, set[str]] = {}
        for r in alias_df.to_dicts():
            aliases_by_sp.setdefault(r["target_id"], set()).add(r["alias_key"])

        # Load legal moves & learnsets
        mv_df = dex._query_pl(
            """
            SELECT move_id, name_zh, name_en, type, type_zh, category,
                   base_power, base_power_gen9_orig, is_power_modified,
                   accuracy, always_hits, champions_pp, priority, target,
                   is_spread_doubles, short_desc_zh, short_desc
            FROM moves
            WHERE is_champions_legal = TRUE
            """
        )
        moves_out: dict[str, dict[str, Any]] = {}
        for r in mv_df.to_dicts():
            cat_code = (
                "P"
                if r["category"] == "Physical"
                else ("S" if r["category"] == "Special" else "St")
            )
            py_full, py_init = _pinyin_tokens(r["name_zh"])
            moves_out[r["move_id"]] = {
                "zh": r["name_zh"],
                "en": r["name_en"],
                "t": r["type"],
                "tZh": r["type_zh"],
                "cat": cat_code,
                "bp": int(r["base_power"]),
                "origBp": int(r["base_power_gen9_orig"]),
                "mod": bool(r["is_power_modified"]),
                "acc": None if r["always_hits"] else int(r["accuracy"]),
                "pp": int(r["champions_pp"]),
                "pri": int(r["priority"]),
                "spread": bool(r["is_spread_doubles"]),
                "tags": _classify_move_tags(r),
                "descZh": r["short_desc_zh"] or "",
                "desc": r["short_desc"] or "",
                "q": f"{r['name_zh'].lower()} {r['name_en'].lower()} {r['move_id']} {py_full} {py_init}",
            }

        # Load all Champions-legal items
        legal_items_df = dex._query_pl(
            """
            SELECT item_id, name_zh, name_en, is_mega_stone,
                   mega_evolves_from, mega_evolves_to, fling_power, sprite_num,
                   short_desc_zh, short_desc
            FROM items
            WHERE is_champions_legal = TRUE
            ORDER BY is_mega_stone ASC, name_en ASC
            """
        )
        items_out: list[dict[str, Any]] = []
        for r in legal_items_df.to_dicts():
            is_mega = bool(r["is_mega_stone"])
            is_berry = (not is_mega) and (
                str(r["name_en"]).lower().endswith("berry") or str(r["name_zh"]).endswith("果")
            )
            cat = "mega" if is_mega else ("berry" if is_berry else "battle")
            py_full, py_init = _pinyin_tokens(r["name_zh"])
            items_out.append(
                {
                    "id": r["item_id"],
                    "zh": r["name_zh"],
                    "en": r["name_en"],
                    "cat": cat,
                    "isMega": is_mega,
                    "megaFrom": r["mega_evolves_from"],
                    "megaTo": r["mega_evolves_to"],
                    "fling": int(r["fling_power"]) if r["fling_power"] is not None else None,
                    "sn": int(r["sprite_num"] or 0),
                    "descZh": r["short_desc_zh"] or "",
                    "desc": r["short_desc"] or "",
                    "q": f"{r['name_zh'].lower()} {r['name_en'].lower()} {r['item_id']} {py_full} {py_init}",
                }
            )

        ls_df = dex._query_pl(
            """
            SELECT l.species_id, l.move_id
            FROM learnsets l
            JOIN species s USING (species_id)
            JOIN moves m USING (move_id)
            WHERE s.is_champions_legal = TRUE AND m.is_champions_legal = TRUE
            """
        )
        learnsets_by_sp: dict[str, list[str]] = {}
        for r in ls_df.to_dicts():
            learnsets_by_sp.setdefault(r["species_id"], []).append(r["move_id"])

        # Group related legal forms by base_species_id
        forms_by_base: dict[str, list[str]] = {}
        for r in sp_rows:
            forms_by_base.setdefault(r["base_species_id"], []).append(r["species_id"])

        species_out: list[dict[str, Any]] = []
        for r in sp_rows:
            sid = r["species_id"]
            types = [r["type1"]] + ([r["type2"]] if r["type2"] else [])
            types_zh = [r["type1_zh"]] + ([r["type2_zh"]] if r["type2_zh"] else [])

            # Defensive matchup buckets
            buckets: dict[str, list[str]] = {"x4": [], "x2": [], "x05": [], "x025": [], "x0": []}
            for atk_t in TYPE_ZH:
                if atk_t == "Stellar":
                    continue
                mult = 1.0
                for dt in types:
                    mult *= def_chart.get(dt, {}).get(atk_t, 1.0)
                if mult == 4.0:
                    buckets["x4"].append(atk_t)
                elif mult == 2.0:
                    buckets["x2"].append(atk_t)
                elif mult == 0.5:
                    buckets["x05"].append(atk_t)
                elif mult == 0.25:
                    buckets["x025"].append(atk_t)
                elif mult == 0.0:
                    buckets["x0"].append(atk_t)

            # Abilities
            abils_list: list[dict[str, Any]] = []
            for slot, col in (("0", "ability_0_id"), ("1", "ability_1_id"), ("H", "ability_h_id")):
                aid = r.get(col)
                if aid and aid in ab_map:
                    ab = ab_map[aid]
                    abils_list.append(
                        {
                            "slot": slot,
                            "id": aid,
                            "zh": ab["name_zh"],
                            "en": ab["name_en"],
                            "descZh": ab["short_desc_zh"] or "",
                            "desc": ab["short_desc"] or "",
                        }
                    )

            req_item = None
            if r.get("required_item_id") and r["required_item_id"] in it_map:
                it = it_map[r["required_item_id"]]
                req_item = {
                    "id": it["item_id"],
                    "zh": it["name_zh"],
                    "en": it["name_en"],
                    "sn": int(it["sprite_num"] or 0),
                }

            # Search string: ZH + EN + pinyin full + pinyin initials + player aliases
            py_full, py_init = _pinyin_tokens(r["name_zh"])
            extra_aliases = sorted(aliases_by_sp.get(sid, set()))
            search_terms = [
                r["name_zh"].lower(),
                r["name_en"].lower(),
                sid,
                py_full,
                py_init,
                *extra_aliases,
            ]
            # Deduplicate preserving order
            seen: set[str] = set()
            uniq_search = []
            for term in search_terms:
                if term and term not in seen:
                    seen.add(term)
                    uniq_search.append(term)

            species_out.append(
                {
                    "id": sid,
                    "num": int(r["dex_num"]),
                    "zh": r["name_zh"],
                    "en": r["name_en"],
                    "baseId": r["base_species_id"],
                    "forme": r["forme"],
                    "isMega": bool(r["is_mega"]),
                    "reqItem": req_item,
                    "types": types,
                    "typesZh": types_zh,
                    "bs": [int(r[k]) for k in STAT_KEYS],
                    "bst": int(r["bst"]),
                    "wt": float(r["weight_kg"]),
                    "abils": abils_list,
                    "rel": forms_by_base.get(r["base_species_id"], [sid]),
                    "weak": buckets,
                    "moves": sorted(learnsets_by_sp.get(sid, [])),
                    "q": " ".join(uniq_search),
                }
            )

    natures_out = [
        {
            "key": key,
            "zh": info.name_zh,
            "en": info.name_en,
            "plus": info.plus,
            "minus": info.minus,
        }
        for key, info in NATURES.items()
    ]

    bundle = {
        "meta": {
            "showdownCommit": meta.get("showdown_commit", ""),
            "syncedAtUtc": meta.get("synced_at_utc", ""),
            "activeVgcFormats": baseline.get("active_vgc_formats", []),
            "speciesCount": len(species_out),
            "movesCount": len(moves_out),
            "itemsCount": len(items_out),
        },
        "typeZh": TYPE_ZH,
        "natures": natures_out,
        "species": species_out,
        "moves": moves_out,
        "items": items_out,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(bundle, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    return bundle
