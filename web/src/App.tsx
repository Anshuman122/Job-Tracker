import { AnimatePresence, motion } from 'motion/react'
import { useTheme } from 'next-themes'
import { useCallback, useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity,
  BadgeCheck,
  Briefcase,
  CircleAlert,
  RefreshCw,
  Search,
  SearchX,
  Sparkles,
  Star,
  X,
  Zap,
} from 'lucide-react'
import { toast } from 'sonner'

import Aurora from '@/components/Aurora'
import GradientText from '@/components/GradientText'
import { JobCard } from '@/components/JobCard'
import ShinyText from '@/components/ShinyText'
import { StatCard } from '@/components/StatCard'
import { ThemeToggle } from '@/components/ThemeToggle'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Kbd } from '@/components/ui/kbd'
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectSeparator,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Toggle } from '@/components/ui/toggle'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import {
  SOURCE_NAMES,
  ago,
  fetchJobs,
  hasExp,
  isFresher,
  isNew,
  isOfficial,
  isPortal,
  isPost,
  type Job,
  type JobsFile,
} from '@/lib/jobs'
import { useStatus, type Status } from '@/lib/status'
import { cn } from '@/lib/utils'

type View = 'all' | Status
type ExpFilter = 'all' | 'fresher' | 'known'
type Sort = 'new' | 'posted' | 'company'

const ALL = '__all'
const PAGE = 40
const REFRESH_MS = 5 * 60 * 1000

const TOAST_TEXT: Record<Status, [string, string]> = {
  saved: ['Saved me daal diya', 'Saved se hata diya'],
  applied: ['Applied mark kar diya', 'Applied se hata diya'],
  hidden: ['Job chhupa di', 'Job wapas dikh rahi hai'],
}

function sorter(sort: Sort) {
  const time = (iso: string | null) => (iso ? Date.parse(iso) || 0 : 0)
  if (sort === 'company') return (a: Job, b: Job) => a.company.localeCompare(b.company) || a.title.localeCompare(b.title)
  if (sort === 'posted') return (a: Job, b: Job) => time(b.posted_at) - time(a.posted_at)
  return (a: Job, b: Job) => time(b.first_seen) - time(a.first_seen) || time(b.posted_at) - time(a.posted_at)
}

