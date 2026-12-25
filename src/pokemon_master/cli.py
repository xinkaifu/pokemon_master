"""Rich CLI for syncing and cross-checking Pokémon Champions VGC static ground-truth data."""

from __future__ import annotations

import shutil
import tempfile
from datetime import datetime
from pathlib import Path

import typer
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from pokemon_master.clean import (
    DEFAULT_BASELINE_PATH,
    DEFAULT_REPORTS_DIR,
    build_champions_tables,
    compute_champions_diff,
    extract_champions_vgc_formats,
    load_baseline_meta,
    render_morning_report_md,
    save_baseline_meta,
)
from pokemon_master.db import (
    DEFAULT_DB_PATH,
    DEFAULT_RAW_DIR,
    ChampionsDex,
    build_champions_duckdb,
)
from pokemon_master.domain import STAT_KEYS, calc_stat_lv50
from pokemon_master.ingest import POKEAPI_I18N_FILES, fetch_upstream_status, sync_showdown_raw

app = typer.Typer(
    name="pm",
    help="Pokémon Champions VGC 静态真值数据库与实机对账工具",
    no_args_is_help=True,
)
console = Console()

_STAT_LABELS_ZH = {
    "hp": "HP",
    "atk": "攻击 (Atk)",
    "def": "防御 (Def)",
    "spa": "特攻 (SpA)",
    "spd": "特防 (SpD)",
    "spe": "速度 (Spe)",
}


def _ensure_db(db_path: Path = DEFAULT_DB_PATH, raw_dir: Path = DEFAULT_RAW_DIR) -> ChampionsDex:
    if not db_path.exists():
        console.print(
            "[yellow]本地数据库尚未构建，正在首次同步 Showdown Champions 静态源...[/yellow]"
        )
        sync_showdown_raw(raw_dir, force=False)
        build_champions_duckdb(raw_dir=raw_dir, db_path=db_path)
    return ChampionsDex(db_path)


@app.command("sync")
def cmd_sync(
    force: bool = typer.Option(False, "--force", "-f", help="强制重新从远端下载最新原始文件"),
    raw_dir: Path = typer.Option(DEFAULT_RAW_DIR, "--raw-dir"),
    db_path: Path = typer.Option(DEFAULT_DB_PATH, "--db"),
) -> None:
    """下载最新 Showdown + mods/champions 数据并构建本地 DuckDB 数据库。"""
    manifest = sync_showdown_raw(raw_dir, force=force)
    counts = build_champions_duckdb(raw_dir=raw_dir, db_path=db_path)
    with ChampionsDex(db_path) as dex:
        meta = dex.metadata()

    t = Table(title="Pokémon Champions 静态数据库构建完成", box=box.ROUNDED)
    t.add_column("项目", style="cyan")
    t.add_column("数值 / 状态", style="green")
    t.add_row("Showdown 源码 Commit", str(manifest.get("showdown_commit"))[:12])
    t.add_row("数据库路径", str(db_path))
    t.add_row(
        "合法宝可梦形态 / 总收录形态",
        f"{meta['legal_species_count']} / {counts['species']}",
    )
    t.add_row("合法招式 / 总招式", f"{meta['legal_moves_count']} / {counts['moves']}")
    t.add_row("合法道具 / 总道具", f"{meta['legal_items_count']} / {counts['items']}")
    t.add_row("合法特性 / 总特性", f"{meta['legal_abilities_count']} / {counts['abilities']}")
    t.add_row("实机技能池映射行数", str(counts["learnsets"]))
    t.add_row("中英文检索别名数", str(counts["aliases"]))
    console.print(t)


