# Plan: apni careers site wali companies ko crawl karna

Abhi crawler 5 hiring systems padhta hai: Greenhouse, Lever, Ashby, SmartRecruiters aur Workday.
Kai badi companies (Amazon, Microsoft, Google, JPMorgan, Qualcomm, TCS…) inme se kisi pe nahi hain.
Ye plan batata hai ki unhe ek-ek karke kaise add karenge.

## Rules (har adapter pe lagu)

- **₹0:** sirf free aur bina login wale public endpoints. Koi paid API ya proxy nahi.
- **Sirf wahi jo browser me bina login ke dikhta hai.** Captcha ya bot-block aaye to us company ko chhod do. Use bypass nahi karna.
- **Dheere chalana:** `crawler/http.py` ka throttle use karo. Ek host pe ek baar me ek hi request jaaye.
- **Kahan chalega:** pehle GitHub Actions pe test karo. Agar wahan 403/429 aaye (jaise Workday me aaya tha), to us system ko PC wale task me daal do (`--skip-ats` / `--ats`).
- **Pattern same rahega:** har system ki ek file `crawler/careers/<naam>.py`, jisme `fetch(company, profile) -> list[Job]` ho. Wo `ADAPTERS` me register hogi, aur `detect.py` me us system ka URL regex add hoga.

## Phases

Order is hisaab se rakha hai: sabse kam mehnat me sabse zyada fresher-friendly India jobs.

### Phase 1: Amazon aur Microsoft (custom API, aasaan)

| Company | Kya check karna hai |
| --- | --- |
| Amazon | amazon.jobs ka search JSON endpoint. India location aur pagination ka filter. |
| Microsoft | jobs.careers.microsoft.com ka search API. India filter aur pagination. |

- Dono single-company adapters hain. `ats: amazon` / `ats: microsoft`, aur slug ki zaroorat nahi.
- Dono me jobs hazaaron me hain. Server pe India location ka filter lagao, saari jobs mat kheencho.

### Phase 2: Eightfold (ek adapter, kai companies)

- **Companies:** Qualcomm, American Express, Netflix, Vodafone, Starbucks (verify karni hain).
- `<tenant>.eightfold.ai` / careers site ka `api/apply/v2/jobs` JSON endpoint.
- Slug = tenant + domain.

### Phase 3: Oracle HCM / Oracle Recruiting Cloud (ek adapter, kai companies)

- **Companies:** JPMorgan Chase, Oracle, aur Oracle Cloud wale baaki banks/MNCs.
- `*.fa.*.oraclecloud.com` ka `recruitingCEJobRequisitions` REST endpoint.
- Slug = host + site number.

### Phase 4: Apple, Uber, Atlassian (custom, medium)

- Har ek ka public JSON endpoint dhoondhna hai.
- Jiska JSON na mile, use Phase 6 ke saath rakho.

### Phase 5: SAP SuccessFactors

- **Companies:** SAP, Siemens, Wipro, aur kai IT services companies.
- Pehle dekho ki RSS/XML feed milti hai ya nahi. Nahi mile to HTML parse karna padega, aur wo kabhi bhi toot sakta hai.

### Phase 6: Bilkul custom sites (har company alag)

- **Companies:** Google, Meta, Goldman Sachs, Flipkart, TCS, Infosys, HCL, GlobalLogic, Zerodha, PhonePe, Zepto, Myntra, DE Shaw.
- Sirf unhe banao jinki jobs portals (LinkedIn/Naukri) se nahi aa rahi aur jo hamare profile ke liye kaam ki hain.
- Agar site JavaScript ke bina kuch nahi dikhati aur koi API nahi hai, to company skip karo. Headless browser GitHub pe heavy hai.

### Phase 7 (optional): Indian HR systems (Darwinbox, Keka, Zoho Recruit)

- Pichhle probe me ye sites hang ho rahi thi.
- Inhe chhote timeout ke saath sirf PC pe try karenge.

## Har adapter ka checklist

1. **API dhoondho.** Browser DevTools (Network tab) me careers search ki request dekho. Endpoint, params, pagination aur India filter note karo.
2. **Probe karo.** Scratchpad script se 2–3 requests bhejo. Total jobs, India jobs aur response ka format confirm karo. Koi login, cookie ya captcha nahi hona chahiye.
3. **Adapter likho.** `crawler/careers/<naam>.py` me fields map karo: `uid`, `title`, `location`, `url`, `posted_at`, `remote`, `text`. Agar list me description nahi hai to `DETAILS` me `description()` add karo.
4. **Register karo.** `ADAPTERS` me entry daalo, `detect.py` me regex add karo, aur `companies.yaml` me companies naye section me add karo (purani entries ko nahi chhedna).
5. **Test likho.** `tests/` me ek saved sample response se parsing ka test. Network wala test nahi.
6. **Dry run.** `python -m crawler run --only careers --ats <naam> --dry-run`. Isme 0 failed, sahi company naam, aur matching jobs ke sahi URLs dikhne chahiye.
7. **GitHub vs PC.** Ek run GitHub Actions pe karo. 403/429 aaye to us system ko PC wale task me shift karo.
8. **Commit aur push** karo, phir dashboard pe jobs check karo.

## Ek adapter "done" kab hai

- Saari companies `ok` hain aur 2 lagaatar scheduled runs me 0 failed hain.
- Jobs ke link sahi page kholte hain.
- Ek run ka time careers job ki 20 min limit (GitHub) ya 45 min limit (PC task) ke andar hai.

## Tracker

| # | Adapter | Companies | Status |
| --- | --- | --- | --- |
| 1 | amazon | Amazon | todo |
| 2 | microsoft | Microsoft | todo |
| 3 | eightfold | Qualcomm, Amex, Netflix, Vodafone, Starbucks | todo |
| 4 | oracle | JPMorgan, Oracle, … | todo |
| 5 | apple / uber / atlassian | 3 | todo |
| 6 | successfactors | SAP, Siemens, Wipro, … | todo |
| 7 | custom | Google, Goldman, Flipkart, TCS, … | todo |
| 8 | darwinbox / keka | Indian startups | optional |
