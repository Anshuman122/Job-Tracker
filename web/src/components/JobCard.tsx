import { ArrowUpRight, Building2, Check, Clock, EyeOff, MapPin, MessageCircle, Sparkles, Star, Undo2 } from 'lucide-react'
import { memo } from 'react'

import SpotlightCard from '@/components/SpotlightCard'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import {
  EXP_FROM,
  SOURCE_NAMES,
  companyHue,
  expLabel,
  initials,
  isOfficial,
  isPost,
  postedLabel,
  safeUrl,
  type Job,
} from '@/lib/jobs'
import type { Status } from '@/lib/status'
import { cn } from '@/lib/utils'

interface JobCardProps {
  job: Job
  status?: Status
  fresh: boolean
  dark: boolean
  onToggle: (job: Job, value: Status) => void
}

function ExpBadge({ job }: { job: Job }) {
  const label = expLabel(job)
  if (!label) {
    return (
      <Tooltip>
        <TooltipTrigger asChild>
          <Badge variant="outline" className="border-dashed text-muted-foreground">exp ?</Badge>
        </TooltipTrigger>
        <TooltipContent>Job me experience likha nahi mila</TooltipContent>
      </Tooltip>
    )
  }
  const lo = job.exp_min as number
  const range = job.exp_max !== null ? `${lo}–${job.exp_max}` : `${lo}+`
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Badge className={cn(lo === 0 ? 'bg-success-soft text-success' : 'bg-info-soft text-info', 'font-semibold')}>
          {lo === 0 && <Sparkles data-icon="inline-start" />}
          {label}
        </Badge>
      </TooltipTrigger>
      <TooltipContent>
        Experience: {range} saal ({EXP_FROM[job.exp_source ?? ''] ?? '?'})
      </TooltipContent>
    </Tooltip>
  )
}

function SourceBadge({ job }: { job: Job }) {
  if (isOfficial(job)) {
    return (
      <Tooltip>
        <TooltipTrigger asChild>
          <Badge className="bg-brand-soft text-brand">
            <Building2 data-icon="inline-start" />
            Official site
          </Badge>
        </TooltipTrigger>
        <TooltipContent>Company ka apna career page ({SOURCE_NAMES[job.source] ?? job.source})</TooltipContent>
      </Tooltip>
    )
  }
  return (
    <Badge variant="secondary" className="text-muted-foreground">
      {isPost(job) && <MessageCircle data-icon="inline-start" />}
      {SOURCE_NAMES[job.source] ?? job.source}
    </Badge>
  )
}

function IconAction({
  label,
  active,
  onClick,
  children,
}: {
  label: string
  active?: boolean
  onClick: () => void
  children: React.ReactNode
}) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          variant="outline"
          size="icon-lg"
          aria-label={label}
          aria-pressed={active}
          onClick={onClick}
          className={cn(
            'text-muted-foreground hover:text-foreground',
            active && 'border-brand/60 bg-brand-soft text-brand hover:bg-brand-soft hover:text-brand',
          )}
        >
          {children}
        </Button>
      </TooltipTrigger>
      <TooltipContent>{label}</TooltipContent>
    </Tooltip>
  )
}

export const JobCard = memo(function JobCard({ job, status, fresh, dark, onToggle }: JobCardProps) {
  const url = safeUrl(job.url)
  const postUrl = job.post_url && safeUrl(job.post_url) !== url ? safeUrl(job.post_url) : null
  const hue = companyHue(job.company)
  const posted = postedLabel(job.posted_at)

  return (
    <SpotlightCard
      theme={dark ? 'dark' : 'light'}
      spotlightColor={dark ? 'rgba(167, 139, 250, 0.9)' : 'rgba(124, 92, 255, 0.55)'}
      intensity={dark ? 0.14 : 0.22}
      spotlightSize={320}
      proximity={0}
      flare={false}
      className={cn(
        'rounded-2xl p-4 transition-[opacity,transform] duration-300 sm:p-5',
        status === 'applied' && 'opacity-60 hover:opacity-100',
      )}
      style={
        {
          '--spotlight-card-surface': 'var(--card)',
          '--spotlight-card-border': 'var(--border)',
        } as React.CSSProperties
      }
    >
      {fresh && (
        <span
          aria-hidden="true"
          className="absolute top-4 bottom-4 left-0 w-1 rounded-r-full bg-gradient-to-b from-brand to-success"
        />
      )}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
        <div className="flex min-w-0 flex-1 gap-3.5">
          <div
            aria-hidden="true"
            className="grid size-11 shrink-0 place-items-center rounded-xl text-sm font-bold"
            style={{
              background: `oklch(${dark ? 0.32 : 0.93} ${dark ? 0.07 : 0.05} ${hue})`,
              color: `oklch(${dark ? 0.88 : 0.42} 0.12 ${hue})`,
            }}
          >
            {initials(job.company)}
          </div>
          <div className="min-w-0 flex-1">
            <h2 className="text-[15px] leading-snug font-semibold sm:text-base">
              <a
                href={url}
                target="_blank"
                rel="noopener noreferrer"
                className="rounded-sm outline-none [overflow-wrap:anywhere] hover:text-brand focus-visible:ring-3 focus-visible:ring-ring/50"
              >
                {job.title}
              </a>
            </h2>
            <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px] text-muted-foreground">
              <span className="font-medium text-foreground/90">{job.company}</span>
              {job.location && (
                <span className="inline-flex min-w-0 items-center gap-1 [overflow-wrap:anywhere]">
                  <MapPin className="size-3.5 shrink-0" />
                  {job.location}
                </span>
              )}
              {posted && (
                <span className="inline-flex items-center gap-1 whitespace-nowrap">
                  <Clock className="size-3.5" />
                  {posted}
                </span>
              )}
            </div>
            <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
              {fresh && <Badge className="bg-success text-background font-bold tracking-wide">NEW</Badge>}
              <ExpBadge job={job} />
              <SourceBadge job={job} />
              {postUrl && (
                <Badge variant="outline" asChild>
                  <a href={postUrl} target="_blank" rel="noopener noreferrer" className="text-muted-foreground">
                    Post dekho
                    <ArrowUpRight data-icon="inline-end" />
                  </a>
                </Badge>
              )}
              {status && status !== 'hidden' && (
                <Badge className="bg-amber-100 text-amber-700 dark:bg-amber-400/15 dark:text-amber-300">
                  {status === 'saved' ? '★ Saved' : '✓ Applied'}
                </Badge>
              )}
            </div>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <Button asChild size="lg" className="h-10 flex-1 px-4 shadow-md shadow-brand/20 sm:flex-none">
            <a href={url} target="_blank" rel="noopener noreferrer">
              Apply
              <ArrowUpRight data-icon="inline-end" />
            </a>
          </Button>
          <IconAction
            label={status === 'saved' ? 'Saved se hatao' : 'Save karo'}
            active={status === 'saved'}
            onClick={() => onToggle(job, 'saved')}
          >
            <Star className={cn(status === 'saved' && 'fill-current')} />
          </IconAction>
          <IconAction
            label={status === 'applied' ? 'Applied se hatao' : 'Applied mark karo'}
            active={status === 'applied'}
            onClick={() => onToggle(job, 'applied')}
          >
            <Check />
          </IconAction>
          <IconAction
            label={status === 'hidden' ? 'Wapas dikhao' : 'Chhupao'}
            active={status === 'hidden'}
            onClick={() => onToggle(job, 'hidden')}
          >
            {status === 'hidden' ? <Undo2 /> : <EyeOff />}
          </IconAction>
        </div>
      </div>
    </SpotlightCard>
  )
})
