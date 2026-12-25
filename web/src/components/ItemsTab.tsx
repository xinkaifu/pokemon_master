import { useMemo, useState, type SyntheticEvent } from 'react'
import type { ItemEntry, SpeciesEntry } from '../types'
import {
  getFallbackSpriteUrl,
  getHomeSpriteUrl,
  getItemSpritePosition,
} from '../utils/championsMath'

interface ItemsTabProps {
  items: ItemEntry[]
  speciesById: Map<string, SpeciesEntry>
  onJumpToSpecies: (speciesId: string) => void
}

type ItemCatFilter = 'ALL' | 'battle' | 'berry' | 'mega'

const CAT_LABELS: Record<ItemEntry['cat'], string> = {
  battle: '对战道具',
  berry: '树果',
  mega: 'Mega 进化石',
}

export function ItemsTab({ items, speciesById, onJumpToSpecies }: ItemsTabProps) {
  const [query, setQuery] = useState('')
  const [catFilter, setCatFilter] = useState<ItemCatFilter>('ALL')

  const counts = useMemo(() => {
    const c = { ALL: items.length, battle: 0, berry: 0, mega: 0 }
    for (const it of items) {
      c[it.cat] += 1
    }
    return c
  }, [items])

  const filteredItems = useMemo(() => {
    const q = query.trim().toLowerCase().replace(/[\s\-_.'’]/g, '')
    return items.filter((it) => {
      if (catFilter !== 'ALL' && it.cat !== catFilter) return false
      if (!q) return true
      return (
        it.zh.toLowerCase().includes(q) ||
        it.en.toLowerCase().includes(q) ||
        it.id.includes(q) ||
        it.q.includes(q) ||
        it.descZh.toLowerCase().includes(q)
      )
    })
  }, [items, catFilter, query])

  const handleSpriteError = (sp: SpeciesEntry) => (e: SyntheticEvent<HTMLImageElement>) => {
    const img = e.currentTarget
    if (img.dataset.fallbackApplied) return
    img.dataset.fallbackApplied = '1'
    img.src = getFallbackSpriteUrl(sp)
  }

  return (
    <main className="items-container">
      <section className="card" aria-label="Champions 可用道具检索">
        <div className="section-header" style={{ flexWrap: 'wrap' }}>
          <div>
            <h1 className="section-title" style={{ fontSize: 16 }}>
              Pokémon Champions 实机可用道具总览
            </h1>
            <span className="section-sub">
              已自动剔除未开放旧世代道具，仅保留实机合法对战道具、树果与 Mega 石
            </span>
          </div>
          <span className="section-sub mono">
            显示 {filteredItems.length} / {items.length}
          </span>
        </div>

        <div className="items-toolbar">
          <div className="search-input-row items-search-box">
            <span className="search-icon" aria-hidden="true">
              ⌕
            </span>
            <input
              id="item-tab-search"
              type="text"
              className="search-input"
              value={query}
              placeholder="搜道具中文 / 拼音 / 英文 / 功效关键词（如 披带、背心、威吓、烈咬）"
              onChange={(e) => setQuery(e.target.value)}
            />
            {query && (
              <button
                type="button"
                className="search-clear"
                aria-label="清空道具搜索"
                onClick={() => setQuery('')}
              >
                ×
              </button>
            )}
          </div>

          <div className="cat-tabs">
            {(
              [
                ['ALL', `全部 (${counts.ALL})`],
                ['battle', `对战道具 (${counts.battle})`],
                ['berry', `树果 (${counts.berry})`],
                ['mega', `Mega石 (${counts.mega})`],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                type="button"
                className={`cat-tab ${catFilter === k ? 'active' : ''}`}
                onClick={() => setCatFilter(k)}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      </section>

      {filteredItems.length === 0 ? (
        <div className="card empty-state-box">未找到匹配的 Champions 可用道具</div>
      ) : (
        <div className="items-grid">
          {filteredItems.map((it) => {
            const linkedMega = it.megaTo ? speciesById.get(it.megaTo) : undefined
            return (
              <article key={it.id} className="item-card">
                <div className="item-card-top">
                  <div className="item-card-identity">
                    <div className="item-icon-box" aria-hidden="true">
                      <span
                        className="item-sprite-icon"
                        style={{ backgroundPosition: getItemSpritePosition(it.sn) }}
                      />
                    </div>
                    <div className="item-card-titles">
                      <h2 className="item-card-zh">{it.zh}</h2>
                      <span className="item-card-en">{it.en}</span>
                    </div>
                  </div>
                  <div className="item-card-badges">
                    <span className={`item-cat-badge ${it.cat}`}>{CAT_LABELS[it.cat]}</span>
                    {it.fling !== null && (
                      <span className="fact-chip mono">投掷 {it.fling}</span>
                    )}
                  </div>
                </div>

                <p className="item-desc-zh">{it.descZh || '暂无中文说明'}</p>
                {it.desc && <p className="item-desc-en">{it.desc}</p>}

                {linkedMega && (
                  <button
                    type="button"
                    className="item-mega-link"
                    onClick={() => onJumpToSpecies(linkedMega.id)}
                  >
                    <img
                      className="item-mega-thumb"
                      src={getHomeSpriteUrl(linkedMega)}
                      alt={linkedMega.zh}
                      loading="lazy"
                      onError={handleSpriteError(linkedMega)}
                    />
                    <span>
                      查看 <strong>{linkedMega.zh}</strong> 面板 →
                    </span>
                  </button>
                )}
              </article>
            )
          })}
        </div>
      )}
    </main>
  )
}