@app.command("inspect")
def cmd_inspect(
    pokemon: str = typer.Argument(
        ..., help="宝可梦中/英文名或形态（如 烈咬陆鲨 / Garchomp-Mega-Z / 大狃拉）"
    ),
    db_path: Path = typer.Option(DEFAULT_DB_PATH, "--db"),
) -> None:
    """输出宝可梦完整静态档案与 Lv.50 面板对账卡（对标实机详情页）。"""
    with _ensure_db(db_path) as dex:
        sp = dex.get_species(pokemon)

    legal_badge = (
        "[bold green]✓ Champions 实机合法[/bold green]"
        if sp["is_champions_legal"]
        else f"[bold red]✗ Champions 未开放 ({sp['is_nonstandard'] or sp['tier']})[/bold red]"
    )
    types_str = f"{sp['type1_zh']} ({sp['type1']})"
    if sp["type2"]:
        types_str += f" / {sp['type2_zh']} ({sp['type2']})"

    ab_parts = []
    for ab in sp["abilities"]:
        tag = f"[{ab['slot']}]" if ab["slot"] in ("H", "S") else f"({ab['slot']})"
        ab_parts.append(f"{tag} [bold]{ab['name_zh']}[/bold] ({ab['name_en']})")
    ab_str = "  |  ".join(ab_parts)

    item_line = ""
    if sp["required_item"]:
        ri = sp["required_item"]
        item_line = f"\n绑定道具/Mega石: [magenta]{ri['name_zh']} ({ri['name_en']})[/magenta]"

    header = (
        f"[bold cyan]#{sp['dex_num']:04d} {sp['name_zh']} / {sp['name_en']}[/bold cyan]   {legal_badge}\n"
        f"属性: {types_str}   |   身高/体重: {sp['height_m']}m / {sp['weight_kg']}kg   |   双打分级: {sp['doubles_tier'] or '-'}\n"
        f"特性: {ab_str}{item_line}"
    )
    console.print(Panel(header, border_style="cyan"))

    # Stats & Lv.50 Benchmarks table
    st = Table(
        title=f"Lv.50 能力值全档位对账表 (种族值总和 BST = {sp['bst']})", box=box.SIMPLE_HEAVY
    )
    st.add_column("项目", style="bold")
    st.add_column("种族值", justify="right", style="cyan")
    st.add_column("-性格 / 0 SP", justify="right", style="dim")
    st.add_column("中性 / 0 SP", justify="right")
    st.add_column("中性 / 32 SP", justify="right", style="yellow")
    st.add_column("+性格 / 32 SP", justify="right", style="bold green")

    neg_nat_for = {
        "atk": "Bold",
        "def": "Lonely",
        "spa": "Adamant",
        "spd": "Naughty",
        "spe": "Brave",
    }
    pos_nat_for = {"atk": "Adamant", "def": "Bold", "spa": "Modest", "spd": "Calm", "spe": "Jolly"}

    for k in STAT_KEYS:
        base_v = sp[k]
        if k == "hp":
            v_0 = calc_stat_lv50("hp", base_v, 0, species_id=sp["species_id"])
            v_32 = calc_stat_lv50("hp", base_v, 32, species_id=sp["species_id"])
            st.add_row(_STAT_LABELS_ZH[k], str(base_v), "-", str(v_0), str(v_32), "-")
        else:
            v_neg0 = calc_stat_lv50(k, base_v, 0, neg_nat_for[k], species_id=sp["species_id"])
            v_neu0 = calc_stat_lv50(k, base_v, 0, "Serious", species_id=sp["species_id"])
            v_neu32 = calc_stat_lv50(k, base_v, 32, "Serious", species_id=sp["species_id"])
            v_pos32 = calc_stat_lv50(k, base_v, 32, pos_nat_for[k], species_id=sp["species_id"])
            st.add_row(
                _STAT_LABELS_ZH[k],
                str(base_v),
                str(v_neg0),
                str(v_neu0),
                str(v_neu32),
                str(v_pos32),
            )
    console.print(st)

    bm = sp["lv50_benchmarks"]
    console.print(
        f"[bold]关键速度派生线 (基于极速 {bm['max_spe_pos']})[/bold]: "
        f"顺风×2 = [green]{bm['tailwind_max_spe']}[/green]  |  "
        f"围巾×1.5 = [yellow]{bm['scarf_max_spe']}[/yellow]  |  "
        f"-1速(冻风/电网) = [red]{bm['minus1_max_spe']}[/red]  |  "
        f"底速(空间线) = [magenta]{bm['min_spe_neg']}[/magenta]"
    )

    # Defensive type matchups summary
    tz = sp["type_zh_map"]
    buckets: dict[float, list[str]] = {4.0: [], 2.0: [], 0.5: [], 0.25: [], 0.0: []}
    for atk_t, mult in sp["defensive_matchups"].items():
        if mult in buckets:
            buckets[mult].append(f"{tz.get(atk_t, atk_t)}({atk_t})")
    match_lines = []
    for m_val, label, color in (
        (4.0, "4倍弱点", "bold red"),
        (2.0, "2倍弱点", "red"),
        (0.5, "1/2抗性", "green"),
        (0.25, "1/4抗性", "bold green"),
        (0.0, "免疫(0倍)", "bold cyan"),
    ):
        if buckets[m_val]:
            match_lines.append(f"[{color}]{label}[/{color}]: {', '.join(buckets[m_val])}")
    console.print(Panel("\n".join(match_lines), title="防御端属性抗性与弱点", border_style="blue"))

    # Related / Mega forms
    if sp["related_forms"]:
        rt = Table(title="关联形态 / Mega 进化对比", box=box.SIMPLE)
        rt.add_column("形态名称", style="cyan")
        rt.add_column("实机状态")
        rt.add_column("属性")
        rt.add_column("HP/Atk/Def/SpA/SpD/Spe (BST)", justify="right")
        rt.add_column("Lv.50 准速/极速", justify="right", style="green")
        for rf in sp["related_forms"]:
            rf_t = rf["type1"] + (f"/{rf['type2']}" if rf["type2"] else "")
            rf_st = f"{rf['hp']}/{rf['atk']}/{rf['def']}/{rf['spa']}/{rf['spd']}/{rf['spe']} ({rf['bst']})"
            rf_leg = "[green]合法[/green]" if rf["is_champions_legal"] else "[dim]未开放[/dim]"
            rt.add_row(
                f"{rf['name_zh']} ({rf['name_en']})",
                rf_leg,
                rf_t,
                rf_st,
                f"{rf['max_spe_neutral']} / {rf['max_spe_pos']}",
            )
        console.print(rt)


