// Data model + helpers for data/jobs.json (written by the Python crawler).

export interface Job {
  uid: string
  company: string
  title: string
  location: string
  url: string
  source: string
  posted_at: string | null
  remote: boolean | null
  department: string | null
  first_seen: string | null
  group: string | null
  post_url: string | null
  exp_min: number | null
  exp_max: number | null
  exp_source: string | null
}

export interface SourceStat {
  ats: string | null
  ok: boolean
  fetched?: number
  matched?: number
  too_senior?: number
  error?: string
}

export interface JobsFile {
  updated_at: string
  count: number
  companies: Record<string, SourceStat>
  jobs: Job[]
}

const LOCAL_HOSTS = ['localhost', '127.0.0.1', '']

// Locally (vite dev, or python -m http.server from the repo root) read the repo's file.
// On Render read it straight from GitHub, so new jobs show up without a redeploy.
export const DATA_URL = LOCAL_HOSTS.includes(location.hostname)
  ? '../data/jobs.json'
  : 'https://raw.githubusercontent.com/Anshuman122/Job-Tracker/main/data/jobs.json'

export async function fetchJobs(signal?: AbortSignal): Promise<JobsFile> {
  const sep = DATA_URL.includes('?') ? '&' : '?'
  const res = await fetch(`${DATA_URL}${sep}t=${Date.now()}`, { cache: 'no-store', signal })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const data = (await res.json()) as JobsFile
  data.jobs = data.jobs ?? []
  data.companies = data.companies ?? {}
  return data
}

export const PORTALS = ['linkedin', 'indeed', 'naukri', 'glassdoor', 'google']
export const POSTS = ['telegram', 'hackernews']
export const isPortal = (j: Job) => PORTALS.includes(j.source)
export const isPost = (j: Job) => POSTS.includes(j.source)
export const isOfficial = (j: Job) => !isPortal(j) && !isPost(j)

export const SOURCE_NAMES: Record<string, string> = {
  linkedin: 'LinkedIn',
  indeed: 'Indeed',
  naukri: 'Naukri',
  glassdoor: 'Glassdoor',
  google: 'Google Jobs',
  telegram: 'Telegram',
  hackernews: 'Hacker News',
  greenhouse: 'Greenhouse',
  lever: 'Lever',
  ashby: 'Ashby',
  smartrecruiters: 'SmartRecruiters',
  workday: 'Workday',
}

const DAY = 24 * 60 * 60 * 1000

export function isNew(j: Job, now = Date.now()) {
  const t = Date.parse(j.first_seen ?? '')
  return !Number.isNaN(t) && now - t < DAY
}

export const hasExp = (j: Job) => j.exp_min !== null && j.exp_min !== undefined
export const isFresher = (j: Job) => hasExp(j) && j.exp_min === 0

export function expLabel(j: Job): string | null {
  if (!hasExp(j)) return null
  const lo = j.exp_min as number
  const hi = j.exp_max
  if (lo === 0 && (hi === null || hi <= 1)) return 'Fresher'
  return hi !== null ? `${lo}–${hi} yrs` : `${lo}+ yrs`
}

export const EXP_FROM: Record<string, string> = {
  range: 'portal ne bataya',
  level: 'company ka level',
  text: 'job description se',
  title: 'title se',
}

export function ago(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return ''
  const t = Date.parse(iso)
  if (Number.isNaN(t)) return ''
  const mins = Math.floor((now - t) / 60000)
  if (mins < 1) return 'abhi'
  if (mins < 60) return `${mins} min pehle`
  const hours = Math.floor(mins / 60)
  if (hours < 24) return `${hours} ghante pehle`
  const days = Math.floor(hours / 24)
  if (days === 1) return 'kal'
  if (days < 30) return `${days} din pehle`
  return `${Math.floor(days / 30)} mahine pehle`
}

export function postedLabel(iso: string | null): string {
  if (!iso) return ''
  const t = Date.parse(iso)
  if (Number.isNaN(t)) return ''
  const days = Math.floor((Date.now() - t) / DAY)
  if (days <= 0) return 'aaj'
  if (days === 1) return 'kal'
  return ago(iso)
}

export function safeUrl(url: string | null | undefined): string {
  return url && /^https?:\/\//i.test(url) ? url : '#'
}

// A stable, pleasant hue per company for its avatar.
export function companyHue(name: string): number {
  let h = 0
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) >>> 0
  return h % 360
}

export function initials(name: string): string {
  const words = name.replace(/^@/, '').split(/[\s\-_.&]+/).filter(Boolean)
  const letters = words.length > 1 ? words[0][0] + words[1][0] : (words[0] ?? '?').slice(0, 2)
  return letters.toUpperCase()
}
