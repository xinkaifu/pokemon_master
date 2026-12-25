import type { NatureEntry, SpeciesEntry, StatKey } from '../types'

export const STAT_KEYS: readonly StatKey[] = ['hp', 'atk', 'def', 'spa', 'spd', 'spe']
export const STAT_LABELS_ZH: Record<StatKey, string> = {
  hp: 'HP',
  atk: '攻击',
  def: '防御',
  spa: '特攻',
  spd: '特防',
  spe: '速度',
}

export const MAX_SP_PER_STAT = 32
export const MAX_TOTAL_SP = 66

/** Exact Pokémon Champions Level 50 Stat Points formula (`mods/champions/scripts.ts`). */
export function calcStatLv50(
  statKey: StatKey,
  baseStat: number,
  sp: number,
  nature: NatureEntry | null,
  speciesId?: string,
): number {
  const clampedSp = Math.max(0, Math.min(MAX_SP_PER_STAT, Math.trunc(sp)))
  if (statKey === 'hp') {
    if (speciesId === 'shedinja' || baseStat === 1) return 1
    return baseStat + clampedSp + 75
  }
  let stat = baseStat + clampedSp + 20
  if (nature && nature.plus === statKey && nature.minus !== statKey) {
    stat = Math.floor(((stat * 110) & 0xffff) / 100)
  } else if (nature && nature.minus === statKey && nature.plus !== statKey) {
    stat = Math.floor(((stat * 90) & 0xffff) / 100)
  }
  return stat
}

export type SpeedModKey = 'normal' | 'tailwind' | 'scarf' | 'unburden' | 'minus1' | 'paralyzed'

export interface SpeedModOption {
  key: SpeedModKey
  label: string
  shortLabel: string
  apply: (speed: number) => number
}

export const SPEED_MODIFIERS: readonly SpeedModOption[] = [
  { key: 'normal', label: '常态', shortLabel: '1.0×', apply: (s) => s },
  { key: 'tailwind', label: '顺风', shortLabel: '×2', apply: (s) => s * 2 },
  { key: 'scarf', label: '围巾 / +1', shortLabel: '×1.5', apply: (s) => Math.floor((s * 3) / 2) },
  { key: 'unburden', label: '轻装 / +2', shortLabel: '×2', apply: (s) => s * 2 },
  { key: 'minus1', label: '冻风 / -1', shortLabel: '×⅔', apply: (s) => Math.floor((s * 2) / 3) },
  { key: 'paralyzed', label: '麻痹', shortLabel: '×0.5', apply: (s) => Math.floor(s / 2) },
]

/** Weight-based base power for Grass Knot / Low Kick. */
export function weightMovePower(weightKg: number): number {
  if (weightKg < 10) return 20
  if (weightKg < 25) return 40
  if (weightKg < 50) return 60
  if (weightKg < 100) return 80
  if (weightKg < 200) return 100
  return 120
}

/** Build exact Pokémon Showdown sprite slug (verified 390/390 on Showdown HOME CDN). */
export function getSpriteSlug(sp: Pick<SpeciesEntry, 'baseId' | 'forme'>): string {
  const base = sp.baseId.toLowerCase().replace(/[^a-z0-9]/g, '')
  if (!sp.forme) return base
  const formeSlug = sp.forme.toLowerCase().replace(/[^a-z0-9]/g, '')
  return `${base}-${formeSlug}`
}

export function getHomeSpriteUrl(sp: Pick<SpeciesEntry, 'baseId' | 'forme'>): string {
  return `https://play.pokemonshowdown.com/sprites/home/${getSpriteSlug(sp)}.png`
}

export function getFallbackSpriteUrl(sp: Pick<SpeciesEntry, 'baseId' | 'forme'>): string {
  return `https://play.pokemonshowdown.com/sprites/gen5/${getSpriteSlug(sp)}.png`
}

/** Compute CSS backgroundPosition for Showdown's 16x48 (24x24px) itemicons-sheet.png. */
export function getItemSpritePosition(spriteNum: number): string {
  const col = spriteNum % 16
  const row = Math.floor(spriteNum / 16)
  return `-${col * 24}px -${row * 24}px`
}

/** Rank species matches for instant Chinese / English / Pinyin search. */
export function searchSpecies(allSpecies: SpeciesEntry[], rawQuery: string, limit = 12): SpeciesEntry[] {
  const q = rawQuery.trim().toLowerCase().replace(/[\s\-_.'’]/g, '')
  if (!q) return []

  const scored: Array<{ sp: SpeciesEntry; score: number }> = []
  for (const sp of allSpecies) {
    const zhNorm = sp.zh.toLowerCase().replace(/[\s\-_()（）]/g, '')
    const enNorm = sp.en.toLowerCase().replace(/[\s\-_.]/g, '')
    let score = 0

    if (zhNorm === q || enNorm === q || sp.id === q) {
      score = 1000
    } else if (zhNorm.startsWith(q) || enNorm.startsWith(q) || sp.id.startsWith(q)) {
      score = 800
    } else {
      const tokens = sp.q.split(' ')
      let bestToken = 0
      for (const tok of tokens) {
        if (tok === q) {
          bestToken = Math.max(bestToken, 900)
        } else if (tok.startsWith(q)) {
          bestToken = Math.max(bestToken, 650)
        } else if (tok.includes(q)) {
          bestToken = Math.max(bestToken, 400)
        }
      }
      score = bestToken
    }

    if (score > 0) {
      // Slightly prefer Mega / base forms with shorter exact names
      scored.push({ sp, score: score - zhNorm.length * 0.5 })
    }
  }

  scored.sort((a, b) => b.score - a.score || a.sp.num - b.sp.num)
  return scored.slice(0, limit).map((x) => x.sp)
}

export const QUICK_PICK_IDS: readonly string[] = [
  'sneasler',
  'incineroar',
  'kingambit',
  'garchompmegaz',
  'meganiummega',
  'chandeluremega',
  'whimsicott',
  'grimmsnarl',
]