@app.command("calc")
def cmd_calc(
    pokemon: str = typer.Argument(..., help="宝可梦中/英文名"),
    nature: str = typer.Option(
        "Serious",
        "--nature",
        "-n",
        help="性格（支持中文如 固执/爽朗/胆小 或英文 Adamant/Jolly/Timid）",
    ),
    sp: str = typer.Option(
        "0/0/0/0/0/0", "--sp", "-s", help="66点能力点分配 HP/Atk/Def/SpA/SpD/Spe，如 2/32/0/0/0/32"
    ),
    db_path: Path = typer.Option(DEFAULT_DB_PATH, "--db"),
) -> None:
    """按游戏内「能力点训练」规则计算指定性格 + 66 SP 在 50 级的精确实际面板。"""
    with _ensure_db(db_path) as dex:
        res = dex.calc_stats(pokemon, nature=nature, sp_spread=sp)

    title = (
        f"{res['name_zh']} ({res['name_en']})  |  "
        f"性格: {res['nature_zh']} ({res['nature_en']})  |  "
        f"已用 SP: {res['total_sp']} / 66"
    )
    t = Table(title=title, box=box.ROUNDED)
    t.add_column("能力项", style="bold")
    t.add_column("种族值", justify="right", style="cyan")
    t.add_column("投入 SP (0-32)", justify="right", style="yellow")
    t.add_column("性格修正", justify="center")
    t.add_column("Lv.50 实机数值", justify="right", style="bold green")

    for k in STAT_KEYS:
        mod_str = "1.0x"
        if res["nature_plus"] == k and res["nature_minus"] != k:
            mod_str = "[green]▲ 1.1x[/green]"
        elif res["nature_minus"] == k and res["nature_plus"] != k:
            mod_str = "[red]▼ 0.9x[/red]"
        t.add_row(
            _STAT_LABELS_ZH[k],
            str(res["base_stats"][k]),
            str(res["sp_spread"][k]),
            mod_str,
            str(res["lv50_stats"][k]),
        )
    console.print(t)


