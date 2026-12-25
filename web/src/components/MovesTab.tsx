import { useMemo, useState, type SyntheticEvent } from 'react'
import type { MoveEntry, SpeciesEntry } from '../types'
import { getFallbackSpriteUrl, getHomeSpriteUrl } from '../utils/championsMath'
import { MoveCategoryIcon } from './MoveCategoryIcon'

interface MovesTabProps {
  moves: Record<string, MoveEntry>
  speciesList: SpeciesEntry[]
  selectedMoveId: string
  onSelectMoveId: (moveId: string) => void
  onJumpToSpecies: (speciesId: string) => void
}

type MoveFilterKey = 'ALL' | 'priority' | 'speed' | 'protect' | 'mod' | 'P' | 'S' | 'St'
type LearnerSortKey = 'spe' | 'bst' | 'num'

export function MovesTab({
  moves,
  speciesList,
  selectedMoveId,
  onSelectMoveId,
  onJumpToSpecies,
}: MovesTabProps) {
  const [query, setQuery] = useState('')
  const [filterKey, setFilterKey] = useState<MoveFilterKey>('ALL')
  const [learnerSort, setLearnerSort] = useState<LearnerSortKey>('spe')
  const [showMegaLearners, setShowMegaLearners] = useState(true)

  const allMoves = useMemo(() => {
    return Object.entries(moves)
      .map(([id, mv]) => ({ id, mv }))
      .sort((a, b) => a.mv.zh.localeCompare(b.mv.zh, 'zh'))
  }, [moves])

  const learnersByMove = useMemo(() => {
    const map = new Map<string, SpeciesEntry[]>()
    for (const sp of speciesList) {
      for (const mid of sp.moves) {
        let arr = map.get(mid)
        if (!arr) {
          arr = []
          map.set(mid, arr)
        }
        arr.push(sp)
      }
    }
    return map
  }, [speciesList])

  const filteredMoves = useMemo(() => {
    const q = query.trim().toLowerCase().replace(/[\s\-_.'’]/g, '')
    return allMoves.filter(({ id, mv }) => {
      if (filterKey === 'priority' && !mv.tags.includes('priority')) return false
      if (filterKey === 'speed' && !mv.tags.includes('speed')) return false
      if (filterKey === 'protect' && !mv.tags.includes('protect')) return false
      if (filterKey === 'mod' && !mv.mod) return false
      if ((filterKey === 'P' || filterKey === 'S' || filterKey === 'St') && mv.cat !== filterKey) {
        return false
      }
      if (!q) return true
      return (
        mv.zh.toLowerCase().includes(q) ||
        mv.en.toLowerCase().includes(q) ||
        id.includes(q) ||
        mv.q.includes(q) ||
        mv.tZh.toLowerCase().includes(q)
      )
    })
  }, [allMoves, filterKey, query])

  const activeId = moves[selectedMoveId] ? selectedMoveId : (filteredMoves[0]?.id ?? 'protect')
  const activeMove = moves[activeId]

  const learners = useMemo(() => {
    const raw = learnersByMove.get(activeId) ?? []
    const list = showMegaLearners ? [...raw] : raw.filter((s) => !s.isMega)
    list.sort((a, b) => {
      if (learnerSort === 'spe') return b.bs[5] - a.bs[5] || b.bst - a.bst || a.num - b.num
      if (learnerSort === 'bst') return b.bst - a.bst || b.bs[5] - a.bs[5] || a.num - b.num
      return a.num - b.num || (a.isMega ? 1 : 0) - (b.isMega ? 1 : 0)
    })
    return list
  }, [learnersByMove, activeId, learnerSort, showMegaLearners])

  const handleSpriteError = (sp: SpeciesEntry) => (e: SyntheticEvent<HTMLImageElement>) => {
    const img = e.currentTarget
    if (img.dataset.fallbackApplied) return
    img.dataset.fallbackApplied = '1'
    img.src = getFallbackSpriteUrl(sp)
  }

  return (
    <main className="main-container moves-tab-grid">
      {/* LEFT: Move Search & List */}
      <section className="card tab-list-card" aria-label="招式搜索与列表">
        <div className="section-header">
          <h1 className="section-title" style={{ fontSize: 16 }}>
            招式图鉴（Champions 实机合法）
          </h1>
          <span className="section-sub mono">
            {filteredMoves.length} / {allMoves.length}
          </span>
        </div>

        <div className="search-input-row" style={{ marginBottom: 10 }}>
          <span className="search-icon" aria-hidden="true">
            ⌕
          </span>
          <input
            id="move-tab-search"
            type="text"
            className="search-input"
            value={query}
            placeholder="搜招式中文 / 拼音 / 英文（如 顺风、sf、击掌）"
            onChange={(e) => setQuery(e.target.value)}
          />
          {query && (
            <button
              type="button"
              className="search-clear"
              aria-label="清空招式搜索"
              onClick={() => setQuery('')}
            >
              ×
            </button>
          )}
        </div>

        <div className="filter-pills-row">
          {(
            [
              ['ALL', '全部'],
              ['priority', '先制'],
              ['speed', '控速'],
              ['protect', '防护'],
              ['mod', 'Champions改威力'],
              ['P', '物理'],
              ['S', '特殊'],
              ['St', '变化'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={`cat-tab ${filterKey === key ? 'active' : ''}`}
              onClick={() => setFilterKey(key)}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="move-list-scroll" role="listbox" aria-label="招式列表">
          {filteredMoves.length === 0 ? (
            <div className="empty-state-box">未找到匹配的 Champions 合法招式</div>
          ) : (
            filteredMoves.map(({ id, mv }) => (
              <button
                key={id}
                type="button"
                className={`move-list-row ${id === activeId ? 'active' : ''}`}
                onClick={() => onSelectMoveId(id)}
              >
                <div className="move-list-row-left">
                  <span className={`type-badge sm type-${mv.t}`}>{mv.tZh}</span>
                  <MoveCategoryIcon cat={mv.cat} size="sm" />
                  <span className="move-list-zh">{mv.zh}</span>
                  <span className="move-list-en">{mv.en}</span>
                </div>
                <div className="move-list-row-right mono">
                  {mv.mod && <span className="move-chip-badge mod">改</span>}
                  <span>{mv.bp > 0 ? mv.bp : '—'}</span>
                  <span className="val-dim">{mv.pp}PP</span>
                </div>
              </button>
            ))
          )}
        </div>
      </section>

      {/* RIGHT: Move Detail Card + All Learners */}
      <div className="col-stack">
        {activeMove && (
          <section className="card" aria-label="招式详细信息">
            <div className="move-modal-header">
              <div className="move-modal-title-wrap">
                <div className="move-modal-title-row">
                  <span className={`type-badge type-${activeMove.t}`}>{activeMove.tZh}</span>
                  <h2 className="move-modal-title">{activeMove.zh}</h2>
                  <MoveCategoryIcon cat={activeMove.cat} showLabel size="md" />
                  {activeMove.spread && <span className="move-chip-badge aoe">双打 AOE</span>}
                  {activeMove.mod && (
                    <span className="move-chip-badge mod">
                      Champions 威力改动（原 {activeMove.origBp}）
                    </span>
                  )}
                </div>
                <span className="move-modal-en">{activeMove.en}</span>
              </div>
              <a
                className="wiki-link-btn"
                href={`https://wiki.52poke.com/wiki/${encodeURIComponent(activeMove.zh)}（招式）`}
                target="_blank"
                rel="noopener noreferrer"
              >
                百科 ↗
              </a>
            </div>

            <div className="move-stat-grid" style={{ marginTop: 14 }}>
              <div className="move-stat-box">
                <span className="move-stat-box-label">威力</span>
                <span className="move-stat-box-val mono">
                  {activeMove.bp > 0 ? activeMove.bp : '—'}
                </span>
              </div>
              <div className="move-stat-box">
                <span className="move-stat-box-label">命中</span>
                <span className="move-stat-box-val mono">
                  {activeMove.acc === null ? '必中' : `${activeMove.acc}%`}
                </span>
              </div>
              <div className="move-stat-box">
                <span className="move-stat-box-label">实机 PP</span>
                <span className="move-stat-box-val mono">{activeMove.pp}</span>
              </div>
              <div className="move-stat-box">
                <span className="move-stat-box-label">先制度</span>
                <span className="move-stat-box-val mono">
                  {activeMove.pri > 0 ? `+${activeMove.pri}` : activeMove.pri}
                </span>
              </div>
            </div>

            <div className="move-detail-desc-zh" style={{ marginTop: 12 }}>
              {activeMove.descZh || '暂无中文描述'}
            </div>

            {activeMove.desc && (
              <div className="move-detail-desc-en" style={{ marginTop: 8 }}>
                <strong>Showdown 精确机制：</strong>
                {activeMove.desc}
              </div>
            )}
          </section>
        )}

        <section className="card" aria-label="可学会该招式的宝可梦列表">
          <div className="section-header" style={{ flexWrap: 'wrap' }}>
            <div>
              <h2 className="section-title">
                可学会「{activeMove?.zh}」的宝可梦（{learners.length} 个形态）
              </h2>
              <span className="section-sub">点击任意宝可梦直接跳回速查面板</span>
            </div>
            <div className="learners-toolbar">
              <div className="cat-tabs">
                {(
                  [
                    ['spe', '按速度'],
                    ['bst', '按总和'],
                    ['num', '按图鉴'],
                  ] as const
                ).map(([k, label]) => (
                  <button
                    key={k}
                    type="button"
                    className={`cat-tab ${learnerSort === k ? 'active' : ''}`}
                    onClick={() => setLearnerSort(k)}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <button
                type="button"
                className={`cat-tab ${showMegaLearners ? 'active' : ''}`}
                onClick={() => setShowMegaLearners((v) => !v)}
              >
                {showMegaLearners ? '含Mega' : '仅基础'}
              </button>
            </div>
          </div>

          {learners.length === 0 ? (
            <div className="empty-state-box">当前 Champions 合法图鉴中暂无可学会该招式的宝可梦</div>
          ) : (
            <div className="learners-grid">
              {learners.map((sp) => (
                <button
                  key={sp.id}
                  type="button"
                  className="learner-card"
                  onClick={() => onJumpToSpecies(sp.id)}
                >
                  <img
                    className="learner-thumb"
                    src={getHomeSpriteUrl(sp)}
                    alt={sp.zh}
                    loading="lazy"
                    onError={handleSpriteError(sp)}
                  />
                  <div className="learner-info">
                    <span className="learner-name">{sp.zh}</span>
                    <div className="learner-meta">
                      {sp.types.map((t, ti) => (
                        <span key={t} className={`type-badge sm type-${t}`}>
                          {sp.typesZh[ti]}
                        </span>
                      ))}
                      <span className="learner-spe mono">速 {sp.bs[5]}</span>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </section>
      </div>
    </main>
  )
}
