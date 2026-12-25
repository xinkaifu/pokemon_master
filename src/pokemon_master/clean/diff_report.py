"""Semantic diff engine and morning report generator for Pokémon Champions Showdown data."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_BASELINE_PATH = Path("data/baseline_meta.json")
DEFAULT_REPORTS_DIR = Path("data/reports")

_SPECIES_TRACKED_FIELDS: tuple[str, ...] = (
    "type1",
    "type2",
    "hp",
    "atk",
    "def",
    "spa",
    "spd",
    "spe",
    "ability_0_id",
    "ability_1_id",
    "ability_h_id",
    "required_item_id",
    "weight_kg",
    "doubles_tier",
)

_MOVE_TRACKED_FIELDS: tuple[str, ...] = (
    "type",
    "category",
    "base_power",
    "accuracy",
    "always_hits",
    "champions_pp",
    "priority",
    "target",
)

_ITEM_TRACKED_FIELDS: tuple[str, ...] = (
    "is_mega_stone",
    "mega_evolves_from",
    "mega_evolves_to",
    "fling_power",
)


def extract_champions_vgc_formats(formats_ts_text: str) -> list[dict[str, str]]:
    """Extract active `[Gen 9 Champions] VGC ...` format entries from `config/formats.ts`."""
    results: list[dict[str, str]] = []
    # Match object blocks containing `[Gen 9 Champions]` and `VGC`
    pattern = re.compile(
        r'name:\s*"(\[Gen 9 Champions\][^"]*VGC[^"]*)"(.*?)(?=\n\t\},\n|\Z)',
        re.DOTALL,
    )
    for m in pattern.finditer(formats_ts_text):
        name = m.group(1)
        block = m.group(2)
        mod_m = re.search(r"mod:\s*'([^']+)'", block)
        ruleset_m = re.search(r"ruleset:\s*(\[[^\]]*\])", block, re.DOTALL)
        banlist_m = re.search(r"banlist:\s*(\[[^\]]*\])", block, re.DOTALL)
        results.append(
            {
                "name": name,
                "mod": mod_m.group(1) if mod_m else "champions",
                "ruleset": re.sub(r"\s+", " ", ruleset_m.group(1)).strip() if ruleset_m else "",
                "banlist": re.sub(r"\s+", " ", banlist_m.group(1)).strip() if banlist_m else "",
            }
        )
    return results


@dataclass(slots=True)
class DataDiff:
    baseline_commit: str
    latest_commit: str
    changed_core_files: list[str] = field(default_factory=list)
    upstream_commits: list[dict[str, str]] = field(default_factory=list)

    formats_added: list[dict[str, str]] = field(default_factory=list)
    formats_removed: list[dict[str, str]] = field(default_factory=list)
    formats_modified: list[dict[str, Any]] = field(default_factory=list)

    species_added: list[dict[str, Any]] = field(default_factory=list)
    species_removed: list[dict[str, Any]] = field(default_factory=list)
    species_modified: list[dict[str, Any]] = field(default_factory=list)

    moves_added: list[dict[str, Any]] = field(default_factory=list)
    moves_removed: list[dict[str, Any]] = field(default_factory=list)
    moves_modified: list[dict[str, Any]] = field(default_factory=list)

    items_added: list[dict[str, Any]] = field(default_factory=list)
    items_removed: list[dict[str, Any]] = field(default_factory=list)
    items_modified: list[dict[str, Any]] = field(default_factory=list)

    abilities_added: list[dict[str, Any]] = field(default_factory=list)
    abilities_removed: list[dict[str, Any]] = field(default_factory=list)

    learnsets_changed: list[dict[str, Any]] = field(default_factory=list)

    @property
    def has_semantic_changes(self) -> bool:
        return any(
            (
                self.formats_added,
                self.formats_removed,
                self.formats_modified,
                self.species_added,
                self.species_removed,
                self.species_modified,
                self.moves_added,
                self.moves_removed,
                self.moves_modified,
                self.items_added,
                self.items_removed,
                self.items_modified,
                self.abilities_added,
                self.abilities_removed,
                self.learnsets_changed,
            )
        )

    def summary_counts(self) -> dict[str, int]:
        return {
            "formats_changes": len(self.formats_added)
            + len(self.formats_removed)
            + len(self.formats_modified),
            "species_added": len(self.species_added),
            "species_removed": len(self.species_removed),
            "species_modified": len(self.species_modified),
            "moves_added": len(self.moves_added),
            "moves_removed": len(self.moves_removed),
            "moves_modified": len(self.moves_modified),
            "items_added": len(self.items_added),
            "items_removed": len(self.items_removed),
            "items_modified": len(self.items_modified),
            "abilities_added": len(self.abilities_added),
            "abilities_removed": len(self.abilities_removed),
            "learnsets_species_changed": len(self.learnsets_changed),
        }


def compute_champions_diff(
    old_tables: dict[str, Any],
    new_tables: dict[str, Any],
    *,
    old_formats: list[dict[str, str]] | None = None,
    new_formats: list[dict[str, str]] | None = None,
    changed_core_files: list[str] | None = None,
    upstream_commits: list[dict[str, str]] | None = None,
) -> DataDiff:
    """Compute field-level semantic diff between two Champions static table snapshots."""
    old_meta = old_tables["sync_metadata"][0]
    new_meta = new_tables["sync_metadata"][0]

    diff = DataDiff(
        baseline_commit=str(old_meta.get("showdown_commit", "")),
        latest_commit=str(new_meta.get("showdown_commit", "")),
        changed_core_files=list(changed_core_files or []),
        upstream_commits=list(upstream_commits or []),
    )

    # 1. Formats diff
    old_fmt_map = {f["name"]: f for f in (old_formats or [])}
    new_fmt_map = {f["name"]: f for f in (new_formats or [])}
    for name in sorted(set(new_fmt_map) - set(old_fmt_map)):
        diff.formats_added.append(new_fmt_map[name])
    for name in sorted(set(old_fmt_map) - set(new_fmt_map)):
        diff.formats_removed.append(old_fmt_map[name])
    for name in sorted(set(old_fmt_map) & set(new_fmt_map)):
        if old_fmt_map[name] != new_fmt_map[name]:
            diff.formats_modified.append(
                {"name": name, "old": old_fmt_map[name], "new": new_fmt_map[name]}
            )

    # 2. Legal Species & Mega forms diff
    old_sp = {r["species_id"]: r for r in old_tables["species"] if r["is_champions_legal"]}
    new_sp = {r["species_id"]: r for r in new_tables["species"] if r["is_champions_legal"]}
    for sid in sorted(set(new_sp) - set(old_sp)):
        diff.species_added.append(new_sp[sid])
    for sid in sorted(set(old_sp) - set(new_sp)):
        diff.species_removed.append(old_sp[sid])
    for sid in sorted(set(old_sp) & set(new_sp)):
        changes = {}
        for f in _SPECIES_TRACKED_FIELDS:
            if old_sp[sid][f] != new_sp[sid][f]:
                changes[f] = {"old": old_sp[sid][f], "new": new_sp[sid][f]}
        if changes:
            diff.species_modified.append(
                {
                    "species_id": sid,
                    "name_zh": new_sp[sid]["name_zh"],
                    "name_en": new_sp[sid]["name_en"],
                    "changes": changes,
                }
            )

    # 3. Legal Moves diff
    old_mv = {r["move_id"]: r for r in old_tables["moves"] if r["is_champions_legal"]}
    new_mv = {r["move_id"]: r for r in new_tables["moves"] if r["is_champions_legal"]}
    for mid in sorted(set(new_mv) - set(old_mv)):
        diff.moves_added.append(new_mv[mid])
    for mid in sorted(set(old_mv) - set(new_mv)):
        diff.moves_removed.append(old_mv[mid])
    for mid in sorted(set(old_mv) & set(new_mv)):
        changes = {}
        for f in _MOVE_TRACKED_FIELDS:
            if old_mv[mid][f] != new_mv[mid][f]:
                changes[f] = {"old": old_mv[mid][f], "new": new_mv[mid][f]}
        if changes:
            diff.moves_modified.append(
                {
                    "move_id": mid,
                    "name_zh": new_mv[mid]["name_zh"],
                    "name_en": new_mv[mid]["name_en"],
                    "changes": changes,
                }
            )

    # 4. Legal Items diff
    old_it = {r["item_id"]: r for r in old_tables["items"] if r["is_champions_legal"]}
    new_it = {r["item_id"]: r for r in new_tables["items"] if r["is_champions_legal"]}
    for iid in sorted(set(new_it) - set(old_it)):
        diff.items_added.append(new_it[iid])
    for iid in sorted(set(old_it) - set(new_it)):
        diff.items_removed.append(old_it[iid])
    for iid in sorted(set(old_it) & set(new_it)):
        changes = {}
        for f in _ITEM_TRACKED_FIELDS:
            if old_it[iid][f] != new_it[iid][f]:
                changes[f] = {"old": old_it[iid][f], "new": new_it[iid][f]}
        if changes:
            diff.items_modified.append(
                {
                    "item_id": iid,
                    "name_zh": new_it[iid]["name_zh"],
                    "name_en": new_it[iid]["name_en"],
                    "changes": changes,
                }
            )

    # 5. Legal Abilities diff
    old_ab = {r["ability_id"]: r for r in old_tables["abilities"] if r["is_champions_legal"]}
    new_ab = {r["ability_id"]: r for r in new_tables["abilities"] if r["is_champions_legal"]}
    for aid in sorted(set(new_ab) - set(old_ab)):
        diff.abilities_added.append(new_ab[aid])
    for aid in sorted(set(old_ab) - set(new_ab)):
        diff.abilities_removed.append(old_ab[aid])

    # 6. Curated Learnsets diff (for species legal in both snapshots)
    old_ls: dict[str, set[str]] = {}
    for row in old_tables["learnsets"]:
        if row["species_id"] in old_sp:
            old_ls.setdefault(row["species_id"], set()).add(row["move_id"])
    new_ls: dict[str, set[str]] = {}
    for row in new_tables["learnsets"]:
        if row["species_id"] in new_sp:
            new_ls.setdefault(row["species_id"], set()).add(row["move_id"])

    all_mv_names = {
        r["move_id"]: f"{r['name_zh']}({r['name_en']})"
        for r in (old_tables["moves"] + new_tables["moves"])
    }
    for sid in sorted(set(old_sp) & set(new_sp)):
        added_mvs = sorted(new_ls.get(sid, set()) - old_ls.get(sid, set()))
        removed_mvs = sorted(old_ls.get(sid, set()) - new_ls.get(sid, set()))
        if added_mvs or removed_mvs:
            diff.learnsets_changed.append(
                {
                    "species_id": sid,
                    "name_zh": new_sp[sid]["name_zh"],
                    "name_en": new_sp[sid]["name_en"],
                    "added": [all_mv_names.get(m, m) for m in added_mvs],
                    "removed": [all_mv_names.get(m, m) for m in removed_mvs],
                }
            )

    return diff


def render_morning_report_md(diff: DataDiff, *, report_date: str | None = None) -> str:
    """Render a clean Chinese Markdown morning report from a `DataDiff`."""
    date_str = report_date or datetime.now(UTC).strftime("%Y-%m-%d")
    counts = diff.summary_counts()

    lines: list[str] = [
        f"# Pokémon Champions 早报 · Showdown 数据变动巡检 ({date_str})",
        "",
        f"- **基准 Commit**：`{diff.baseline_commit[:12]}`",
        f"- **最新 Commit**：`{diff.latest_commit[:12]}`",
        f"- **巡检结论**：{'**检测到实质性数据变动，已自动更新数据库**' if diff.has_semantic_changes else '**核心对战数据无实质性变动**'}",
        "",
    ]

    if diff.changed_core_files:
        lines.append("## 触发检测的上游核心文件")
        for f in diff.changed_core_files:
            lines.append(f"- `{f}`")
        lines.append("")

    if not diff.has_semantic_changes:
        lines.append(
            "> 本次上游提交未改变任何 Pokémon Champions 合法宝可梦数值、招式、道具、特性、技能池或 VGC 赛制定义。"
        )
        return "\n".join(lines) + "\n"

    lines.extend(
        [
            "## 变动总览",
            "",
            "| 维度 | 新增 | 移除 | 数值/规则修改 |",
            "| :--- | :---: | :---: | :---: |",
            f"| **VGC 赛制定义** | {len(diff.formats_added)} | {len(diff.formats_removed)} | {len(diff.formats_modified)} |",
            f"| **合法宝可梦 / Mega** | {counts['species_added']} | {counts['species_removed']} | {counts['species_modified']} |",
            f"| **合法招式** | {counts['moves_added']} | {counts['moves_removed']} | {counts['moves_modified']} |",
            f"| **合法道具 / Mega 石** | {counts['items_added']} | {counts['items_removed']} | {counts['items_modified']} |",
            f"| **合法特性** | {counts['abilities_added']} | {counts['abilities_removed']} | 0 |",
            f"| **技能池变动宝可梦数** | - | - | {counts['learnsets_species_changed']} |",
            "",
        ]
    )

    if diff.formats_added or diff.formats_removed or diff.formats_modified:
        lines.append("## 1. VGC Champions 赛制变动")
        for f in diff.formats_added:
            lines.append(f"- **新增赛制**：`{f['name']}` (mod: `{f['mod']}`)")
        for f in diff.formats_removed:
            lines.append(f"- **移除赛制**：`{f['name']}`")
        for f in diff.formats_modified:
            lines.append(f"- **规则更新**：`{f['name']}`")
        lines.append("")

    if diff.species_added or diff.species_removed or diff.species_modified:
        lines.append("## 2. 宝可梦与 Mega 形态变动")
        for s in diff.species_added:
            lines.append(
                f"- **新增合法**：{s['name_zh']} ({s['name_en']}) — "
                f"`{s['hp']}/{s['atk']}/{s['def']}/{s['spa']}/{s['spd']}/{s['spe']}`"
            )
        for s in diff.species_removed:
            lines.append(f"- **移出合法池**：{s['name_zh']} ({s['name_en']})")
        for s in diff.species_modified:
            ch_txt = ", ".join(
                f"`{k}`: `{v['old']}` -> `{v['new']}`" for k, v in s["changes"].items()
            )
            lines.append(f"- **属性/数值调整**：{s['name_zh']} ({s['name_en']}) — {ch_txt}")
        lines.append("")

    if diff.moves_added or diff.moves_removed or diff.moves_modified:
        lines.append("## 3. 招式数值与合法性变动")
        for m in diff.moves_added:
            lines.append(
                f"- **新增合法招式**：{m['name_zh']} ({m['name_en']}) — 威力 `{m['base_power']}`, 实机 PP `{m['champions_pp']}`"
            )
        for m in diff.moves_removed:
            lines.append(f"- **移出合法池**：{m['name_zh']} ({m['name_en']})")
        for m in diff.moves_modified:
            ch_txt = ", ".join(
                f"`{k}`: `{v['old']}` -> `{v['new']}`" for k, v in m["changes"].items()
            )
            lines.append(f"- **招式参数改动**：{m['name_zh']} ({m['name_en']}) — {ch_txt}")
        lines.append("")

    if diff.items_added or diff.items_removed or diff.items_modified:
        lines.append("## 4. 道具与 Mega 石变动")
        for it in diff.items_added:
            lines.append(f"- **新增合法道具**：{it['name_zh']} ({it['name_en']})")
        for it in diff.items_removed:
            lines.append(f"- **移出合法池**：{it['name_zh']} ({it['name_en']})")
        for it in diff.items_modified:
            ch_txt = ", ".join(
                f"`{k}`: `{v['old']}` -> `{v['new']}`" for k, v in it["changes"].items()
            )
            lines.append(f"- **道具参数改动**：{it['name_zh']} ({it['name_en']}) — {ch_txt}")
        lines.append("")

    if diff.abilities_added or diff.abilities_removed:
        lines.append("## 5. 特性变动")
        for ab in diff.abilities_added:
            lines.append(f"- **新增合法特性**：{ab['name_zh']} ({ab['name_en']})")
        for ab in diff.abilities_removed:
            lines.append(f"- **移出合法池**：{ab['name_zh']} ({ab['name_en']})")
        lines.append("")

    if diff.learnsets_changed:
        lines.append(f"## 6. 实机招式池变动（共 {len(diff.learnsets_changed)} 只宝可梦）")
        for entry in diff.learnsets_changed[:30]:
            parts = []
            if entry["added"]:
                parts.append(f"+新增: {', '.join(entry['added'])}")
            if entry["removed"]:
                parts.append(f"-移除: {', '.join(entry['removed'])}")
            lines.append(f"- **{entry['name_zh']} ({entry['name_en']})**：{'；'.join(parts)}")
        if len(diff.learnsets_changed) > 30:
            lines.append(f"- *（其余 {len(diff.learnsets_changed) - 30} 只省略展示）*")
        lines.append("")

    if diff.upstream_commits:
        lines.append("## 关联上游 Showdown 提交记录（最近 10 条）")
        for c in diff.upstream_commits[-10:]:
            lines.append(f"- `{c['sha']}` ({c['date'][:10]}) {c['message']}")
        lines.append("")

    return "\n".join(lines) + "\n"


def load_baseline_meta(path: Path = DEFAULT_BASELINE_PATH) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def save_baseline_meta(
    showdown_commit: str,
    *,
    active_vgc_formats: list[str],
    legal_counts: dict[str, int],
    path: Path = DEFAULT_BASELINE_PATH,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "showdown_commit": showdown_commit,
        "updated_at_utc": datetime.now(UTC).isoformat(),
        "active_vgc_formats": active_vgc_formats,
        "legal_counts": legal_counts,
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
