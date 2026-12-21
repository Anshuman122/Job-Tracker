# Job Tracker

Personal job tracker. Tumhari target companies ke **official career pages** (har 15 minute), **job portals** jaise LinkedIn, Indeed, Naukri, Glassdoor (har 2 ghante) aur **hiring posts** (Telegram job channels, Hacker News, har ghante) check karta hai. Tumhare role se match hone wale jobs ek dashboard pe dikhata hai aur naye jobs ka **Telegram alert** bhejta hai. Kharcha: ₹0.

```
companies.yaml + profile.yaml
        │
        ▼
GitHub Actions ─┬─ careers.yml (har 15 min) ──┐
                ├─ portals.yml (har 2 ghante) ─┼─► data/jobs.json ──► Dashboard (Render static site)
                └─ posts.yml   (har ghante) ───┘        │              [Apply →] job page  [Post ↗]
PC (Task Scheduler): LinkedIn + Glassdoor ──────────────┤
                                                        └──► Telegram alert (naye jobs)
```

## Kya support hai

| Hiring system | Example URL | Status |
| --- | --- | --- |
| Greenhouse | `boards.greenhouse.io/groww` | ✅ |
| Lever | `jobs.lever.co/cred` | ✅ |
| Ashby | `jobs.ashbyhq.com/sarvam` | ✅ |
| SmartRecruiters | `jobs.smartrecruiters.com/BoschGroup` | ✅ |
| Workday | `nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite` | ✅ |
| Custom career sites | `careers.infosys.com` | ⏳ next phase |

| Hiring posts | Status |
| --- | --- |
| Telegram job channels (public) | ✅ `t.me/s/<channel>` web preview, bina login |
| Hacker News "Who is hiring?" | ✅ monthly thread, free API |
| Reddit | ❌ bina login har request block (403/429) |
| LinkedIn posts | ❌ post search ke liye login chahiye |

Posts free-text hote hain, isliye company / role / location post ke text se nikale jaate hain ("Role: ...", "X is hiring for ..."). Post me kahin bhi role ho to match hota hai; exclude words sirf title pe lagte hain. Dashboard pe **Apply →** post ke andar wala apply link kholta hai aur **Post ↗** original post. Posts `posts.keep_days` din tak rehte hain; ek hi job kai channels me repost ho to ek hi dikhta hai.

| Job portal | Status |
| --- | --- |
| Indeed | ✅ sabse reliable |
| Naukri | ✅ |
| Glassdoor | ⚠️ GitHub se block (403); tumhare PC se chalta hai (setup step 4) |
| LinkedIn | ⚠️ GitHub se block; tumhare PC se chalta hai (setup step 4), kabhi-kabhi wahan bhi 429 |
| Google Jobs | ❌ abhi data nahi de raha |

