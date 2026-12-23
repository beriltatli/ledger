// Pale tint with the dark of its own hue. The hue follows the category, never its rank.
const TINTS = [
  'bg-[#dcf1ff] text-[#0a3a80]',
  'bg-[#ffe9d4] text-[#7a3606]',
  'bg-[#dcf7e6] text-[#0f4a28]',
  'bg-[#fbe3f0] text-[#7a1748]',
  'bg-[#fdf1c4] text-[#5f4a00]',
  'bg-[#d9f3f3] text-[#0b4a50]',
  'bg-[#ffe3df] text-[#7f1d1d]',
  'bg-[#e8efd2] text-[#3f4d0c]',
]

export function CategoryChip({ id, name }: { id: number | null; name: string }) {
  const tint = id === null ? 'bg-neutral-soft text-muted' : TINTS[id % TINTS.length]
  return (
    <span
      className={`inline-block rounded-lg px-2 py-0.5 text-[13px] font-medium whitespace-nowrap ${tint}`}
    >
      {name}
    </span>
  )
}
