# Job Tracker

Personal job tracker. Tumhari target companies ke **official career pages** har 15 minute check karta hai, tumhare role se match hone wale jobs ek dashboard pe dikhata hai, aur naye jobs ka **Telegram alert** bhejta hai. Kharcha: ₹0.

```
companies.yaml + profile.yaml
        │
        ▼
GitHub Actions (har 15 min) ──► data/jobs.json ──► Dashboard (Render static site)
        │                                            [Apply →] official job page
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
| Job portals (LinkedIn, Indeed, Naukri…) | | ⏳ next phase |
| Hiring posts (Telegram, Reddit, HN) | | ⏳ next phase |

## Roz ka use

Sirf do files edit karni hain:

- **`profile.yaml`**: roles, exclude words, locations, remote, max age.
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

## Local pe chalana

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt

python -m crawler run --dry-run   # sirf dikhao, kuch save mat karo
python -m crawler run --no-notify # crawl + data/jobs.json save
python -m crawler telegram-test   # Telegram setup check (env vars chahiye)
python -m pytest -q               # tests

python -m http.server 8000        # phir kholo http://localhost:8000/site/
```

## Folder structure

```
companies.yaml, profile.yaml   ← tumhari settings
crawler/
  careers/                     ← greenhouse, lever, ashby, smartrecruiters, workday
  detect.py                    ← URL/page se hiring system pehchanna
  matcher.py                   ← profile se filter (title, location, age)
  store.py                     ← data/jobs.json, naye/closed jobs
  notify.py                    ← Telegram
  run.py, __main__.py          ← CLI
site/                          ← dashboard (HTML/CSS/JS)
data/                          ← jobs.json, detected.json (bot update karta hai)
.github/workflows/careers.yml  ← schedule
```

## Rules

- Sirf official public APIs / career pages. Kisi site pe login nahi.
- Har site pe requests ke beech delay.
- Repo me sirf title, company, location, link save hote hain, job description nahi.
- Secrets sirf GitHub Secrets me.