Portals [JobSpy](https://github.com/speedyapply/JobSpy) se bina login padhe jaate hain. Har search sirf pichhle `hours_old` ghante ke jobs laati hai, isliye portal jobs dashboard pe `keep_days` din tak rehte hain. Same job career page aur portal dono pe ho to sirf career page wala dikhta hai. Do portals pe ho to ek hi dikhta hai (LinkedIn > Naukri > Indeed > Glassdoor).

## Experience filter

Har job kitna experience maangti hai, ye in jagahon se padha jaata hai (pehla jo mile):

1. Portal / company ka diya hua: Naukri ka "0-2 Yrs", SmartRecruiters ka level (entry / associate / mid-senior).
2. Job description ya post: "2+ years of experience", "Experience: 0-1 yrs", "Freshers", "Batch 2025/2026". Greenhouse aur Workday ki list me description nahi hoti, isliye matching jobs ka detail page ek baar khola jaata hai aur `data/experience.json` me yaad rakha jaata hai.
3. Title: "SDE 2" / "Engineer II" = 2+ saal, "III" = 4+, "Junior" / "Associate" / "New Grad" = fresher, "AVP" / "Senior" = 5+.

`profile.yaml` me `experience: {years: 0, allow_over: 1}` ka matlab: jo job 0 ya 1 saal maangti hai wo dikhegi, 2+ wali hat jaayegi. Jin jobs me experience likha hi nahi, wo dikhti hain (`hide_unknown: true` se chhup jaayengi). Dashboard pe har job pe badge dikhta hai (`Fresher`, `1-3 yrs`, ya `exp ?`), aur "Sirf jinme experience likha hai" checkbox se unknown wali chhupa sakte ho.

## Roz ka use

Sirf do files edit karni hain:

- **`profile.yaml`**: roles, exclude words, locations, remote, max age, `experience:` (tumhara experience), `portals:` (kaunse portals, kahan search karna hai) aur `posts:` (Telegram channels, Hacker News).
- **`companies.yaml`**: company ka naam aur careers URL.

GitHub pe edit karke commit karo, crawler apne aap chal jayega.

Kisi company ka hiring system pata karna ho to:

```bash
python -m crawler detect https://careers.example.com
```

Agar URL se pata na chale (jaise `stripe.com/jobs`), to `companies.yaml` me `ats` aur `slug` khud likho:

```yaml
- name: Stripe
  careers_url: https://stripe.com/jobs
  ats: greenhouse
  slug: stripe
```

Tip: company ke careers page pe kisi job pe click karo. Agar link `boards.greenhouse.io/<slug>`, `jobs.lever.co/<slug>`, `jobs.ashbyhq.com/<slug>` ya `*.myworkdayjobs.com/...` pe jaata hai, to wahi URL `careers_url` me daal do.

## Setup (ek baar)

### 1. Telegram alerts

1. Telegram me **@BotFather** kholo → `/newbot` → naam do → **bot token** copy karo.
2. Apne naye bot ko koi bhi message bhejo (jaise "hi").
3. Browser me kholo: `https://api.telegram.org/bot<TOKEN>/getUpdates` → `"chat":{"id": ...}` wala number = **chat ID**.
4. GitHub repo → **Settings → Secrets and variables → Actions → New repository secret**:
   - `TELEGRAM_BOT_TOKEN` = bot token
   - `TELEGRAM_CHAT_ID` = chat ID
5. (Optional) **Variables** tab me `DASHBOARD_URL` = Render site ka URL, taaki alert me dashboard link aaye.

### 2. GitHub Actions

- Repo → **Actions** tab → workflows enable karo (agar pucha jaaye).
- **Crawl career pages → Run workflow** se turant ek run chala sakte ho.
- Har run ke baad agar jobs badle, bot `data/jobs.json` commit karta hai.

### 3. Dashboard on Render (free)

1. [render.com](https://render.com) pe GitHub se login karo.
2. **New → Static Site** → ye repo chuno.
3. **Publish directory:** `site` · **Build command:** khaali chhodo (ya `echo ok`).
4. Create. Render ek `https://<name>.onrender.com` URL dega.

(Ya **New → Blueprint** chuno, `render.yaml` se sab apne aap set ho jayega.)

Dashboard `data/jobs.json` seedha GitHub se padhta hai, isliye har crawl pe Render redeploy nahi hota.

### 4. LinkedIn + Glassdoor tumhare PC se (optional, ₹0)

GitHub ke servers ko LinkedIn aur Glassdoor block kar dete hain, isliye GitHub sirf Indeed + Naukri crawl karta hai. LinkedIn + Glassdoor ke liye tumhara PC **Windows Task Scheduler** se har 3 ghante crawl karke data GitHub pe push kar sakta hai.

Task Scheduler Windows ka built-in "alarm clock" hai: set time pe program apne aap chala deta hai.

```powershell
# install (har 3 ghante; -EveryHours 2 bhi de sakte ho)
powershell -ExecutionPolicy Bypass -File scripts\windows\install-task.ps1

# abhi turant ek baar chalao
Start-ScheduledTask -TaskPath "\JobTracker\" -TaskName "JobTracker-Portals"

# hatao
powershell -ExecutionPolicy Bypass -File scripts\windows\uninstall-task.ps1
```

- Task tumhare project folder ko nahi chhoota: `%LOCALAPPDATA%\JobTracker\repo` me apni alag copy pe kaam karta hai.
- Sirf tab chalta hai jab tum PC pe logged in ho. PC band/sleep tha to wapas on hote hi chal jaata hai.
- Logs: `%LOCALAPPDATA%\JobTracker\logs\`
- Telegram alerts PC se bhi chahiye to `%LOCALAPPDATA%\JobTracker\secrets.env` banao:
  ```
  TELEGRAM_BOT_TOKEN=...
  TELEGRAM_CHAT_ID=...
  ```

## Local pe chalana

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt

python -m crawler run --dry-run   # sirf dikhao, kuch save mat karo
python -m crawler run --no-notify # crawl + data/jobs.json save
python -m crawler run --only careers   # sirf career pages
python -m crawler run --only portals   # sirf job portals
python -m crawler run --only posts     # sirf hiring posts (Telegram + HN)
python -m crawler telegram-test   # Telegram setup check (env vars chahiye)
python -m pytest -q               # tests

python -m http.server 8000        # phir kholo http://localhost:8000/site/
```

### Dashboard (frontend) badalna

Dashboard ka code `web/` me hai: React + Vite + Tailwind, [shadcn/ui](https://ui.shadcn.com) components (`web/src/components/ui/`) aur [React Bits](https://reactbits.dev) ke animated components (Aurora background, SpotlightCard, CountUp, GradientText, ShinyText in `web/src/components/`). Node 22+ chahiye.

```bash
cd web
npm install
npm run dev        # http://localhost:5173, data/jobs.json local se padhta hai, save karte hi reload
npm run build      # site/ me build (Render yahi folder serve karta hai)
```

`web/` me badlav push karo to GitHub Action (`site.yml`) khud build karke `site/` commit kar deta hai, isliye local build bhool jao to bhi Render pe naya UI aa jaayega. Naya shadcn component: `npx shadcn@latest add <naam>`. Naya React Bits component: `npx shadcn@latest add https://reactbits.dev/r/<Naam>-TS-TW`.

Dashboard pe: `/` dabao to search, stat cards pe click karo to filter, Save / Applied / Hide ke baad toast me **Undo**, upar se light/dark theme.

## Folder structure

```
companies.yaml, profile.yaml   ← tumhari settings
crawler/
  careers/                     ← greenhouse, lever, ashby, smartrecruiters, workday
  portals/                     ← LinkedIn, Indeed, Naukri, Glassdoor (JobSpy)
  posts/                       ← Telegram channels, Hacker News "Who is hiring?"
  dedupe.py                    ← same job alag sources se aaye to ek hi dikhe
  detect.py                    ← URL/page se hiring system pehchanna
  matcher.py                   ← profile se filter (title, location, age)
  store.py                     ← data/jobs.json, naye/closed jobs
  notify.py                    ← Telegram
  run.py, __main__.py          ← CLI
web/                           ← dashboard ka code (React + shadcn/ui + React Bits)
site/                          ← web/ ka build (Render ye serve karta hai, haath se edit mat karo)
data/                          ← jobs.json, detected.json (bot update karta hai)
.github/workflows/careers.yml  ← career pages, har 15 min
.github/workflows/portals.yml  ← Indeed + Naukri, har 2 ghante
.github/workflows/posts.yml    ← hiring posts, har ghante
.github/workflows/site.yml     ← web/ badle to dashboard build karke site/ commit
scripts/windows/               ← LinkedIn + Glassdoor PC se (Task Scheduler)
```

## Rules

- Career pages ke liye official public APIs. Portals sirf bina login ke public search pages se, tumhara account kabhi use nahi hota.
- Har site pe requests ke beech delay; portal block kare to us run me wahin ruk jaata hai.
- Portals ki terms scraping ko mana karti hain: volume kam rakho, sirf personal use.
- Repo me sirf title, company, location, link save hote hain, job description nahi.
- Secrets sirf GitHub Secrets me.
