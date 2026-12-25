"""Merge Pokémon Showdown base tables with `mods/champions` overrides and Chinese translations."""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pokemon_master.clean.ts_parser import parse_showdown_ts_table
from pokemon_master.domain.stats import calc_champions_pp, calc_lv50_benchmarks
from pokemon_master.domain.typechart import STANDARD_TYPES, TYPE_ZH, build_defensive_chart


def to_id(text: str) -> str:
    """Convert any Showdown entity name into its canonical lowercase alphanumeric ID."""
    return "".join(ch for ch in text.lower() if ch.isalnum())


def normalize_alias_key(text: str) -> str:
    """Normalize English or Chinese lookup queries (case-insensitive, strips spaces/hyphens)."""
    cleaned = text.strip().lower()
    for ch in (" ", "-", "_", ".", "'", "’", ":", "：", "（", "）", "(", ")", "·"):
        cleaned = cleaned.replace(ch, "")
    return cleaned


# Official Simplified Chinese overrides for brand-new 2026 Champions entities not yet in PokeAPI CSV
CURATED_ABILITY_ZH: dict[str, str] = {
    "specialorder": "特级",
}

CURATED_ABILITY_DESC_ZH: dict[str, str] = {
    "auraguard": "受到接触类招式攻击时，所受伤害减半。",
    "dragonize": "一般属性的招式会变为龙属性，威力会提高至 1.2 倍。",
    "eelevate": "免疫地面属性招式；打倒对手时，自身最高的一项能力提高 1 级。",
    "firemane": "使出火属性招式时，自身的攻击和特攻变为 1.5 倍。",
    "megasol": "自身使出招式时，视为处于大晴天天气下（日光束/日光刃瞬发、气象球变为火属性且享晴天加成、光合作用回复 2/3 HP）。",
    "piercingdrill": "使出接触类招式时可穿透对手的守住类防护，造成原本 1/4 的伤害。",
    "specialorder": "出场时，自身的特攻提高 1 级。",
    "spicyspray": "受到攻击招式命中时，会让攻击方陷入灼伤状态。",
}

# Prefer turn-based mainline Chinese text over real-time spin-offs (Legends: Z-A / Arceus)
_TURN_BASED_VG_PRIORITY: tuple[int, ...] = (32, 27, 26, 25, 23, 22, 21, 20, 18, 17)
_TURN_BASED_VG_RANK: dict[int, int] = {vg: i for i, vg in enumerate(_TURN_BASED_VG_PRIORITY)}

# Common player typo / nickname aliases for ergonomic Chinese queries
PLAYER_SPECIES_ALIASES: dict[str, str] = {
    "大纽拉": "sneasler",
    "洗翠纽拉": "sneaselhisui",
    "纽拉": "sneasel",
    "火多兰恩": "heatran",
    "水洛托姆": "rotomwash",
    "洗衣机": "rotomwash",
    "火洛托姆": "rotomheat",
    "微波炉": "rotomheat",
    "草洛托姆": "rotommow",
    "割草机": "rotommow",
    "冰洛托姆": "rotomfrost",
    "电冰箱": "rotomfrost",
    "飞洛托姆": "rotomfan",
    "电风扇": "rotomfan",
    "母爱管侍": "indeedeef",
    "公爱管侍": "indeedee",
    "母幽尾玄鱼": "basculegionf",
    "公幽尾玄鱼": "basculegion",
    "赫月熊": "ursalunabloodmoon",
    "赫月月月熊": "ursalunabloodmoon",
    "阿罗拉九尾": "ninetalesalola",
    "冰九尾": "ninetalesalola",
    "伽勒尔双弹瓦斯": "weezinggalar",
}

