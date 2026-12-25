export type StatKey = 'hp' | 'atk' | 'def' | 'spa' | 'spd' | 'spe'

export interface AbilityItem {
  slot: '0' | '1' | 'H'
  id: string
  zh: string
  en: string
  descZh: string
  desc: string
}

export interface ReqItem {
  id: string
  zh: string
  en: string
  sn: number
}

export interface WeakBuckets {
  x4: string[]
  x2: string[]
  x05: string[]
  x025: string[]
  x0: string[]
}

export interface SpeciesEntry {
  id: string
  num: number
  zh: string
  en: string
  baseId: string
  forme: string | null
  isMega: boolean
  reqItem: ReqItem | null
  types: string[]
  typesZh: string[]
  /** [hp, atk, def, spa, spd, spe] */
  bs: [number, number, number, number, number, number]
  bst: number
  wt: number
  abils: AbilityItem[]
  rel: string[]
  weak: WeakBuckets
  moves: string[]
  q: string
}

export interface MoveEntry {
  zh: string
  en: string
  t: string
  tZh: string
  cat: 'P' | 'S' | 'St'
  bp: number
  origBp: number
  mod: boolean
  acc: number | null
  pp: number
  pri: number
  spread: boolean
  tags: string[]
  descZh: string
  desc: string
  q: string
}

export interface ItemEntry {
  id: string
  zh: string
  en: string
  cat: 'battle' | 'berry' | 'mega'
  isMega: boolean
  megaFrom: string | null
  megaTo: string | null
  fling: number | null
  sn: number
  descZh: string
  desc: string
  q: string
}

export interface NatureEntry {
  key: string
  zh: string
  en: string
  plus: StatKey | null
  minus: StatKey | null
}

export interface ChampionsDexBundle {
  meta: {
    showdownCommit: string
    syncedAtUtc: string
    activeVgcFormats: string[]
    speciesCount: number
    movesCount: number
    itemsCount: number
  }
  typeZh: Record<string, string>
  natures: NatureEntry[]
  species: SpeciesEntry[]
  moves: Record<string, MoveEntry>
  items: ItemEntry[]
}
