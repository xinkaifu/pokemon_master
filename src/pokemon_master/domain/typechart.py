"""18-Type defensive and offensive effectiveness engine for Pokémon Champions."""

from __future__ import annotations

STANDARD_TYPES: tuple[str, ...] = (
    "Normal",
    "Fire",
    "Water",
    "Electric",
    "Grass",
    "Ice",
    "Fighting",
    "Poison",
    "Ground",
    "Flying",
    "Psychic",
    "Bug",
    "Rock",
    "Ghost",
    "Dragon",
    "Dark",
    "Steel",
    "Fairy",
)

TYPE_ZH: dict[str, str] = {
    "Normal": "一般",
    "Fire": "火",
    "Water": "水",
    "Electric": "电",
    "Grass": "草",
    "Ice": "冰",
    "Fighting": "格斗",
    "Poison": "毒",
    "Ground": "地面",
    "Flying": "飞行",
    "Psychic": "超能力",
    "Bug": "虫",
    "Rock": "岩石",
    "Ghost": "幽灵",
    "Dragon": "龙",
    "Dark": "恶",
    "Steel": "钢",
    "Fairy": "妖精",
    "Stellar": "星晶",
}

# Showdown `typechart.ts` damageTaken codes:
# 0 = neutral (1x), 1 = super-effective (2x), 2 = resist (0.5x), 3 = immune (0x)
SHOWDOWN_DAMAGE_TAKEN_CODE_TO_MULT: dict[int, float] = {
    0: 1.0,
    1: 2.0,
    2: 0.5,
    3: 0.0,
}


def build_defensive_chart(raw_typechart: dict[str, dict]) -> dict[str, dict[str, float]]:
    """Convert Showdown `TypeChart` into `{DefendingType: {AttackingType: multiplier}}`."""
    chart: dict[str, dict[str, float]] = {}
    canonical_name = {t.lower(): t for t in STANDARD_TYPES}
    for type_key, payload in raw_typechart.items():
        def_name = canonical_name.get(type_key.lower())
        if not def_name:
            continue
        dmg_taken = payload.get("damageTaken", {})
        row: dict[str, float] = {}
        for atk_type in STANDARD_TYPES:
            code = dmg_taken.get(atk_type, 0)
            if isinstance(code, int) and code in SHOWDOWN_DAMAGE_TAKEN_CODE_TO_MULT:
                row[atk_type] = SHOWDOWN_DAMAGE_TAKEN_CODE_TO_MULT[code]
            else:
                row[atk_type] = 1.0
        chart[def_name] = row
    return chart


def calc_defensive_matchups(
    defending_types: list[str] | tuple[str, ...],
    defensive_chart: dict[str, dict[str, float]],
) -> dict[str, float]:
    """Compute final incoming damage multiplier from all 18 attacking types."""
    valid_types = [t for t in defending_types if t and t in defensive_chart]
    result: dict[str, float] = {}
    for atk in STANDARD_TYPES:
        mult = 1.0
        for d_type in valid_types:
            mult *= defensive_chart[d_type].get(atk, 1.0)
        result[atk] = mult
    return result