FORME_ZH_MAP: dict[str, str] = {
    "Alola": "阿罗拉{base}",
    "Galar": "伽勒尔{base}",
    "Hisui": "洗翠{base}",
    "Paldea": "帕底亚{base}",
    "Paldea-Combat": "帕底亚{base}(斗战种)",
    "Paldea-Blaze": "帕底亚{base}(火炽种)",
    "Paldea-Aqua": "帕底亚{base}(水澜种)",
    "Mega": "超级{base}",
    "Mega-X": "超级{base}X",
    "Mega-Y": "超级{base}Y",
    "Mega-Z": "超级{base}Z",
    "Eternal": "{base}(永恒之花)",
    "Eternal-Mega": "超级{base}(永恒之花)",
    "Curly-Mega": "超级{base}(上弯姿势)",
    "Droopy": "{base}(下垂姿势)",
    "Droopy-Mega": "超级{base}(下垂姿势)",
    "Stretchy": "{base}(平挺姿势)",
    "Stretchy-Mega": "超级{base}(平挺姿势)",
    "Wash": "清洗{base}",
    "Heat": "加热{base}",
    "Frost": "结冰{base}",
    "Fan": "旋转{base}",
    "Mow": "切割{base}",
    "F": "{base}(雌性)",
    "M": "{base}(雄性)",
    "Therian": "{base}(灵兽形态)",
    "Bloodmoon": "{base}(赫月)",
    "Blade": "{base}(刀剑形态)",
    "Four": "{base}(四只家庭)",
    "Small": "{base}(小尺寸)",
    "Large": "{base}(大尺寸)",
    "Super": "{base}(特大尺寸)",
    "Low-Key": "{base}(低调的样子)",
    "Busted": "{base}(现形的样子)",
    "Noice": "{base}(解冻头)",
    "Hangry": "{base}(空腹花纹)",
    "Antique": "{base}(真品)",
    "Masterpiece": "{base}(杰作)",
    "Midnight": "{base}(黑夜的样子)",
    "Dusk": "{base}(黄昏的样子)",
    "Wellspring": "{base}(水井面具)",
    "Hearthflame": "{base}(火灶面具)",
    "Cornerstone": "{base}(础石面具)",
    "Galar-Zen": "伽勒尔{base}(达摩模式)",
    "Zen": "{base}(达摩模式)",
}


def _load_pokeapi_species_zh(csv_path: Path) -> dict[int, str]:
    by_num: dict[int, dict[str, str]] = {}
    with csv_path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            lang = row["local_language_id"]
            if lang in ("12", "4"):
                by_num.setdefault(int(row["pokemon_species_id"]), {})[lang] = row["name"]
    return {num: langs.get("12") or langs["4"] for num, langs in by_num.items() if langs}


def _load_pokeapi_en_id_to_zh(csv_path: Path, id_col: str) -> dict[str, str]:
    by_num: dict[str, dict[str, str]] = {}
    with csv_path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            lang = row["local_language_id"]
            if lang in ("9", "12", "4"):
                by_num.setdefault(row[id_col], {})[lang] = row["name"]
    out: dict[str, str] = {}
    for langs in by_num.values():
        en = langs.get("9")
        zh = langs.get("12") or langs.get("4")
        if en and zh:
            out[to_id(en)] = zh
    return out


def _clean_zh_flavor(text: str) -> str:
    """Clean line-break padding and stray spaces between CJK characters in PokeAPI flavor text."""
    import re

    lines = [seg.strip() for seg in text.replace("\r", "\n").splitlines() if seg.strip()]
    joined = "".join(lines)
    # Remove stray line-wrap spaces between Chinese punctuation/characters
    return re.sub(
        r"(?<=[\u4e00-\u9fff，。！？、；：（）])\s+(?=[\u4e00-\u9fff，。！？、；：（）])",
        "",
        joined,
    )


def _load_pokeapi_flavor_zh(
    flavor_csv: Path,
    names_csv: Path,
    id_col: str,
) -> dict[str, str]:
    """Load official Simplified Chinese flavor text preferring turn-based mainline games."""
    if not flavor_csv.exists():
        return {}
    id_to_en: dict[str, str] = {}
    with names_csv.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["local_language_id"] == "9":
                id_to_en[row[id_col]] = to_id(row["name"])

    # Score tuple (lower is better): (lang_rank, is_realtime_spinoff, vg_rank, -vg_id)
    best: dict[str, tuple[tuple[int, int, int, int], str]] = {}
    with flavor_csv.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            lang = row["language_id"]
            if lang not in ("12", "4"):
                continue
            eid = row[id_col]
            vg = int(row["version_group_id"])
            cleaned = _clean_zh_flavor(row["flavor_text"])
            if not cleaned:
                continue
            lang_rank = 0 if lang == "12" else 1
            if vg in _TURN_BASED_VG_RANK:
                score = (lang_rank, 0, _TURN_BASED_VG_RANK[vg], -vg)
            else:
                score = (lang_rank, 1, 999, -vg)
            if eid not in best or score < best[eid][0]:
                best[eid] = (score, cleaned)

    out: dict[str, str] = {}
    for eid, (_, txt) in best.items():
        en_id = id_to_en.get(eid)
        if en_id:
            out[en_id] = txt
    return out


