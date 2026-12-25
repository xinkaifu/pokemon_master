import type { MoveEntry } from '../types'

interface MoveCategoryIconProps {
  cat: MoveEntry['cat']
  showLabel?: boolean
  size?: 'sm' | 'md'
}

const CAT_TEXT: Record<MoveEntry['cat'], string> = {
  P: '物理',
  S: '特殊',
  St: '变化',
}

export function MoveCategoryIcon({
  cat,
  showLabel = false,
  size = 'sm',
}: MoveCategoryIconProps) {
  const w = size === 'md' ? 28 : 22
  const h = size === 'md' ? 18 : 14

  const svg =
    cat === 'P' ? (
      <svg
        width={w}
        height={h}
        viewBox="0 0 28 18"
        aria-hidden="true"
        className="move-cat-svg"
      >
        <rect x="0.5" y="0.5" width="27" height="17" rx="4" fill="#c93f24" />
        <polygon
          points="14,2 16.4,6 21.8,4 19,8.5 24,11 18.4,11.6 19.6,16 14.8,13 11.4,16.2 11.6,11.8 6,12.2 9.8,8.6 6.2,4.4 11.8,6.2"
          fill="#f8d43c"
        />
      </svg>
    ) : cat === 'S' ? (
      <svg
        width={w}
        height={h}
        viewBox="0 0 28 18"
        aria-hidden="true"
        className="move-cat-svg"
      >
        <rect x="0.5" y="0.5" width="27" height="17" rx="4" fill="#35589e" />
        <ellipse cx="14" cy="9" rx="9.5" ry="5.8" fill="none" stroke="#a6c8f5" strokeWidth="1.5" />
        <ellipse cx="14" cy="9" rx="5.8" ry="3.4" fill="none" stroke="#dbeaff" strokeWidth="1.4" />
        <ellipse cx="14" cy="9" rx="2.3" ry="1.4" fill="#ffffff" />
      </svg>
    ) : (
      <svg
        width={w}
        height={h}
        viewBox="0 0 28 18"
        aria-hidden="true"
        className="move-cat-svg"
      >
        <rect x="0.5" y="0.5" width="27" height="17" rx="4" fill="#777b84" />
        <circle cx="14" cy="9" r="5.8" fill="#e9ecf2" />
        <path d="M14 3.2 A5.8 5.8 0 0 1 14 14.8 A2.9 2.9 0 0 1 14 9 A2.9 2.9 0 0 0 14 3.2 Z" fill="#52565e" />
        <circle cx="14" cy="6.1" r="1.1" fill="#52565e" />
        <circle cx="14" cy="11.9" r="1.1" fill="#e9ecf2" />
      </svg>
    )

  if (!showLabel) {
    return (
      <span className="move-cat-icon-wrap" title={CAT_TEXT[cat]} aria-label={CAT_TEXT[cat]}>
        {svg}
      </span>
    )
  }

  return (
    <span className={`move-cat-pill cat-${cat}`}>
      {svg}
      <span>{CAT_TEXT[cat]}</span>
    </span>
  )
}
