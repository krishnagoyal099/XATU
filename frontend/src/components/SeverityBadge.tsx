import Badge from './Badge'
import { humanizeType } from '../utils/format'

const toneBySeverity = {
  CRITICAL: 'red',
  HIGH: 'orange',
  MEDIUM: 'yellow',
  LOW: 'slate',
} as const

export default function SeverityBadge({ severity }: { severity: string }) {
  const tone = toneBySeverity[severity as keyof typeof toneBySeverity] ?? 'slate'
  return <Badge tone={tone}>{humanizeType(severity)}</Badge>
}