@app.command("moves")
def cmd_moves(
    pokemon: str = typer.Argument(..., help="宝可梦中/英文名"),
    category: str | None = typer.Option(
        None, "--category", "-c", help="按分类筛选: Physical / Special / Status"
    ),
    move_type: str | None = typer.Option(
        None, "--type", "-t", help="按属性筛选（英文如 Fire 或中文如 火）"
    ),
    db_path: Path = typer.Option(DEFAULT_DB_PATH, "--db"),
) -> None:
    """列出某只宝可梦在 Pokémon Champions 实机中的完整可学招式池。"""
    with _ensure_db(db_path) as dex:
        sp = dex.get_species(pokemon)
        df = dex.get_learnset(pokemon, legal_only=True)

    if category:
        df = df.filter(df["category"].str.to_lowercase() == category.strip().lower())
    if move_type:
        q = move_type.strip().lower()
        df = df.filter(
            (df["type"].str.to_lowercase() == q) | (df["type_zh"].str.to_lowercase() == q)
        )

    t = Table(
        title=f"{sp['name_zh']} ({sp['name_en']}) Champions 实机招式池 (共 {len(df)} 个)",
        box=box.SIMPLE_HEAVY,
    )
    t.add_column("招式 (中 / 英)", style="cyan")
    t.add_column("属性")
    t.add_column("分类")
    t.add_column("威力", justify="right", style="bold")
    t.add_column("命中", justify="right")
    t.add_column("实机 PP", justify="right", style="green")
    t.add_column("先制", justify="right")
    t.add_column("范围")

    for r in df.to_dicts():
        bp_str = "-" if r["base_power"] == 0 else str(r["base_power"])
        if r["is_power_modified"] and r["base_power"] > 0:
            bp_str = (
                f"[yellow]{r['base_power']}[/yellow] [dim](原{r['base_power_gen9_orig']})[/dim]"
            )
        acc_str = "必中" if r["always_hits"] else f"{r['accuracy']}%"
        pri_str = (
            f"+{r['priority']}"
            if r["priority"] > 0
            else (str(r["priority"]) if r["priority"] < 0 else "-")
        )
        spread_str = "[magenta]AOE[/magenta]" if r["is_spread_doubles"] else r["target"]
        t.add_row(
            f"{r['name_zh']} ({r['name_en']})",
            f"{r['type_zh']}",
            r["category"],
            bp_str,
            acc_str,
            str(r["champions_pp"]),
            pri_str,
            spread_str,
        )
    console.print(t)


@app.command("move")
def cmd_move(
    move_name: str = typer.Argument(..., help="招式中/英文名（如 掷锚 / Anchor Shot / 守住）"),
    db_path: Path = typer.Option(DEFAULT_DB_PATH, "--db"),
) -> None:
    """查询单个招式在 Pokémon Champions 中的精确数值与改动对比。"""
    with _ensure_db(db_path) as dex:
        mv = dex.get_move(move_name)

    leg = (
        "[green]✓ 实机可用[/green]"
        if mv["is_champions_legal"]
        else f"[red]✗ 未开放 ({mv['is_nonstandard']})[/red]"
    )
    bp_line = str(mv["base_power"]) if mv["base_power"] else "-"
    if mv["is_power_modified"]:
        bp_line += f"  [yellow](Champions 专属改动: 正作原为 {mv['base_power_gen9_orig']})[/yellow]"
    acc_line = "必中 (—)" if mv["always_hits"] else f"{mv['accuracy']}%"
    body = (
        f"[bold cyan]{mv['name_zh']} / {mv['name_en']}[/bold cyan]   {leg}\n"
        f"属性 / 分类: {mv['type_zh']} ({mv['type']}) / {mv['category']}\n"
        f"威力: [bold]{bp_line}[/bold]   |   命中: {acc_line}   |   先制度: {mv['priority']}\n"
        f"实机对战 PP: [bold green]{mv['champions_pp']}[/bold green]  [dim](Champions 基础 PP: {mv['raw_pp']}, 封顶后基础: {mv['capped_pp']})[/dim]\n"
        f"作用目标: {mv['target']}  ({'双打范围伤害 0.75x' if mv['is_spread_doubles'] else '单体/非分散'})\n"
        f"效果简述: {mv['short_desc'] or '-'}"
    )
    console.print(Panel(body, border_style="cyan"))


