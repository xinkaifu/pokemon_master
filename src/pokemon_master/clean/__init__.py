"""Data cleaning, normalization, and Showdown Champions overlay pipeline."""

from pokemon_master.clean.champions_merger import (
    build_champions_tables,
    normalize_alias_key,
    to_id,
)
from pokemon_master.clean.diff_report import (
    DEFAULT_BASELINE_PATH,
    DEFAULT_REPORTS_DIR,
    DataDiff,
    compute_champions_diff,
    extract_champions_vgc_formats,
    load_baseline_meta,
    render_morning_report_md,
    save_baseline_meta,
)
from pokemon_master.clean.ts_parser import parse_showdown_ts_table

__all__ = [
    "DEFAULT_BASELINE_PATH",
    "DEFAULT_REPORTS_DIR",
    "DataDiff",
    "build_champions_tables",
    "compute_champions_diff",
    "extract_champions_vgc_formats",
    "load_baseline_meta",
    "normalize_alias_key",
    "parse_showdown_ts_table",
    "render_morning_report_md",
    "save_baseline_meta",
    "to_id",
]