export default function App() {
  const { resolvedTheme } = useTheme()
  const dark = resolvedTheme === 'dark'

  const [data, setData] = useState<JobsFile | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [, setTick] = useState(0) // re-render "x min pehle" labels

  const { status, toggle, restore } = useStatus()
  const [view, setView] = useState<View>('all')
  const [query, setQuery] = useState('')
  const [company, setCompany] = useState(ALL)
  const [source, setSource] = useState(ALL)
  const [exp, setExp] = useState<ExpFilter>('all')
  const [onlyNew, setOnlyNew] = useState(false)
  const [sort, setSort] = useState<Sort>('new')
  const [limit, setLimit] = useState(PAGE)
  const searchRef = useRef<HTMLInputElement>(null)
  const q = useDeferredValue(query.trim().toLowerCase())

  const load = useCallback(async (manual = false) => {
    setLoading(true)
    try {
      const next = await fetchJobs()
      setData(next)
      setError(null)
      if (manual) toast.success('Jobs refresh ho gayi', { description: `${next.count} matching jobs` })
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
    const refresh = window.setInterval(() => load(), REFRESH_MS)
    const clock = window.setInterval(() => setTick(t => t + 1), 60 * 1000)
    return () => {
      window.clearInterval(refresh)
      window.clearInterval(clock)
    }
  }, [load])

  // "/" focuses the search, Esc clears it.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = e.target instanceof HTMLElement && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)
      if (e.key === '/' && !typing) {
        e.preventDefault()
        searchRef.current?.focus()
      } else if (e.key === 'Escape' && document.activeElement === searchRef.current) {
        setQuery('')
        searchRef.current?.blur()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const jobs = useMemo(() => data?.jobs ?? [], [data])

  const counts = useMemo(() => {
    const c = { all: 0, saved: 0, applied: 0, hidden: 0, fresh: 0, fresher: 0 }
    for (const j of jobs) {
      const st = status[j.uid]
      if (st !== 'hidden') {
        c.all++
        if (isNew(j)) c.fresh++
        if (isFresher(j)) c.fresher++
      }
      if (st) c[st]++
    }
    return c
  }, [jobs, status])

  const companies = useMemo(() => {
    const per = new Map<string, number>()
    for (const j of jobs) per.set(j.company, (per.get(j.company) ?? 0) + 1)
    return [...per.entries()].sort((a, b) => a[0].localeCompare(b[0]))
  }, [jobs])

  const sources = useMemo(() => [...new Set(jobs.map(j => j.source))].sort(), [jobs])

  const filtered = useMemo(() => {
    const list = jobs.filter(j => {
      const st = status[j.uid]
      if (view === 'all' ? st === 'hidden' : st !== view) return false
      if (company !== ALL && j.company !== company) return false
      if (source === '@careers' && !isOfficial(j)) return false
      if (source === '@portals' && !isPortal(j)) return false
      if (source === '@posts' && !isPost(j)) return false
      if (source !== ALL && !source.startsWith('@') && j.source !== source) return false
      if (exp === 'fresher' && !isFresher(j)) return false
      if (exp === 'known' && !hasExp(j)) return false
      if (onlyNew && !isNew(j)) return false
      if (q) {
        const hay = `${j.title} ${j.company} ${j.location ?? ''} ${j.department ?? ''}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
    return list.sort(sorter(sort))
  }, [jobs, status, view, company, source, exp, onlyNew, q, sort])

  useEffect(() => setLimit(PAGE), [view, company, source, exp, onlyNew, q, sort])

  const filtersOn = Boolean(q || company !== ALL || source !== ALL || exp !== 'all' || onlyNew)
  const resetFilters = () => {
    setQuery('')
    setCompany(ALL)
    setSource(ALL)
    setExp('all')
    setOnlyNew(false)
  }

  const onToggle = useCallback(
    (job: Job, value: Status) => {
      const previous = toggle(job.uid, value)
      const turnedOn = previous !== value
      const [on, off] = TOAST_TEXT[value]
      toast(turnedOn ? on : off, {
        description: `${job.title} · ${job.company}`,
        action: { label: 'Undo', onClick: () => restore(job.uid, previous) },
      })
    },
    [toggle, restore],
  )

  const stats = data?.companies ?? {}
  const statNames = Object.keys(stats)
  const failing = statNames.filter(n => !stats[n].ok)
  const withMatches = statNames.filter(n => stats[n].ok && stats[n].matched).length
  const visible = filtered.slice(0, limit)

  return (
    <div className="min-h-svh">
      {/* ---------- hero ---------- */}
      <header className="relative isolate overflow-hidden border-b">
        <div className="pointer-events-none absolute inset-0 -z-10">
          <Aurora
            colorStops={['#7c5cff', '#22c4a6', '#5b8cff']}
            amplitude={1.1}
            blend={0.6}
            speed={0.6}
            height={0.42}
            layers={2}
            lightMode={!dark}
            opacity={dark ? 0.5 : 0.32}
            dpr={1}
          />
          <div className="absolute inset-0 bg-gradient-to-b from-transparent via-background/30 to-background" />
        </div>

        <div className="mx-auto max-w-6xl px-4 pt-5 pb-8 sm:px-6 sm:pb-10">
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <span className="grid size-9 place-items-center rounded-xl bg-gradient-to-br from-brand to-success text-white shadow-lg shadow-brand/30">
                <Briefcase className="size-4.5" />
              </span>
              <span className="text-lg font-semibold tracking-tight">Job Tracker</span>
            </div>
            <div className="flex items-center gap-2">
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button
                    variant="outline"
                    size="icon-lg"
                    onClick={() => load(true)}
                    aria-label="Refresh"
                    className="bg-background/60 backdrop-blur"
                  >
                    <RefreshCw className={cn(loading && 'animate-spin')} />
                  </Button>
                </TooltipTrigger>
                <TooltipContent>Abhi refresh karo (waise har 5 min me hota hai)</TooltipContent>
              </Tooltip>
              <ThemeToggle />
            </div>
          </div>

          <div className="mt-8 max-w-3xl sm:mt-12">
            <div className="mb-4 inline-flex items-center gap-2 rounded-full border bg-background/60 px-3 py-1 text-xs backdrop-blur">
              <span className="relative flex size-2">
                <span className="absolute inline-flex size-full animate-ping rounded-full bg-success opacity-60" />
                <span className="relative inline-flex size-2 rounded-full bg-success" />
              </span>
              <span className="text-muted-foreground">
                {data ? <>Live · last update {ago(data.updated_at)}</> : 'Loading…'}
              </span>
            </div>
            <h1 className="text-3xl leading-tight font-semibold tracking-tight text-balance sm:text-5xl sm:leading-[1.1]">
              Tumhare liye{' '}
              <GradientText
                colors={dark ? ['#a78bfa', '#5eead4', '#93c5fd', '#a78bfa'] : ['#6d4aff', '#0ea58a', '#3b6cff', '#6d4aff']}
                animationSpeed={7}
              >
                fresher software jobs
              </GradientText>
            </h1>
            <p className="mt-3 text-base text-muted-foreground sm:text-lg">
              <ShinyText
                color={dark ? '#a1a1aa' : '#71717a'}
                shineColor={dark ? '#ffffff' : '#18181b'}
                speed={3}
                delay={2}
              >
                Official career pages, job portals aur hiring posts, sab ek jagah. Sirf 0-1 saal wali jobs.
              </ShinyText>
            </p>
          </div>

          <div className="mt-8 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatCard
              label="Matching jobs"
              value={counts.all}
              hint={filtersOn || view !== 'all' ? 'Saare filters hatao' : `${companies.length} companies`}
              icon={Briefcase}
              tone="brand"
              active={view === 'all' && !filtersOn}
              onClick={() => {
                resetFilters()
                setView('all')
              }}
            />
            <StatCard
              label="Naye (24h)"
              value={counts.fresh}
              hint={onlyNew ? 'Filter laga hai · dobara dabao' : 'Dabao: sirf naye dekho'}
              icon={Zap}
              tone="success"
              active={onlyNew}
              onClick={() => setOnlyNew(v => !v)}
            />
            <StatCard
              label="Fresher (0 saal)"
              value={counts.fresher}
              hint={exp === 'fresher' ? 'Filter laga hai · dobara dabao' : 'Saaf fresher likha hai'}
              icon={Sparkles}
              tone="info"
              active={exp === 'fresher'}
              onClick={() => setExp(v => (v === 'fresher' ? 'all' : 'fresher'))}
            />
            <StatCard
              label="Applied"
              value={counts.applied}
              hint={`${counts.saved} saved · sirf is browser me`}
              icon={BadgeCheck}
              tone="warn"
              active={view === 'applied'}
              onClick={() => setView(v => (v === 'applied' ? 'all' : 'applied'))}
            />
          </div>
        </div>
      </header>

      {/* ---------- toolbar ---------- */}
      <div className="z-20 border-b bg-background/75 backdrop-blur-xl md:sticky md:top-0">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-3 sm:px-6">
          <div className="flex flex-col gap-2 md:flex-row md:items-center">
            <div className="relative min-w-0 flex-1">
              <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                ref={searchRef}
                value={query}
                onChange={e => setQuery(e.target.value)}
                placeholder="Search: title, company, location…"
                aria-label="Search"
                className="h-10 bg-card/80 pr-16 pl-9"
              />
              <div className="absolute top-1/2 right-2 flex -translate-y-1/2 items-center gap-1">
                {query ? (
                  <Button variant="ghost" size="icon-sm" aria-label="Search saaf karo" onClick={() => setQuery('')}>
                    <X />
                  </Button>
                ) : (
                  <Kbd className="hidden sm:inline-flex">/</Kbd>
                )}
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2 sm:flex">
              <Select value={company} onValueChange={setCompany}>
                <SelectTrigger className="h-10! w-full bg-card/80 sm:w-52" aria-label="Company">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent position="popper" className="max-h-80">
                  <SelectItem value={ALL}>Sab companies ({companies.length})</SelectItem>
                  <SelectSeparator />
                  {companies.map(([name, n]) => (
                    <SelectItem key={name} value={name}>
                      {name} <span className="text-muted-foreground">({n})</span>
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <Select value={source} onValueChange={setSource}>
                <SelectTrigger className="h-10! w-full bg-card/80 sm:w-44" aria-label="Source">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent position="popper">
                  <SelectItem value={ALL}>Sab sources</SelectItem>
                  <SelectItem value="@careers">Official career pages</SelectItem>
                  <SelectItem value="@portals">Job portals</SelectItem>
                  <SelectItem value="@posts">Hiring posts</SelectItem>
                  <SelectSeparator />
                  <SelectGroup>
                    <SelectLabel>Ek source</SelectLabel>
                    {sources.map(s => (
                      <SelectItem key={s} value={s}>
                        {SOURCE_NAMES[s] ?? s}
                      </SelectItem>
                    ))}
                  </SelectGroup>
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <Tabs value={view} onValueChange={v => setView(v as View)}>
              <TabsList className="h-9!">
                <TabsTrigger value="all" className="px-3">
                  Sab <span className="text-xs text-muted-foreground tabular-nums">{counts.all}</span>
                </TabsTrigger>
                <TabsTrigger value="saved" className="px-3">
                  <Star /> Saved {counts.saved > 0 && <span className="text-xs text-muted-foreground">{counts.saved}</span>}
                </TabsTrigger>
                <TabsTrigger value="applied" className="px-3">
                  Applied {counts.applied > 0 && <span className="text-xs text-muted-foreground">{counts.applied}</span>}
                </TabsTrigger>
                <TabsTrigger value="hidden" className="px-3">
                  Hidden {counts.hidden > 0 && <span className="text-xs text-muted-foreground">{counts.hidden}</span>}
                </TabsTrigger>
              </TabsList>
            </Tabs>

            <div className="flex flex-wrap items-center gap-2">
              <ToggleGroup
                type="single"
                variant="outline"
                size="sm"
                value={exp}
                onValueChange={v => setExp((v || 'all') as ExpFilter)}
                aria-label="Experience"
              >
                <ToggleGroupItem value="all" className="px-3">Sab exp</ToggleGroupItem>
                <ToggleGroupItem value="fresher" className="px-3">
                  <Sparkles /> Fresher
                </ToggleGroupItem>
                <ToggleGroupItem value="known" className="px-3">Exp likha hai</ToggleGroupItem>
              </ToggleGroup>
              <Toggle
                variant="outline"
                size="sm"
                pressed={onlyNew}
                onPressedChange={setOnlyNew}
                aria-label="Sirf naye"
                className="px-3 data-[state=on]:border-success/50 data-[state=on]:bg-success-soft data-[state=on]:text-success"
              >
                <Zap /> Naye
              </Toggle>
              <Select value={sort} onValueChange={v => setSort(v as Sort)}>
                <SelectTrigger size="sm" className="w-36 bg-card/80" aria-label="Sort">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent position="popper" align="end">
                  <SelectItem value="new">Naye pehle</SelectItem>
                  <SelectItem value="posted">Posted date</SelectItem>
                  <SelectItem value="company">Company A–Z</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        </div>
      </div>

      {/* ---------- list ---------- */}
      <main className="mx-auto max-w-6xl px-4 py-5 sm:px-6">
        <div className="mb-3 flex min-h-7 flex-wrap items-center justify-between gap-2 text-sm text-muted-foreground">
          <span>
            <span className="font-medium text-foreground tabular-nums">{filtered.length}</span> jobs
            {data && filtered.length > 0 && (
              <> · {filtered.filter(hasExp).length} me experience likha hai</>
            )}
          </span>
          {filtersOn && (
            <Button variant="ghost" size="sm" onClick={resetFilters}>
              <X /> Filters hatao
            </Button>
          )}
        </div>

        {error && !data && (
          <div className="flex flex-col items-center gap-3 rounded-2xl border border-dashed py-16 text-center">
            <CircleAlert className="size-8 text-destructive" />
            <p className="font-medium">Jobs load nahi hue</p>
            <p className="text-sm text-muted-foreground">{error}. Crawler ek baar chalne do, phir refresh karo.</p>
            <Button variant="outline" onClick={() => load(true)}>
              <RefreshCw /> Dobara try karo
            </Button>
          </div>
        )}

        {!data && !error && (
          <div className="grid gap-3">
            {Array.from({ length: 6 }, (_, i) => (
              <div key={i} className="flex gap-4 rounded-2xl border bg-card p-5">
                <Skeleton className="size-11 rounded-xl" />
                <div className="flex flex-1 flex-col gap-2">
                  <Skeleton className="h-4 w-2/3" />
                  <Skeleton className="h-3 w-1/2" />
                  <div className="flex gap-2 pt-1">
                    <Skeleton className="h-5 w-16 rounded-full" />
                    <Skeleton className="h-5 w-20 rounded-full" />
                  </div>
                </div>
                <Skeleton className="hidden h-10 w-24 rounded-lg sm:block" />
              </div>
            ))}
          </div>
        )}

        {data && filtered.length === 0 && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            className="flex flex-col items-center gap-3 rounded-2xl border border-dashed py-16 text-center"
          >
            <SearchX className="size-9 text-muted-foreground" />
            <p className="font-medium">
              {view === 'all' ? 'Koi job nahi mili' : `${view === 'saved' ? 'Saved' : view === 'applied' ? 'Applied' : 'Hidden'} me abhi kuch nahi`}
            </p>
            <p className="max-w-sm text-sm text-muted-foreground">
              {filtersOn ? 'Filters thode dheele karke dekho.' : 'Card pe ☆ / ✓ / chhupao button dabao, job yahan aa jaayegi.'}
            </p>
            {filtersOn && (
              <Button variant="outline" onClick={resetFilters}>
                <X /> Filters hatao
              </Button>
            )}
          </motion.div>
        )}

        <ul className="grid gap-3">
          <AnimatePresence initial={true} mode="popLayout">
            {visible.map((job, i) => (
              <motion.li
                key={job.uid}
                layout="position"
                initial={{ opacity: 0, y: 14, scale: 0.985 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, scale: 0.97, transition: { duration: 0.18 } }}
                transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1], delay: Math.min(i, 12) * 0.035 }}
              >
                <JobCard job={job} status={status[job.uid]} fresh={isNew(job)} dark={dark} onToggle={onToggle} />
              </motion.li>
            ))}
          </AnimatePresence>
        </ul>

        {filtered.length > limit && (
          <div className="mt-5 flex justify-center">
            <Button variant="outline" size="lg" onClick={() => setLimit(l => l + PAGE)}>
              Aur dikhao ({filtered.length - limit})
            </Button>
          </div>
        )}
      </main>

      {/* ---------- footer ---------- */}
      <footer className="mx-auto max-w-6xl px-4 pt-6 pb-12 text-xs text-muted-foreground sm:px-6">
        <div className="flex flex-col gap-2 border-t pt-6 sm:flex-row sm:items-center sm:justify-between">
          <p>
            Data: official career pages (har 15 min) · job portals (har 2 ghante) · hiring posts (har ghante).
            Saved / Applied / Hidden sirf is browser me yaad rehta hai.
          </p>
          {data && (
            <Tooltip>
              <TooltipTrigger asChild>
                <span className="inline-flex shrink-0 cursor-help items-center gap-1.5">
                  <Activity className={cn('size-3.5', failing.length ? 'text-amber-500' : 'text-success')} />
                  {statNames.length} sources · {withMatches} me jobs · {failing.length ? `${failing.length} me issue` : 'sab theek'}
                </span>
              </TooltipTrigger>
              <TooltipContent className="max-w-sm">
                {failing.length
                  ? failing.slice(0, 12).map(n => (
                      <div key={n}>
                        <b>{n}</b>: {(stats[n].error ?? '').slice(0, 90)}
                      </div>
                    ))
                  : 'Saare sources theek chal rahe hain'}
                {failing.length > 12 && <div>…aur {failing.length - 12}</div>}
              </TooltipContent>
            </Tooltip>
          )}
        </div>
      </footer>
    </div>
  )
}