@app.command("modified-moves")
def cmd_modified_moves(
    db_path: Path = typer.Option(DEFAULT_DB_PATH, "--db"),
) -> None:
    """列出所有在 Pokémon Champions 中相较正作调整过基础威力的合法招式。"""
    with _ensure_db(db_path) as dex:
        df = dex.list_modified_moves(legal_only=True)

    t = Table(title=f"Pokémon Champions 威力调整合法招式清单 (共 {len(df)} 个)", box=box.ROUNDED)
    t.add_column("招式 (中 / 英)", style="cyan")
    t.add_column("属性")
    t.add_column("分类")
    t.add_column("正作原威力", justify="right", style="dim")
    t.add_column("Champions 实机威力", justify="right", style="bold yellow")
    t.add_column("命中", justify="right")
    t.add_column("实机 PP", justify="right", style="green")

    for r in df.to_dicts():
        t.add_row(
            f"{r['name_zh']} ({r['name_en']})",
            r["type_zh"],
            r["category"],
            str(r["base_power_gen9_orig"]),
            str(r["base_power"]),
            "必中" if r["accuracy"] is None else f"{r['accuracy']}%",
            str(r["champions_pp"]),
        )
    console.print(t)


@app.command("validate")
def cmd_validate(
    db_path: Path = typer.Option(DEFAULT_DB_PATH, "--db"),
) -> None:
    """运行数据库全量引用闭环、双语覆盖与实机公式不变量校验。"""
    with _ensure_db(db_path) as dex:
        checks = dex.validate_integrity()

    t = Table(title="Champions 静态数据库一致性自检报告", box=box.ROUNDED)
    t.add_column("校验项", style="bold")
    t.add_column("结果", justify="center")
    t.add_column("详细指标")

    all_ok = True
    for chk in checks:
        all_ok = all_ok and chk.passed
        badge = "[bold green]PASS[/bold green]" if chk.passed else "[bold red]FAIL[/bold red]"
        t.add_row(chk.name, badge, chk.detail)
    console.print(t)
    if not all_ok:
        raise typer.Exit(code=1)


