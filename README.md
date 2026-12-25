# pokemon_master

Pokémon Champions VGC 双打静态真值数据库、数据清洗与策略分析代码库。

## 快速使用（v1：Showdown Champions 静态真值库与实机对账）

```bash
# 1. 安装依赖
uv sync

# 2. 同步最新 Showdown + mods/champions 静态数据并构建本地 DuckDB 数据库
uv run pm sync

# 3. 实机对账查询示例（支持中英文名称与形态简称）
uv run pm inspect "烈咬陆鲨"
uv run pm inspect "Garchomp-Mega-Z"
uv run pm calc "大纽拉" --nature Adamant --sp 2/32/0/0/0/32
uv run pm moves "长毛巨魔"
uv run pm move "锚缠"

# 4. 每日早间巡检（对比 Showdown 上游核心数据变动、自动更新并生成早报）
uv run pm daily-check

# 5. 运行自动化自检与单元测试
uv run pytest
```
