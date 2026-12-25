import { useEffect, useMemo, useRef, useState, type SyntheticEvent } from 'react'
import { ItemsTab } from './components/ItemsTab'
import { MoveCategoryIcon } from './components/MoveCategoryIcon'
import { MovesTab } from './components/MovesTab'
import rawBundle from './data/champions_dex.json'
import type { ChampionsDexBundle, MoveEntry, NatureEntry, SpeciesEntry, StatKey } from './types'
import {
  MAX_SP_PER_STAT,
  MAX_TOTAL_SP,
  QUICK_PICK_IDS,
  SPEED_MODIFIERS,
  STAT_KEYS,
  STAT_LABELS_ZH,
  calcStatLv50,
  getFallbackSpriteUrl,
  getHomeSpriteUrl,
  getItemSpritePosition,
  searchSpecies,
  weightMovePower,
  type SpeedModKey,
} from './utils/championsMath'

const DEX = rawBundle as unknown as ChampionsDexBundle
const SPECIES_BY_ID = new Map<string, SpeciesEntry>(DEX.species.map((s) => [s.id, s]))
const NATURE_BY_KEY = new Map<string, NatureEntry>(DEX.natures.map((n) => [n.key, n]))

const NEG_NATURE_FOR: Record<Exclude<StatKey, 'hp'>, NatureEntry> = {
  atk: NATURE_BY_KEY.get('bold')!,
  def: NATURE_BY_KEY.get('lonely')!,
  spa: NATURE_BY_KEY.get('adamant')!,
  spd: NATURE_BY_KEY.get('naughty')!,
  spe: NATURE_BY_KEY.get('brave')!,
}

const POS_NATURE_FOR: Record<Exclude<StatKey, 'hp'>, NatureEntry> = {
  atk: NATURE_BY_KEY.get('adamant')!,
  def: NATURE_BY_KEY.get('bold')!,
  spa: NATURE_BY_KEY.get('modest')!,
  spd: NATURE_BY_KEY.get('calm')!,
  spe: NATURE_BY_KEY.get('jolly')!,
}

const NEUTRAL_NATURE = NATURE_BY_KEY.get('serious')!

function barColor(base: number): string {
  if (base >= 130) return 'var(--accent-primary)'
  if (base >= 100) return 'var(--accent-jade)'
  if (base >= 75) return 'var(--accent-blue)'
  return 'var(--ink-muted)'
}

function formatNatureLabel(n: NatureEntry): string {
  if (!n.plus || !n.minus) return `${n.zh} (${n.en}) · 无修正`
  return `${n.zh} (${n.en}) · +${STAT_LABELS_ZH[n.plus]} -${STAT_LABELS_ZH[n.minus]}`
}