def _format_species_zh(base_zh: str, forme: str | None) -> str:
    if not forme:
        return base_zh
    template = FORME_ZH_MAP.get(forme)
    if template:
        return template.format(base=base_zh)
    if forme.endswith("-Mega"):
        sub = forme[:-5]
        return f"超级{base_zh}({sub})"
    return f"{base_zh}({forme})"


def _pick_text_desc(text_entry: dict[str, Any] | None) -> tuple[str | None, str | None]:
    if not text_entry:
        return None, None
    # Prefer champions-specific text block if ever present, else default Gen 9 description
    champ_block = text_entry.get("champions")
    if isinstance(champ_block, dict):
        short_d = champ_block.get("shortDesc") or text_entry.get("shortDesc")
        full_d = champ_block.get("desc") or text_entry.get("desc") or short_d
        return short_d, full_d
    short_d = text_entry.get("shortDesc") or text_entry.get("desc")
    full_d = text_entry.get("desc") or short_d
    return short_d, full_d


def build_champions_tables(raw_dir: Path) -> dict[str, Any]:
    """Parse raw Showdown + Champions Mod + PokeAPI files into normalized row tables."""
    manifest = json.loads((raw_dir / "manifest.json").read_text(encoding="utf-8"))

    pokedex_raw = parse_showdown_ts_table((raw_dir / "pokedex.ts").read_text(encoding="utf-8"))
    moves_raw = parse_showdown_ts_table((raw_dir / "moves.ts").read_text(encoding="utf-8"))
    items_raw = parse_showdown_ts_table((raw_dir / "items.ts").read_text(encoding="utf-8"))
    abilities_raw = parse_showdown_ts_table((raw_dir / "abilities.ts").read_text(encoding="utf-8"))
    typechart_raw = parse_showdown_ts_table((raw_dir / "typechart.ts").read_text(encoding="utf-8"))

    text_moves = parse_showdown_ts_table((raw_dir / "text_moves.ts").read_text(encoding="utf-8"))
    text_items = parse_showdown_ts_table((raw_dir / "text_items.ts").read_text(encoding="utf-8"))
    text_abilities = parse_showdown_ts_table(
        (raw_dir / "text_abilities.ts").read_text(encoding="utf-8")
    )

    c_formats = parse_showdown_ts_table(
        (raw_dir / "champions_formats_data.ts").read_text(encoding="utf-8")
    )
    c_moves = parse_showdown_ts_table((raw_dir / "champions_moves.ts").read_text(encoding="utf-8"))
    c_items = parse_showdown_ts_table((raw_dir / "champions_items.ts").read_text(encoding="utf-8"))
    c_abilities = parse_showdown_ts_table(
        (raw_dir / "champions_abilities.ts").read_text(encoding="utf-8")
    )
    c_learnsets = parse_showdown_ts_table(
        (raw_dir / "champions_learnsets.ts").read_text(encoding="utf-8")
    )

    species_num_zh = _load_pokeapi_species_zh(raw_dir / "pokemon_species_names.csv")
    move_zh_map = _load_pokeapi_en_id_to_zh(raw_dir / "move_names.csv", "move_id")
    move_desc_zh_map = _load_pokeapi_flavor_zh(
        raw_dir / "move_flavor_text.csv",
        raw_dir / "move_names.csv",
        "move_id",
    )
    item_zh_map = _load_pokeapi_en_id_to_zh(raw_dir / "item_names.csv", "item_id")
    item_desc_zh_map = _load_pokeapi_flavor_zh(
        raw_dir / "item_flavor_text.csv",
        raw_dir / "item_names.csv",
        "item_id",
    )
    ability_zh_map = {
        **_load_pokeapi_en_id_to_zh(raw_dir / "ability_names.csv", "ability_id"),
        **CURATED_ABILITY_ZH,
    }
    ability_desc_zh_map = {
        **_load_pokeapi_flavor_zh(
            raw_dir / "ability_flavor_text.csv",
            raw_dir / "ability_names.csv",
            "ability_id",
        ),
        **CURATED_ABILITY_DESC_ZH,
    }

    # 1. Type effectiveness
    def_chart = build_defensive_chart(typechart_raw)
    type_rows: list[dict[str, Any]] = []
    for def_t in STANDARD_TYPES:
        for atk_t in STANDARD_TYPES:
            type_rows.append(
                {
                    "attacking_type": atk_t,
                    "defending_type": def_t,
                    "multiplier": def_chart[def_t][atk_t],
                }
            )

    alias_map: dict[tuple[str, str], dict[str, Any]] = {}

    def register_alias(
        raw_alias: str, entity_type: str, target_id: str, primary: bool = False
    ) -> None:
        key = normalize_alias_key(raw_alias)
        if not key:
            return
        slot = (key, entity_type)
        if slot not in alias_map or (primary and not alias_map[slot]["is_primary"]):
            alias_map[slot] = {
                "alias_key": key,
                "entity_type": entity_type,
                "target_id": target_id,
                "is_primary": primary,
            }

    # 2. Abilities
    ability_rows: list[dict[str, Any]] = []
    for ab_id, base_ab in abilities_raw.items():
        num = int(base_ab.get("num", 0))
        if num <= 0:
            continue
        mod_ab = c_abilities.get(ab_id)
        if mod_ab:
            merged = {**base_ab, **mod_ab} if mod_ab.get("inherit", True) else mod_ab
        else:
            merged = dict(base_ab)
        name_en = str(merged.get("name") or base_ab["name"])
        name_zh = ability_zh_map.get(ab_id, name_en)
        nonstd = merged.get("isNonstandard")
        is_legal = nonstd is None
        short_d, full_d = _pick_text_desc(text_abilities.get(ab_id))

        ability_rows.append(
            {
                "ability_id": ab_id,
                "num": num,
                "name_en": name_en,
                "name_zh": name_zh,
                "rating": float(merged["rating"]) if merged.get("rating") is not None else None,
                "is_champions_legal": is_legal,
                "is_nonstandard": str(nonstd) if nonstd is not None else None,
                "short_desc_zh": ability_desc_zh_map.get(ab_id),
                "short_desc": short_d,
                "full_desc": full_d,
            }
        )
        register_alias(ab_id, "ability", ab_id, primary=True)
        register_alias(name_en, "ability", ab_id, primary=True)
        register_alias(name_zh, "ability", ab_id, primary=is_legal)

    # Note: Mega Tatsugiri's Special Order has `isNonstandard: 'Future'` in base abilities.ts
    # and isn't explicitly overridden in `champions/abilities.ts` yet even though Mega Tatsugiri is DOU!
    # Mark any ability possessed by a Champions-legal species as legal below after building species.

    # 3. Items
    item_rows: list[dict[str, Any]] = []
    for it_id, base_it in items_raw.items():
        num = int(base_it.get("num", 0))
        if num <= 0 or base_it.get("isNonstandard") == "CAP":
            continue
        mod_it = c_items.get(it_id)
        if mod_it:
            merged = {**base_it, **mod_it} if mod_it.get("inherit", True) else mod_it
        else:
            merged = dict(base_it)

        name_en = str(merged.get("name") or base_it["name"])
        name_zh = item_zh_map.get(it_id, name_en)
        nonstd = merged.get("isNonstandard")
        is_legal = nonstd is None

        mega_stone_raw = merged.get("megaStone")
        is_mega_stone = bool(mega_stone_raw)
        mega_from: str | None = None
        mega_to: str | None = None
        mega_map_json: str | None = None
        if isinstance(mega_stone_raw, dict) and mega_stone_raw:
            normalized_mega_map = {to_id(k): to_id(v) for k, v in mega_stone_raw.items()}
            mega_map_json = json.dumps(normalized_mega_map, ensure_ascii=False)
            first_from, first_to = next(iter(normalized_mega_map.items()))
            mega_from, mega_to = first_from, first_to
        elif isinstance(mega_stone_raw, str):
            mega_to = to_id(mega_stone_raw)
            if merged.get("megaEvolves"):
                mega_from = to_id(str(merged["megaEvolves"]))
            mega_map_json = json.dumps({mega_from or "": mega_to}, ensure_ascii=False)

        fling = merged.get("fling")
        fling_power = (
            int(fling["basePower"]) if isinstance(fling, dict) and "basePower" in fling else None
        )
        short_d, full_d = _pick_text_desc(text_items.get(it_id))

        item_rows.append(
            {
                "item_id": it_id,
                "num": num,
                "name_en": name_en,
                "name_zh": name_zh,
                "is_mega_stone": is_mega_stone,
                "mega_stone_map_json": mega_map_json,
                "mega_evolves_from": mega_from,
                "mega_evolves_to": mega_to,
                "fling_power": fling_power,
                "sprite_num": int(merged.get("spritenum") or 0),
                "is_champions_legal": is_legal,
                "is_nonstandard": str(nonstd) if nonstd is not None else None,
                "short_desc_zh": item_desc_zh_map.get(it_id),
                "short_desc": short_d,
                "full_desc": full_d,
            }
        )
        register_alias(it_id, "item", it_id, primary=True)
        register_alias(name_en, "item", it_id, primary=True)
        register_alias(name_zh, "item", it_id, primary=is_legal)

    # 4. Moves
    move_rows: list[dict[str, Any]] = []
    for mv_id, base_mv in moves_raw.items():
        num = int(base_mv.get("num", 0))
        if num <= 0 or base_mv.get("isNonstandard") == "CAP":
            continue
        orig_bp = int(base_mv.get("basePower", 0))
        mod_mv = c_moves.get(mv_id)
        if mod_mv:
            merged = {**base_mv, **mod_mv} if mod_mv.get("inherit", True) else mod_mv
        else:
            merged = dict(base_mv)

        name_en = str(merged.get("name") or base_mv["name"])
        name_zh = move_zh_map.get(mv_id, name_en)
        mv_type = str(merged["type"])
        category = str(merged["category"])
        bp = int(merged.get("basePower", 0))
        acc_raw = merged.get("accuracy")
        always_hits = acc_raw is True
        accuracy = None if always_hits else int(acc_raw)

        raw_pp = int(merged.get("pp", 1))
        no_pp_boosts = bool(merged.get("noPPBoosts", False))
        capped_pp, champions_pp = calc_champions_pp(raw_pp, no_pp_boosts=no_pp_boosts)

        priority = int(merged.get("priority", 0))
        target = str(merged.get("target", "normal"))
        is_spread = target in ("allAdjacentFoes", "allAdjacent", "all")
        flags_json = json.dumps(merged.get("flags") or {}, ensure_ascii=False, sort_keys=True)

        nonstd = merged.get("isNonstandard")
        is_z_or_max = bool(merged.get("isZ") or merged.get("isMax"))
        is_legal = (nonstd is None) and (not is_z_or_max)
        short_d, full_d = _pick_text_desc(text_moves.get(mv_id))

        move_rows.append(
            {
                "move_id": mv_id,
                "num": num,
                "name_en": name_en,
                "name_zh": name_zh,
                "type": mv_type,
                "type_zh": TYPE_ZH.get(mv_type, mv_type),
                "category": category,
                "base_power": bp,
                "base_power_gen9_orig": orig_bp,
                "is_power_modified": bp != orig_bp,
                "accuracy": accuracy,
                "always_hits": always_hits,
                "raw_pp": raw_pp,
                "capped_pp": capped_pp,
                "champions_pp": champions_pp,
                "no_pp_boosts": no_pp_boosts,
                "priority": priority,
                "target": target,
                "is_spread_doubles": is_spread,
                "flags_json": flags_json,
                "is_champions_legal": is_legal,
                "is_nonstandard": str(nonstd)
                if nonstd is not None
                else ("Z/Max" if is_z_or_max else None),
                "short_desc_zh": move_desc_zh_map.get(mv_id),
                "short_desc": short_d,
                "full_desc": full_d,
            }
        )
        register_alias(mv_id, "move", mv_id, primary=True)
        register_alias(name_en, "move", mv_id, primary=True)
        register_alias(name_zh, "move", mv_id, primary=is_legal)

    # 5. Species & Lv.50 Benchmarks
    species_rows: list[dict[str, Any]] = []
    benchmark_rows: list[dict[str, Any]] = []
    legal_species_ability_ids: set[str] = set()

    for sp_id, sp in pokedex_raw.items():
        dex_num = int(sp.get("num", 0))
        if dex_num <= 0 or sp.get("isNonstandard") in ("CAP", "Custom", "Pokestar"):
            continue

        name_en = str(sp["name"])
        base_species_name = str(sp.get("baseSpecies") or name_en)
        base_species_id = to_id(base_species_name)
        forme = str(sp["forme"]) if sp.get("forme") else None

        base_zh = species_num_zh.get(dex_num, base_species_name)
        name_zh = _format_species_zh(base_zh, forme)

        # FormatsData resolution (with baseSpecies inheritance when cosmetic/battle-only form omits tier)
        fmt = c_formats.get(sp_id)
        if not fmt or (
            fmt.get("tier") is None
            and fmt.get("doublesTier") is None
            and fmt.get("isNonstandard") is None
        ):
            fmt = c_formats.get(base_species_id, {})
        fmt = fmt or {}

        tier = fmt.get("tier")
        doubles_tier = fmt.get("doublesTier")
        nonstd = fmt.get("isNonstandard")
        # Exclude Gigantamax forms even if base species exists
        if forme and "Gmax" in forme:
            nonstd = nonstd or "Past"
            tier = "Illegal"

        is_legal = (nonstd is None) and (tier not in ("Illegal", "Unreleased", None))

        is_mega = bool(forme and ("Mega" in forme or forme == "Primal"))
        battle_only = bool(sp.get("battleOnly")) or is_mega
        req_item = sp.get("requiredItem")
        req_item_id = to_id(req_item) if isinstance(req_item, str) else None
        changes_from = sp.get("changesFrom") or (
            sp.get("battleOnly") if isinstance(sp.get("battleOnly"), str) else None
        )
        changes_from_id = to_id(changes_from) if isinstance(changes_from, str) else None

        types = sp.get("types") or ["Normal"]
        type1 = str(types[0])
        type2 = str(types[1]) if len(types) > 1 else None

        bs = sp["baseStats"]
        base_stats_map = {
            "hp": int(bs["hp"]),
            "atk": int(bs["atk"]),
            "def": int(bs["def"]),
            "spa": int(bs["spa"]),
            "spd": int(bs["spd"]),
            "spe": int(bs["spe"]),
        }
        bst = sum(base_stats_map.values())

        abils = sp.get("abilities") or {}
        ab0 = to_id(abils["0"]) if "0" in abils else None
        ab1 = to_id(abils["1"]) if "1" in abils else None
        abh = to_id(abils["H"]) if "H" in abils else None
        abs_sp = to_id(abils["S"]) if "S" in abils else None

        if is_legal:
            for aid in (ab0, ab1, abh, abs_sp):
                if aid:
                    legal_species_ability_ids.add(aid)

        species_rows.append(
            {
                "species_id": sp_id,
                "dex_num": dex_num,
                "name_en": name_en,
                "name_zh": name_zh,
                "base_species_id": base_species_id,
                "forme": forme,
                "is_mega": is_mega,
                "battle_only": battle_only,
                "required_item_id": req_item_id,
                "changes_from_id": changes_from_id,
                "type1": type1,
                "type2": type2,
                "type1_zh": TYPE_ZH.get(type1, type1),
                "type2_zh": TYPE_ZH.get(type2, type2) if type2 else None,
                **base_stats_map,
                "bst": bst,
                "ability_0_id": ab0,
                "ability_1_id": ab1,
                "ability_h_id": abh,
                "ability_s_id": abs_sp,
                "weight_kg": float(sp.get("weightkg", 0.0)),
                "height_m": float(sp.get("heightm", 0.0)),
                "tier": str(tier) if tier else None,
                "doubles_tier": str(doubles_tier) if doubles_tier else None,
                "is_champions_legal": is_legal,
                "is_nonstandard": str(nonstd) if nonstd is not None else None,
            }
        )

        bm = calc_lv50_benchmarks(base_stats_map, species_id=sp_id)
        benchmark_rows.append({"species_id": sp_id, **bm})

        # Aliases (English, Chinese, Mega variants)
        register_alias(sp_id, "species", sp_id, primary=True)
        register_alias(name_en, "species", sp_id, primary=True)
        register_alias(name_zh, "species", sp_id, primary=(forme is None or is_legal))
        if is_mega and forme:
            suffix = forme.replace("Mega", "").strip("-")
            if suffix in ("", "X", "Y", "Z"):
                register_alias(f"Mega{base_zh}{suffix}", "species", sp_id)
                register_alias(f"{base_zh}Mega{suffix}", "species", sp_id)
                register_alias(f"Mega {base_species_name} {suffix}".strip(), "species", sp_id)

    for zh_nick, target_sp_id in PLAYER_SPECIES_ALIASES.items():
        register_alias(zh_nick, "species", target_sp_id)

    # Ensure abilities used by legal Champions species (e.g., Mega Tatsugiri's Special Order) are marked legal
    for ab_row in ability_rows:
        if ab_row["ability_id"] in legal_species_ability_ids and not ab_row["is_champions_legal"]:
            ab_row["is_champions_legal"] = True
            ab_row["is_nonstandard"] = None

    # 6. Champions Learnsets (with form inheritance for Megas & cosmetic/battle-only forms)
    species_by_id = {r["species_id"]: r for r in species_rows}
    learnset_rows: list[dict[str, Any]] = []

    for sp_id, sp_row in species_by_id.items():
        direct = (c_learnsets.get(sp_id) or {}).get("learnset")
        inherited = False
        if direct is None and sp_row["is_champions_legal"]:
            # Try changes_from_id first (e.g. Floette-Mega -> Floette-Eternal, Raichu-Alola -> ...), then base_species_id
            for parent_key in (sp_row["changes_from_id"], sp_row["base_species_id"]):
                if parent_key and parent_key in c_learnsets:
                    direct = (c_learnsets[parent_key] or {}).get("learnset")
                    if direct is not None:
                        inherited = True
                        break
        if not direct:
            continue
        for mv_id, sources in direct.items():
            src_str = (
                ",".join(str(x) for x in sources) if isinstance(sources, list) else str(sources)
            )
            learnset_rows.append(
                {
                    "species_id": sp_id,
                    "move_id": mv_id,
                    "learn_sources": src_str,
                    "is_inherited_from_base": inherited,
                }
            )

    legal_species_count = sum(1 for r in species_rows if r["is_champions_legal"])
    legal_moves_count = sum(1 for r in move_rows if r["is_champions_legal"])
    legal_items_count = sum(1 for r in item_rows if r["is_champions_legal"])
    legal_abilities_count = sum(1 for r in ability_rows if r["is_champions_legal"])

    meta_row = {
        "showdown_repo": manifest.get("showdown_repo", "smogon/pokemon-showdown"),
        "showdown_commit": manifest.get("showdown_commit", "master"),
        "synced_at_utc": manifest.get("synced_at_utc", ""),
        "built_at_utc": datetime.now(UTC).isoformat(),
        "legal_species_count": legal_species_count,
        "legal_moves_count": legal_moves_count,
        "legal_items_count": legal_items_count,
        "legal_abilities_count": legal_abilities_count,
    }

    return {
        "sync_metadata": [meta_row],
        "type_effectiveness": type_rows,
        "abilities": ability_rows,
        "items": item_rows,
        "moves": move_rows,
        "species": species_rows,
        "species_lv50_benchmarks": benchmark_rows,
        "learnsets": learnset_rows,
        "aliases": list(alias_map.values()),
    }
