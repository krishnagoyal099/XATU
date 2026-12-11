/**
 * Decorative wave used inside stat cards. Purely stylistic — it encodes no
 * data, exactly like the background blobs. Real values live in the number.
 */
const WAVES = [
  'M0,44 C24,16 48,52 76,30 C104,10 128,44 156,26 C184,10 208,36 236,18',
  'M0,36 C28,52 52,12 80,28 C108,44 132,14 160,30 C188,46 212,16 236,26',
  'M0,30 C26,46 50,14 78,32 C106,50 130,18 158,24 C186,30 210,42 236,20',
]

export default function Sparkline({
  color,
  variant = 0,
  double = false,
  className = 'h-12 w-full',
}: {
  color: string
  variant?: 0 | 1 | 2
  double?: boolean
  className?: string
}) {
  return (
    <svg
      viewBox="0 0 236 56"
      preserveAspectRatio="none"
      className={className}
      aria-hidden="true"
    >
      {double && (
        <path
          d={WAVES[(variant + 1) % WAVES.length]}
          fill="none"
          stroke={color}
          strokeWidth="2"
          strokeLinecap="round"
          opacity="0.25"
        />
      )}
      <path
        d={WAVES[variant]}
        fill="none"
        stroke={color}
        strokeWidth="2.25"
        strokeLinecap="round"
        opacity="0.85"
      />
    </svg>
  )
}