export default function App() {
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    try {
      return localStorage.getItem('pm_theme') === 'dark' ? 'dark' : 'light'
    } catch {
      return 'light'
    }
  })

  const [activeTab, setActiveTab] = useState<'pokemon' | 'moves' | 'items'>('pokemon')
  const [selectedMoveTabId, setSelectedMoveTabId] = useState<string>('tailwind')
  const [selectedId, setSelectedId] = useState<string>('garchompmegaz')
  const [recentIds, setRecentIds] = useState<string[]>(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('pm_recent') || '[]')
      if (Array.isArray(saved) && saved.length > 0) {
        return saved.filter((id) => typeof id === 'string' && SPECIES_BY_ID.has(id)).slice(0, 8)
      }
    } catch {
      // ignore storage errors
    }
    return [...QUICK_PICK_IDS]
  })

  // Search state
  const [query, setQuery] = useState('')
  const [dropdownOpen, setDropdownOpen] = useState(false)
  const [highlightIdx, setHighlightIdx] = useState(0)
  const searchInputRef = useRef<HTMLInputElement>(null)
  const searchWrapRef = useRef<HTMLDivElement>(null)

  // Speed modifier state
  const [speedMod, setSpeedMod] = useState<SpeedModKey>('normal')

  // Interactive 66-SP Calculator state
  const [natureKey, setNatureKey] = useState<string>('adamant')
  const [spValues, setSpValues] = useState<Record<StatKey, number>>({
    hp: 2,
    atk: 32,
    def: 0,
    spa: 0,
    spd: 0,
    spe: 32,
  })

  // Full movepool & interactive move detail state
  const [showFullMoves, setShowFullMoves] = useState(false)
  const [moveCatFilter, setMoveCatFilter] = useState<'ALL' | 'P' | 'S' | 'St'>('ALL')
  const [moveSearch, setMoveSearch] = useState('')
  const [hoveredMove, setHoveredMove] = useState<{
    id: string
    mv: MoveEntry
    left: number
    top: number
    placeAbove: boolean
  } | null>(null)
  const [selectedMove, setSelectedMove] = useState<{ id: string; mv: MoveEntry } | null>(null)

  const handleSpriteError = (sp: SpeciesEntry) => (e: SyntheticEvent<HTMLImageElement>) => {
    const img = e.currentTarget
    if (img.dataset.fallbackApplied) return
    img.dataset.fallbackApplied = '1'
    img.src = getFallbackSpriteUrl(sp)
  }

  const showMoveTooltip = (id: string, mv: MoveEntry, el: HTMLElement) => {
    const rect = el.getBoundingClientRect()
    const tooltipW = 300
    const left = Math.max(12, Math.min(rect.left, window.innerWidth - tooltipW - 12))
    const placeAbove = rect.top > 175
    const top = placeAbove ? rect.top - 8 : rect.bottom + 8
    setHoveredMove({ id, mv, left, top, placeAbove })
  }

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    try {
      localStorage.setItem('pm_theme', theme)
    } catch {
      // ignore
    }
  }, [theme])

  // Global `/` shortcut to focus search & Escape to close overlays
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (
        e.key === '/' &&
        document.activeElement?.tagName !== 'INPUT' &&
        document.activeElement?.tagName !== 'SELECT'
      ) {
        e.preventDefault()
        searchInputRef.current?.focus()
        searchInputRef.current?.select()
      } else if (e.key === 'Escape') {
        setDropdownOpen(false)
        setSelectedMove(null)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  // Close search dropdown on outside click
  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (searchWrapRef.current && !searchWrapRef.current.contains(e.target as Node)) {
        setDropdownOpen(false)
      }
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  const species = SPECIES_BY_ID.get(selectedId) ?? DEX.species[0]
  const activeNature = NATURE_BY_KEY.get(natureKey) ?? NEUTRAL_NATURE
  const activeSpeedMod = SPEED_MODIFIERS.find((m) => m.key === speedMod) ?? SPEED_MODIFIERS[0]

  const searchResults = useMemo(() => searchSpecies(DEX.species, query, 12), [query])

  const selectSpecies = (id: string) => {
    const sp = SPECIES_BY_ID.get(id)
    if (!sp) return
    setSelectedId(id)
    setQuery('')
    setDropdownOpen(false)
    setHighlightIdx(0)
    setMoveSearch('')
    setMoveCatFilter('ALL')
    setHoveredMove(null)
    setSelectedMove(null)

    // Auto-select sensible default nature for the newly chosen species
    const [, atk, , spa] = sp.bs
    if (spa > atk + 15) {
      setNatureKey('modest')
      setSpValues({ hp: 2, atk: 0, def: 0, spa: 32, spd: 0, spe: 32 })
    } else if (atk >= spa) {
      setNatureKey('adamant')
      setSpValues({ hp: 2, atk: 32, def: 0, spa: 0, spd: 0, spe: 32 })
    }

    setRecentIds((prev) => {
      const next = [id, ...prev.filter((x) => x !== id)].slice(0, 8)
      try {
        localStorage.setItem('pm_recent', JSON.stringify(next))
      } catch {
        // ignore
      }
      return next
    })
  }

  const totalSp = STAT_KEYS.reduce((acc, k) => acc + spValues[k], 0)

  const updateSp = (key: StatKey, nextVal: number) => {
    const otherTotal = totalSp - spValues[key]
    const maxAllowed = Math.min(MAX_SP_PER_STAT, MAX_TOTAL_SP - otherTotal)
    const clamped = Math.max(0, Math.min(maxAllowed, Math.trunc(nextVal)))
    setSpValues((prev) => ({ ...prev, [key]: clamped }))
  }

  const applyPreset = (natKey: string, spread: [number, number, number, number, number, number]) => {
    setNatureKey(natKey)
    setSpValues({
      hp: spread[0],
      atk: spread[1],
      def: spread[2],
      spa: spread[3],
      spd: spread[4],
      spe: spread[5],
    })
  }

  // Categorized high-impact VGC moves
  const moveGroups = useMemo(() => {
    const priority: Array<{ id: string; mv: MoveEntry }> = []
    const speed: Array<{ id: string; mv: MoveEntry }> = []
    const protect: Array<{ id: string; mv: MoveEntry }> = []
    const disrupt: Array<{ id: string; mv: MoveEntry }> = []
    const allList: Array<{ id: string; mv: MoveEntry }> = []

    for (const mid of species.moves) {
      const mv = DEX.moves[mid]
      if (!mv) continue
      allList.push({ id: mid, mv })
      if (mv.tags.includes('priority')) priority.push({ id: mid, mv })
      if (mv.tags.includes('speed')) speed.push({ id: mid, mv })
      if (mv.tags.includes('protect')) protect.push({ id: mid, mv })
      if (mv.tags.includes('disrupt') || mv.tags.includes('pivot')) disrupt.push({ id: mid, mv })
    }

    priority.sort((a, b) => b.mv.pri - a.mv.pri || b.mv.bp - a.mv.bp)
    speed.sort((a, b) => b.mv.bp - a.mv.bp || a.mv.zh.localeCompare(b.mv.zh, 'zh'))
    protect.sort((a, b) => b.mv.pri - a.mv.pri || a.mv.zh.localeCompare(b.mv.zh, 'zh'))
    disrupt.sort((a, b) => a.mv.zh.localeCompare(b.mv.zh, 'zh'))
    allList.sort((a, b) => {
      const catOrd = { P: 0, S: 1, St: 2 }
      return catOrd[a.mv.cat] - catOrd[b.mv.cat] || b.mv.bp - a.mv.bp || a.mv.zh.localeCompare(b.mv.zh, 'zh')
    })

    return { priority, speed, protect, disrupt, allList }
  }, [species])

  const filteredFullMoves = useMemo(() => {
    const q = moveSearch.trim().toLowerCase()
    return moveGroups.allList.filter(({ mv }) => {
      if (moveCatFilter !== 'ALL' && mv.cat !== moveCatFilter) return false
      if (!q) return true
      return (
        mv.zh.toLowerCase().includes(q) ||
        mv.en.toLowerCase().includes(q) ||
        mv.tZh.toLowerCase().includes(q)
      )
    })
  }, [moveGroups.allList, moveCatFilter, moveSearch])

  const weightBp = weightMovePower(species.wt)

  return (
    <div className="app-shell">
      <header className="top-bar">
        <div className="top-bar-inner">
          <div className="brand-row">
            <div className="brand-title">
              <span>Pokémon Champions VGC 实战速查</span>
              <span className="brand-tag">Reg M-D · 66 SP</span>
            </div>
            <div className="top-actions">
              <span className="meta-pill mono">
                静态真值库 · {DEX.meta.speciesCount} 合法形态 · {DEX.meta.showdownCommit.slice(0, 7)}
              </span>
              <button
                id="theme-toggle-btn"
                type="button"
                className="theme-btn"
                onClick={() => setTheme((t) => (t === 'light' ? 'dark' : 'light'))}
              >
                {theme === 'light' ? '深色模式' : '浅色模式'}
              </button>
            </div>
          </div>

          <nav className="main-tabs" role="tablist" aria-label="功能切换">
            <button
              id="tab-pokemon"
              type="button"
              role="tab"
              aria-selected={activeTab === 'pokemon'}
              className={`main-tab-btn ${activeTab === 'pokemon' ? 'active' : ''}`}
              onClick={() => setActiveTab('pokemon')}
            >
              宝可梦速查 <span className="tab-count mono">{DEX.meta.speciesCount}</span>
            </button>
            <button
              id="tab-moves"
              type="button"
              role="tab"
              aria-selected={activeTab === 'moves'}
              className={`main-tab-btn ${activeTab === 'moves' ? 'active' : ''}`}
              onClick={() => setActiveTab('moves')}
            >
              招式图鉴 <span className="tab-count mono">{DEX.meta.movesCount}</span>
            </button>
            <button
              id="tab-items"
              type="button"
              role="tab"
              aria-selected={activeTab === 'items'}
              className={`main-tab-btn ${activeTab === 'items' ? 'active' : ''}`}
              onClick={() => setActiveTab('items')}
            >
              可用道具 <span className="tab-count mono">{DEX.meta.itemsCount}</span>
            </button>
          </nav>

          {activeTab === 'pokemon' && (
            <>
              <div className="search-wrap" ref={searchWrapRef}>
                <div className="search-input-row">
                  <span className="search-icon" aria-hidden="true">
                    ⌕
                  </span>
                  <input
                    ref={searchInputRef}
                    id="pokemon-search-input"
                    type="text"
                    className="search-input"
                    value={query}
                    placeholder="搜中文 / 拼音 / 英文（如 烈咬、lyls、pdjj）"
                    onFocus={() => setDropdownOpen(true)}
                    onChange={(e) => {
                      setQuery(e.target.value)
                      setDropdownOpen(true)
                      setHighlightIdx(0)
                    }}
                    onKeyDown={(e) => {
                      if (!dropdownOpen || searchResults.length === 0) return
                      if (e.key === 'ArrowDown') {
                        e.preventDefault()
                        setHighlightIdx((i) => Math.min(i + 1, searchResults.length - 1))
                      } else if (e.key === 'ArrowUp') {
                        e.preventDefault()
                        setHighlightIdx((i) => Math.max(i - 1, 0))
                      } else if (e.key === 'Enter') {
                        e.preventDefault()
                        const target = searchResults[highlightIdx] ?? searchResults[0]
                        if (target) selectSpecies(target.id)
                      }
                    }}
                  />
                  {query ? (
                    <button
                      type="button"
                      className="search-clear"
                      aria-label="清空搜索"
                      onClick={() => {
                        setQuery('')
                        searchInputRef.current?.focus()
                      }}
                    >
                      ×
                    </button>
                  ) : (
                    <span className="search-kbd">/</span>
                  )}
                </div>

                {dropdownOpen && query.trim().length > 0 && (
                  <div className="search-dropdown" role="listbox" aria-label="宝可梦搜索结果">
                    {searchResults.length === 0 ? (
                      <div className="search-item">
                        <span className="empty-note">未找到当前 Champions 合法宝可梦“{query}”</span>
                      </div>
                    ) : (
                      searchResults.map((item, idx) => (
                        <button
                          key={item.id}
                          type="button"
                          className={`search-item ${idx === highlightIdx ? 'active' : ''}`}
                          onMouseEnter={() => setHighlightIdx(idx)}
                          onClick={() => selectSpecies(item.id)}
                        >
                          <div className="search-item-main">
                            <img
                              className="search-thumb"
                              src={getHomeSpriteUrl(item)}
                              alt={item.zh}
                              loading="lazy"
                              onError={handleSpriteError(item)}
                            />
                            <span className="search-item-zh">{item.zh}</span>
                            <span className="search-item-en">{item.en}</span>
                          </div>
                          <div className="search-item-right">
                            {item.types.map((t, ti) => (
                              <span key={t} className={`type-badge sm type-${t}`}>
                                {item.typesZh[ti]}
                              </span>
                            ))}
                            <span className="search-spe mono">速 {item.bs[5]}</span>
                          </div>
                        </button>
                      ))
                    )}
                  </div>
                )}
              </div>

              <div className="quick-strip" aria-label="快捷切换">
                <span className="quick-label">速切</span>
                {recentIds.map((id) => {
                  const item = SPECIES_BY_ID.get(id)
                  if (!item) return null
                  return (
                    <button
                      key={id}
                      type="button"
                      className={`quick-chip ${id === species.id ? 'current' : ''}`}
                      onClick={() => selectSpecies(id)}
                    >
                      {item.zh}
                    </button>
                  )
                })}
              </div>
            </>
          )}
        </div>
      </header>

      {activeTab === 'moves' && (
        <MovesTab
          moves={DEX.moves}
          speciesList={DEX.species}
          selectedMoveId={selectedMoveTabId}
          onSelectMoveId={setSelectedMoveTabId}
          onJumpToSpecies={(sid) => {
            selectSpecies(sid)
            setActiveTab('pokemon')
            window.scrollTo({ top: 0, behavior: 'smooth' })
          }}
        />
      )}

      {activeTab === 'items' && (
        <ItemsTab
          items={DEX.items}
          speciesById={SPECIES_BY_ID}
          onJumpToSpecies={(sid) => {
            selectSpecies(sid)
            setActiveTab('pokemon')
            window.scrollTo({ top: 0, behavior: 'smooth' })
          }}
        />
      )}

      {activeTab === 'pokemon' && (
      <main className="main-container">
        {/* LEFT COLUMN: Dossier + Lv.50 Multi-Nature Matrix + 66-SP Calculator */}
        <div className="col-stack">
          <section className="card" aria-label="宝可梦基础档案">
            <div className="dossier-top">
              <div className="dossier-identity">
                <div className="species-artwork-box">
                  <img
                    key={species.id}
                    className="species-artwork-img"
                    src={getHomeSpriteUrl(species)}
                    alt={`${species.zh} (${species.en})`}
                    onError={handleSpriteError(species)}
                  />
                </div>
                <div className="dossier-title-col">
                  <div className="species-heading">
                    <span className="dex-num mono">#{String(species.num).padStart(4, '0')}</span>
                    <h1 className="species-name-zh">{species.zh}</h1>
                    <span className="species-name-en">{species.en}</span>
                  </div>
                  {species.reqItem && (
                    <div>
                      <span className="mega-item-badge">
                        <span
                          className="item-sprite-icon sm"
                          style={{ backgroundPosition: getItemSpritePosition(species.reqItem.sn) }}
                          aria-hidden="true"
                        />
                        Mega石 · {species.reqItem.zh}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            </div>

            {species.rel.length > 1 && (
              <div className="form-switcher" role="group" aria-label="关联形态一键切换">
                {species.rel.map((rid) => {
                  const rSp = SPECIES_BY_ID.get(rid)
                  if (!rSp) return null
                  return (
                    <button
                      key={rid}
                      type="button"
                      className={`form-pill ${rid === species.id ? 'active' : ''}`}
                      onClick={() => selectSpecies(rid)}
                    >
                      {rSp.zh}
                    </button>
                  )
                })}
              </div>
            )}

            <div className="meta-facts-row">
              {species.types.map((t, idx) => (
                <span key={t} className={`type-badge type-${t}`}>
                  {species.typesZh[idx]}
                </span>
              ))}
              <span className="fact-chip">
                种族值总和 <strong className="mono">{species.bst}</strong>
              </span>
              <span className="fact-chip">
                体重 <strong className="mono">{species.wt}kg</strong> · 踢倒/打草结{' '}
                <strong className="mono">{weightBp}</strong>
              </span>
            </div>

            <div className="abilities-list">
              {species.abils.map((ab) => (
                <div key={`${ab.slot}-${ab.id}`} className="ability-row">
                  <span className={`ability-slot ${ab.slot === 'H' ? 'hidden' : ''}`}>
                    {ab.slot === 'H' ? '梦特' : ab.slot === '0' ? '特性1' : '特性2'}
                  </span>
                  <span className="ability-name">{ab.zh}</span>
                  <span className="ability-en">{ab.en}</span>
                  {ab.descZh && <span className="ability-desc">{ab.descZh}</span>}
                  {ab.desc && <span className="ability-desc-en">{ab.desc}</span>}
                </div>
              ))}
            </div>

            <div className="weak-grid" aria-label="防御端属性抗性">
              {species.weak.x4.length > 0 && (
                <div className="weak-row">
                  <span className="weak-label x4 mono">4× 极弱</span>
                  <div className="weak-badges">
                    {species.weak.x4.map((t) => (
                      <span key={t} className={`type-badge sm type-${t}`}>
                        {DEX.typeZh[t] ?? t}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              {species.weak.x2.length > 0 && (
                <div className="weak-row">
                  <span className="weak-label x2 mono">2× 弱点</span>
                  <div className="weak-badges">
                    {species.weak.x2.map((t) => (
                      <span key={t} className={`type-badge sm type-${t}`}>
                        {DEX.typeZh[t] ?? t}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              {(species.weak.x05.length > 0 || species.weak.x025.length > 0) && (
                <div className="weak-row">
                  <span className="weak-label x05 mono">½ / ¼ 抗</span>
                  <div className="weak-badges">
                    {species.weak.x025.map((t) => (
                      <span key={`q-${t}`} className={`type-badge sm type-${t}`}>
                        {DEX.typeZh[t] ?? t} ¼
                      </span>
                    ))}
                    {species.weak.x05.map((t) => (
                      <span key={t} className={`type-badge sm type-${t}`}>
                        {DEX.typeZh[t] ?? t}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              {species.weak.x0.length > 0 && (
                <div className="weak-row">
                  <span className="weak-label x0 mono">0× 免疫</span>
                  <div className="weak-badges">
                    {species.weak.x0.map((t) => (
                      <span key={t} className={`type-badge sm type-${t}`}>
                        {DEX.typeZh[t] ?? t}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </section>

          {/* Lv.50 Multi-Nature Common Stat Matrix */}
          <section className="card" aria-label="Lv.50 多性格常见数值矩阵">
            <div className="section-header">
              <h2 className="section-title">Lv.50 多性格常见面板速查</h2>
              <span className="section-sub">固定 31 个体 · 66 SP 规则</span>
            </div>

            <div className="matrix-table-wrap">
              <table className="matrix-table">
                <thead>
                  <tr>
                    <th>能力</th>
                    <th style={{ textAlign: 'left' }}>种族值</th>
                    <th>-性格 0SP</th>
                    <th>中性 0SP</th>
                    <th>中性 32SP</th>
                    <th>+性格 32SP</th>
                  </tr>
                </thead>
                <tbody>
                  {STAT_KEYS.map((k, idx) => {
                    const base = species.bs[idx]
                    const isHp = k === 'hp'
                    const isSpe = k === 'spe'
                    const rawNeg0 = isHp ? null : calcStatLv50(k, base, 0, NEG_NATURE_FOR[k], species.id)
                    const rawNeu0 = calcStatLv50(k, base, 0, NEUTRAL_NATURE, species.id)
                    const rawNeu32 = calcStatLv50(k, base, 32, NEUTRAL_NATURE, species.id)
                    const rawPos32 = isHp ? null : calcStatLv50(k, base, 32, POS_NATURE_FOR[k], species.id)

                    const vNeg0 = isSpe && rawNeg0 !== null ? activeSpeedMod.apply(rawNeg0) : rawNeg0
                    const vNeu0 = isSpe ? activeSpeedMod.apply(rawNeu0) : rawNeu0
                    const vNeu32 = isSpe ? activeSpeedMod.apply(rawNeu32) : rawNeu32
                    const vPos32 = isSpe && rawPos32 !== null ? activeSpeedMod.apply(rawPos32) : rawPos32

                    return (
                      <tr key={k} className={isSpe ? 'speed-row' : undefined}>
                        <td className="stat-cell-name">
                          {STAT_LABELS_ZH[k]}
                          {isSpe && speedMod !== 'normal' ? ` (${activeSpeedMod.shortLabel})` : ''}
                        </td>
                        <td className="base-bar-cell">
                          <div className="base-bar-wrap">
                            <span className="base-val mono">{base}</span>
                            <div className="bar-track">
                              <div
                                className="bar-fill"
                                style={{
                                  width: `${Math.min(100, Math.round((base / 180) * 100))}%`,
                                  backgroundColor: barColor(base),
                                }}
                              />
                            </div>
                          </div>
                        </td>
                        <td className="num val-dim">{vNeg0 ?? '—'}</td>
                        <td className="num val-neutral">{vNeu0}</td>
                        <td className="num val-neutral">{vNeu32}</td>
                        <td className="num val-strong">{vPos32 ?? '—'}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>

            <div className="speed-mod-bar">
              <div className="speed-mod-header">
                <span>速度状态实时换算（点击即改上方速度行）</span>
                {speedMod !== 'normal' && (
                  <span className="speed-mod-active-note">
                    当前生效：{activeSpeedMod.label} {activeSpeedMod.shortLabel}
                  </span>
                )}
              </div>
              <div className="speed-mod-pills" role="group" aria-label="速度倍率切换">
                {SPEED_MODIFIERS.map((m) => (
                  <button
                    key={m.key}
                    id={`speed-mod-${m.key}`}
                    type="button"
                    className={`mod-pill ${speedMod === m.key ? 'active' : ''}`}
                    onClick={() => setSpeedMod(m.key)}
                  >
                    {m.label} <span>{m.shortLabel}</span>
                  </button>
                ))}
              </div>
            </div>
          </section>

          {/* Interactive 66-SP Nature Calculator */}
          <section className="card" aria-label="66-SP 性格与能力点精算器">
            <div className="section-header">
              <h2 className="section-title">66 SP 性格配点精算器</h2>
              <span className={`sp-budget mono ${totalSp === MAX_TOTAL_SP ? 'full' : ''}`}>
                已用 {totalSp} / {MAX_TOTAL_SP} SP
              </span>
            </div>

            <div className="calc-controls-top">
              <select
                id="nature-select"
                aria-label="选择性格"
                className="nature-select"
                value={natureKey}
                onChange={(e) => setNatureKey(e.target.value)}
              >
                {DEX.natures.map((n) => (
                  <option key={n.key} value={n.key}>
                    {formatNatureLabel(n)}
                  </option>
                ))}
              </select>
            </div>

            <div className="preset-row">
              <button
                type="button"
                className="preset-btn"
                onClick={() => applyPreset('adamant', [32, 32, 0, 0, 2, 0])}
              >
                固执满血极攻
              </button>
              <button
                type="button"
                className="preset-btn"
                onClick={() => applyPreset('jolly', [2, 32, 0, 0, 0, 32])}
              >
                爽朗极速满攻
              </button>
              <button
                type="button"
                className="preset-btn"
                onClick={() => applyPreset('modest', [32, 0, 0, 32, 2, 0])}
              >
                内敛满血极特攻
              </button>
              <button
                type="button"
                className="preset-btn"
                onClick={() => applyPreset('timid', [2, 0, 0, 32, 0, 32])}
              >
                胆小极速满特攻
              </button>
              <button
                type="button"
                className="preset-btn"
                onClick={() => setSpValues({ hp: 0, atk: 0, def: 0, spa: 0, spd: 0, spe: 0 })}
              >
                归零
              </button>
            </div>

            <div className="sp-rows">
              {STAT_KEYS.map((k, idx) => {
                const isPlus = activeNature.plus === k && activeNature.minus !== k
                const isMinus = activeNature.minus === k && activeNature.plus !== k
                const rawVal = calcStatLv50(k, species.bs[idx], spValues[k], activeNature, species.id)
                const displayVal = k === 'spe' ? activeSpeedMod.apply(rawVal) : rawVal
                const maxAvail = Math.min(MAX_SP_PER_STAT, MAX_TOTAL_SP - (totalSp - spValues[k]))
                return (
                  <div key={k} className="sp-row">
                    <div
                      className={`sp-stat-label ${isPlus ? 'plus' : isMinus ? 'minus' : ''}`}
                    >
                      <span>{STAT_LABELS_ZH[k]}</span>
                      {isPlus && <span>▲</span>}
                      {isMinus && <span>▼</span>}
                    </div>
                    <input
                      type="range"
                      min={0}
                      max={MAX_SP_PER_STAT}
                      value={spValues[k]}
                      aria-label={`${STAT_LABELS_ZH[k]} 能力点`}
                      className="sp-slider"
                      onChange={(e) => updateSp(k, Number(e.target.value))}
                    />
                    <div className="sp-steppers">
                      <button
                        type="button"
                        className="step-btn"
                        disabled={spValues[k] <= 0}
                        onClick={() => updateSp(k, spValues[k] - 1)}
                      >
                        -
                      </button>
                      <span className="sp-num-box mono">{spValues[k]}</span>
                      <button
                        type="button"
                        className="step-btn"
                        disabled={spValues[k] >= maxAvail}
                        onClick={() => updateSp(k, spValues[k] + 1)}
                      >
                        +
                      </button>
                    </div>
                    <div className="sp-final-stat mono">{displayVal}</div>
                  </div>
                )
              })}
            </div>
          </section>
        </div>

        {/* RIGHT COLUMN: Curated High-Impact VGC Moves (先制 / 控速 / 防护 / 干扰) + Full Movepool */}
        <div className="col-stack">
          <section className="card" aria-label="VGC 实战高危招式速查">
            <div className="section-header">
              <h2 className="section-title">实战高危招式快筛（悬停预览 · 点击看详情）</h2>
              <span className="section-sub">共 {moveGroups.allList.length} 合法招式</span>
            </div>

            <div className="tactical-groups">
              {/* 1. Priority */}
              <div className="tactical-group">
                <div className="tactical-group-head">
                  <span className="tactical-group-title">
                    <span className="dot priority" />
                    先制招式
                  </span>
                  <span className="tactical-count mono">{moveGroups.priority.length}</span>
                </div>
                {moveGroups.priority.length === 0 ? (
                  <span className="empty-note">无先制攻击或击掌奇袭/帮助</span>
                ) : (
                  <div className="move-chips">
                    {moveGroups.priority.map(({ id, mv }) => (
                      <button
                        key={id}
                        type="button"
                        className="move-chip"
                        onMouseEnter={(e) => showMoveTooltip(id, mv, e.currentTarget)}
                        onMouseLeave={() => setHoveredMove(null)}
                        onFocus={(e) => showMoveTooltip(id, mv, e.currentTarget)}
                        onBlur={() => setHoveredMove(null)}
                        onClick={() => {
                          setHoveredMove(null)
                          setSelectedMove({ id, mv })
                        }}
                      >
                        <span className={`type-badge sm type-${mv.t}`}>{mv.tZh}</span>
                        <MoveCategoryIcon cat={mv.cat} size="sm" />
                        <span className="move-chip-name">{mv.zh}</span>
                        {mv.pri > 0 && (
                          <span className="move-chip-badge pri mono">+{mv.pri}</span>
                        )}
                        {mv.bp > 0 && <span className="move-chip-meta mono">{mv.bp}</span>}
                        {mv.mod && <span className="move-chip-badge mod">改</span>}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {/* 2. Speed Control */}
              <div className="tactical-group">
                <div className="tactical-group-head">
                  <span className="tactical-group-title">
                    <span className="dot speed" />
                    控速与提速手段
                  </span>
                  <span className="tactical-count mono">{moveGroups.speed.length}</span>
                </div>
                {moveGroups.speed.length === 0 ? (
                  <span className="empty-note">无顺风 / 空间 / 降速 / 提速招式</span>
                ) : (
                  <div className="move-chips">
                    {moveGroups.speed.map(({ id, mv }) => (
                      <button
                        key={id}
                        type="button"
                        className="move-chip"
                        onMouseEnter={(e) => showMoveTooltip(id, mv, e.currentTarget)}
                        onMouseLeave={() => setHoveredMove(null)}
                        onFocus={(e) => showMoveTooltip(id, mv, e.currentTarget)}
                        onBlur={() => setHoveredMove(null)}
                        onClick={() => {
                          setHoveredMove(null)
                          setSelectedMove({ id, mv })
                        }}
                      >
                        <span className={`type-badge sm type-${mv.t}`}>{mv.tZh}</span>
                        <MoveCategoryIcon cat={mv.cat} size="sm" />
                        <span className="move-chip-name">{mv.zh}</span>
                        {mv.spread && <span className="move-chip-badge aoe">AOE</span>}
                        <span className="move-chip-meta mono">{mv.pp}PP</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {/* 3. Protect / Guard */}
              <div className="tactical-group">
                <div className="tactical-group-head">
                  <span className="tactical-group-title">
                    <span className="dot protect" />
                    防护 / 广防 / 替身
                  </span>
                  <span className="tactical-count mono">{moveGroups.protect.length}</span>
                </div>
                {moveGroups.protect.length === 0 ? (
                  <span className="empty-note">无守住类招式</span>
                ) : (
                  <div className="move-chips">
                    {moveGroups.protect.map(({ id, mv }) => (
                      <button
                        key={id}
                        type="button"
                        className="move-chip"
                        onMouseEnter={(e) => showMoveTooltip(id, mv, e.currentTarget)}
                        onMouseLeave={() => setHoveredMove(null)}
                        onFocus={(e) => showMoveTooltip(id, mv, e.currentTarget)}
                        onBlur={() => setHoveredMove(null)}
                        onClick={() => {
                          setHoveredMove(null)
                          setSelectedMove({ id, mv })
                        }}
                      >
                        <MoveCategoryIcon cat={mv.cat} size="sm" />
                        <span className="move-chip-name">{mv.zh}</span>
                        <span className="move-chip-meta mono">{mv.pp}PP</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>

              {/* 4. Disruption / Support / Pivot */}
              <div className="tactical-group">
                <div className="tactical-group-head">
                  <span className="tactical-group-title">
                    <span className="dot disrupt" />
                    干扰 / 辅助 / 轮转
                  </span>
                  <span className="tactical-count mono">{moveGroups.disrupt.length}</span>
                </div>
                {moveGroups.disrupt.length === 0 ? (
                  <span className="empty-note">无常见干扰或辅助招式</span>
                ) : (
                  <div className="move-chips">
                    {moveGroups.disrupt.map(({ id, mv }) => (
                      <button
                        key={id}
                        type="button"
                        className="move-chip"
                        onMouseEnter={(e) => showMoveTooltip(id, mv, e.currentTarget)}
                        onMouseLeave={() => setHoveredMove(null)}
                        onFocus={(e) => showMoveTooltip(id, mv, e.currentTarget)}
                        onBlur={() => setHoveredMove(null)}
                        onClick={() => {
                          setHoveredMove(null)
                          setSelectedMove({ id, mv })
                        }}
                      >
                        <span className={`type-badge sm type-${mv.t}`}>{mv.tZh}</span>
                        <MoveCategoryIcon cat={mv.cat} size="sm" />
                        <span className="move-chip-name">{mv.zh}</span>
                        {mv.spread && <span className="move-chip-badge aoe">AOE</span>}
                        <span className="move-chip-meta mono">{mv.pp}PP</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <button
              id="toggle-full-moves-btn"
              type="button"
              className="toggle-full-btn"
              onClick={() => setShowFullMoves((v) => !v)}
            >
              {showFullMoves
                ? '收起全部实机招式表 ▲'
                : `展开全部 Champions 实机可学招式 (${moveGroups.allList.length} 个) ▼`}
            </button>
          </section>

          {showFullMoves && (
            <section className="card" aria-label="全部实机招式表">
              <div className="movepool-controls">
                <div className="cat-tabs">
                  {(
                    [
                      ['ALL', '全部'],
                      ['P', '物攻'],
                      ['S', '特攻'],
                      ['St', '变化'],
                    ] as const
                  ).map(([code, label]) => (
                    <button
                      key={code}
                      type="button"
                      className={`cat-tab ${moveCatFilter === code ? 'active' : ''}`}
                      onClick={() => setMoveCatFilter(code)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
                <input
                  type="text"
                  className="move-filter-input"
                  placeholder="筛招式/属性..."
                  value={moveSearch}
                  onChange={(e) => setMoveSearch(e.target.value)}
                />
              </div>

              <div className="moves-table-wrap">
                <table className="moves-table">
                  <thead>
                    <tr>
                      <th>招式（点击看说明）</th>
                      <th>属性</th>
                      <th>分类</th>
                      <th className="r">威力</th>
                      <th className="r">命中</th>
                      <th className="r">实机PP</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredFullMoves.map(({ id, mv }) => (
                      <tr
                        key={id}
                        className="move-row-clickable"
                        onMouseEnter={(e) => showMoveTooltip(id, mv, e.currentTarget)}
                        onMouseLeave={() => setHoveredMove(null)}
                        onClick={() => {
                          setHoveredMove(null)
                          setSelectedMove({ id, mv })
                        }}
                      >
                        <td>
                          <strong>{mv.zh}</strong>
                          {mv.spread && (
                            <span className="move-chip-badge aoe" style={{ marginLeft: 5 }}>
                              AOE
                            </span>
                          )}
                          {mv.pri !== 0 && (
                            <span className="move-chip-badge pri mono" style={{ marginLeft: 5 }}>
                              {mv.pri > 0 ? `+${mv.pri}` : mv.pri}
                            </span>
                          )}
                          <span className="move-en-sub">{mv.en}</span>
                        </td>
                        <td>
                          <span className={`type-badge sm type-${mv.t}`}>{mv.tZh}</span>
                        </td>
                        <td>
                          <MoveCategoryIcon cat={mv.cat} size="sm" />
                        </td>
                        <td className="r mono">
                          {mv.bp > 0 ? (
                            <>
                              <strong>{mv.bp}</strong>
                              {mv.mod && (
                                <span className="move-chip-badge mod" style={{ marginLeft: 4 }}>
                                  原{mv.origBp}
                                </span>
                              )}
                            </>
                          ) : (
                            '—'
                          )}
                        </td>
                        <td className="r mono">{mv.acc === null ? '必中' : `${mv.acc}%`}</td>
                        <td className="r mono">{mv.pp}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>
      </main>
      )}

      {hoveredMove && !selectedMove && activeTab === 'pokemon' && (
        <div
          className="floating-move-tooltip"
          role="tooltip"
          style={{
            left: hoveredMove.left,
            top: hoveredMove.top,
            transform: hoveredMove.placeAbove ? 'translateY(-100%)' : 'none',
          }}
        >
          <div className="floating-move-top">
            <span className={`type-badge sm type-${hoveredMove.mv.t}`}>
              {hoveredMove.mv.tZh}
            </span>
            <MoveCategoryIcon cat={hoveredMove.mv.cat} size="sm" />
            <strong>{hoveredMove.mv.zh}</strong>
            <span className="move-chip-meta">{hoveredMove.mv.en}</span>
          </div>
          <div className="floating-move-stats mono">
            威力 {hoveredMove.mv.bp > 0 ? hoveredMove.mv.bp : '—'}
            {' · '}命中 {hoveredMove.mv.acc === null ? '必中' : `${hoveredMove.mv.acc}%`}
            {' · '}
            {hoveredMove.mv.pp}PP
            {hoveredMove.mv.pri !== 0
              ? ` · 先制 ${hoveredMove.mv.pri > 0 ? `+${hoveredMove.mv.pri}` : hoveredMove.mv.pri}`
              : ''}
          </div>
          <div className="floating-move-desc">
            {hoveredMove.mv.descZh || hoveredMove.mv.desc}
          </div>
          <div className="floating-move-hint">点击查看完整精确机制与百科 ↗</div>
        </div>
      )}

      {selectedMove && (
        <div
          className="move-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label={`${selectedMove.mv.zh} 招式详情`}
          onClick={() => setSelectedMove(null)}
        >
          <div className="move-modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="move-modal-header">
              <div className="move-modal-title-wrap">
                <div className="move-modal-title-row">
                  <span className={`type-badge type-${selectedMove.mv.t}`}>
                    {selectedMove.mv.tZh}
                  </span>
                  <h3 className="move-modal-title">{selectedMove.mv.zh}</h3>
                  <MoveCategoryIcon cat={selectedMove.mv.cat} showLabel size="md" />
                  {selectedMove.mv.spread && <span className="move-chip-badge aoe">双打 AOE</span>}
                  {selectedMove.mv.mod && (
                    <span className="move-chip-badge mod">
                      Champions 威力改动（原 {selectedMove.mv.origBp}）
                    </span>
                  )}
                </div>
                <span className="move-modal-en">{selectedMove.mv.en}</span>
              </div>
              <button
                type="button"
                className="move-modal-close"
                aria-label="关闭招式详情"
                onClick={() => setSelectedMove(null)}
              >
                ×
              </button>
            </div>

            <div className="move-stat-grid">
              <div className="move-stat-box">
                <span className="move-stat-box-label">威力</span>
                <span className="move-stat-box-val mono">
                  {selectedMove.mv.bp > 0 ? selectedMove.mv.bp : '—'}
                </span>
              </div>
              <div className="move-stat-box">
                <span className="move-stat-box-label">命中</span>
                <span className="move-stat-box-val mono">
                  {selectedMove.mv.acc === null ? '必中' : `${selectedMove.mv.acc}%`}
                </span>
              </div>
              <div className="move-stat-box">
                <span className="move-stat-box-label">实机 PP</span>
                <span className="move-stat-box-val mono">{selectedMove.mv.pp}</span>
              </div>
              <div className="move-stat-box">
                <span className="move-stat-box-label">先制度</span>
                <span className="move-stat-box-val mono">
                  {selectedMove.mv.pri > 0 ? `+${selectedMove.mv.pri}` : selectedMove.mv.pri}
                </span>
              </div>
            </div>

            <div className="move-detail-desc-zh">
              {selectedMove.mv.descZh || '暂无中文描述'}
            </div>

            {selectedMove.mv.desc && (
              <div className="move-detail-desc-en">
                <strong>Showdown 精确机制：</strong>
                {selectedMove.mv.desc}
              </div>
            )}

            <div className="move-modal-footer">
              <div className="move-modal-footer-links">
                <button
                  type="button"
                  className="wiki-link-btn"
                  style={{ border: 'none', cursor: 'pointer' }}
                  onClick={() => {
                    setSelectedMoveTabId(selectedMove.id)
                    setSelectedMove(null)
                    setActiveTab('moves')
                    window.scrollTo({ top: 0, behavior: 'smooth' })
                  }}
                >
                  查哪些宝可梦会此招 →
                </button>
                <a
                  className="wiki-link-btn"
                  href={`https://wiki.52poke.com/wiki/${encodeURIComponent(selectedMove.mv.zh)}（招式）`}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  百科 ↗
                </a>
              </div>
              <button
                type="button"
                className="theme-btn"
                onClick={() => setSelectedMove(null)}
              >
                关闭
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
