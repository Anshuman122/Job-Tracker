import type { LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'
import CountUp from '@/components/CountUp'

interface StatCardProps {
  label: string
  value: number
  hint: string
  icon: LucideIcon
  tone: 'brand' | 'success' | 'info' | 'warn'
  active?: boolean
  onClick?: () => void
}

const TONES = {
  brand: 'text-brand bg-brand-soft',
  success: 'text-success bg-success-soft',
  info: 'text-info bg-info-soft',
  warn: 'text-amber-600 bg-amber-100 dark:text-amber-300 dark:bg-amber-400/15',
}

/** A number on the hero. Clicking it applies the matching filter. */
export function StatCard({ label, value, hint, icon: Icon, tone, active, onClick }: StatCardProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={cn(
        'group relative flex min-w-0 flex-col gap-3 rounded-2xl border bg-card/70 p-4 text-left shadow-sm backdrop-blur-md',
        'transition-all duration-200 hover:-translate-y-0.5 hover:border-brand/40 hover:shadow-lg hover:shadow-brand/5',
        'focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none',
        active && 'border-brand/60 ring-2 ring-brand/30',
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm leading-tight font-medium text-muted-foreground">{label}</span>
        <span className={cn('grid size-8 shrink-0 place-items-center rounded-lg', TONES[tone])}>
          <Icon className="size-4" />
        </span>
      </div>
      <div className="text-3xl font-semibold tracking-tight tabular-nums">
        <CountUp to={value} duration={1.2} trigger="load" />
      </div>
      <span className="line-clamp-2 text-xs text-muted-foreground">{hint}</span>
    </button>
  )
}