@app.command("daily-check")
def cmd_daily_check(
    from_commit: str | None = typer.Option(
        None,
        "--from-commit",
        help="手动指定对比基准 Showdown commit（默认读取 data/baseline_meta.json）",
    ),
    auto_sync: bool = typer.Option(
        True, "--auto-sync/--no-auto-sync", help="检测到核心文件变动时自动同步更新本地数据库与基准"
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run", help="仅做对比并打印早报，不覆盖本地 DuckDB 或 baseline_meta.json"
    ),
    always_write_report: bool = typer.Option(
        False, "--always-write-report", help="即使无实质变动也写入当日早报 Markdown 文件"
    ),
    raw_dir: Path = typer.Option(DEFAULT_RAW_DIR, "--raw-dir"),
    db_path: Path = typer.Option(DEFAULT_DB_PATH, "--db"),
    baseline_path: Path = typer.Option(DEFAULT_BASELINE_PATH, "--baseline"),
    report_dir: Path = typer.Option(DEFAULT_REPORTS_DIR, "--report-dir"),
) -> None:
    """每日早间巡检：对比 Pokémon Showdown 核心数据变动、自动更新数据库并生成早报。"""
    baseline_meta = load_baseline_meta(baseline_path)
    baseline_sha = from_commit or (baseline_meta.get("showdown_commit") if baseline_meta else None)

    status = fetch_upstream_status(baseline_sha)
    latest_sha = status["latest_commit"]

    console.print(
        Panel(
            f"基准 Commit: [cyan]{(baseline_sha or '未初始化')[:12]}[/cyan]   |   "
            f"Showdown 最新 Commit: [green]{latest_sha[:12]}[/green] ({status['latest_commit_date'][:10]})\n"
            f"核心数据路径改动文件数: [bold]{len(status['changed_core_files'])}[/bold]",
            title="Pokémon Showdown 上游巡检状态",
            border_style="cyan",
        )
    )

    if baseline_sha and not status["has_core_file_changes"]:
        console.print(
            "[bold green]✓ 今日核心基础数据与 Champions 规则无任何变动，无需更新。[/bold green]"
        )
        if not dry_run and auto_sync and baseline_sha != latest_sha and baseline_meta:
            save_baseline_meta(
                latest_sha,
                active_vgc_formats=baseline_meta.get("active_vgc_formats", []),
                legal_counts=baseline_meta.get("legal_counts", {}),
                path=baseline_path,
            )
        return

    # Need to build baseline & latest tables to compute exact field-level diff
    with tempfile.TemporaryDirectory(prefix="pm_daily_diff_") as tmp_str:
        tmp_root = Path(tmp_str)
        old_raw = tmp_root / "old_raw"
        new_raw = tmp_root / "new_raw"

        # Seed cached PokeAPI CSVs into temp dirs to avoid redundant downloads
        for target_dir in (old_raw, new_raw):
            target_dir.mkdir(parents=True, exist_ok=True)
            for csv_name in POKEAPI_I18N_FILES:
                src_csv = raw_dir / csv_name
                if src_csv.exists():
                    shutil.copy2(src_csv, target_dir / csv_name)

        sync_showdown_raw(new_raw, force=False, showdown_ref=latest_sha)
        new_tables = build_champions_tables(new_raw)
        new_formats = extract_champions_vgc_formats(
            (new_raw / "config_formats.ts").read_text(encoding="utf-8")
        )

        if baseline_sha:
            sync_showdown_raw(old_raw, force=False, showdown_ref=baseline_sha)
            old_tables = build_champions_tables(old_raw)
            old_formats = extract_champions_vgc_formats(
                (old_raw / "config_formats.ts").read_text(encoding="utf-8")
            )
            diff = compute_champions_diff(
                old_tables,
                new_tables,
                old_formats=old_formats,
                new_formats=new_formats,
                changed_core_files=status["changed_core_files"],
                upstream_commits=status["commits_between"],
            )
        else:
            # First-time baseline initialization
            diff = compute_champions_diff(
                new_tables,
                new_tables,
                old_formats=new_formats,
                new_formats=new_formats,
                changed_core_files=[],
                upstream_commits=[],
            )

        today_str = datetime.now().strftime("%Y-%m-%d")
        report_md = render_morning_report_md(diff, report_date=today_str)

        if auto_sync and not dry_run:
            sync_showdown_raw(raw_dir, force=True, showdown_ref=latest_sha)
            build_champions_duckdb(raw_dir=raw_dir, db_path=db_path)
            meta = new_tables["sync_metadata"][0]
            save_baseline_meta(
                latest_sha,
                active_vgc_formats=[f["name"] for f in new_formats],
                legal_counts={
                    "species": meta["legal_species_count"],
                    "moves": meta["legal_moves_count"],
                    "items": meta["legal_items_count"],
                    "abilities": meta["legal_abilities_count"],
                },
                path=baseline_path,
            )

        if diff.has_semantic_changes or always_write_report:
            report_dir.mkdir(parents=True, exist_ok=True)
            report_path = report_dir / f"morning_report_{today_str}.md"
            if not dry_run:
                report_path.write_text(report_md, encoding="utf-8")
                console.print(f"[bold yellow]已生成早间变动报告: {report_path}[/bold yellow]\n")

        console.print(report_md)


@app.command("export-web")
def cmd_export_web(
    db_path: Path = typer.Option(DEFAULT_DB_PATH, "--db"),
    out_path: Path = typer.Option(Path("web/src/data/champions_dex.json"), "--out", "-o"),
) -> None:
    """导出精简中文静态 JSON 数据包供实战速查 Web App 使用。"""
    from pokemon_master.export_web import export_web_json

    _ensure_db(db_path).close()
    bundle = export_web_json(db_path=db_path, out_path=out_path)
    size_kb = out_path.stat().st_size / 1024
    console.print(
        f"[bold green]✓ 已导出 Web 静态数据包:[/bold green] {out_path} "
        f"({size_kb:.1f} KB | 合法形态 {bundle['meta']['speciesCount']} 个 | 合法招式 {bundle['meta']['movesCount']} 个)"
    )


if __name__ == "__main__":
    app()
