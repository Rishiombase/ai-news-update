"""Live AI & Data job listings fetcher (Remote worldwide + India high-package roles).

Reads free, unauthenticated public remote job boards (Himalayas, RemoteOK,
Remotive, WorkingNomads) and official company ATS APIs (Greenhouse, Ashby) for
top AI labs, data/cloud platforms, and Indian tech/GCC hubs.

Persists items in data/jobs/items.json and emits site/data/job_listings.json.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

from . import config
from .http import HttpClient
from .textutil import clean_html, parse_iso, summarize, to_utc_iso

log = logging.getLogger(__name__)

JOBS_DIR = config.DATA_DIR / "jobs"
ITEMS_FILE = JOBS_DIR / "items.json"
STATE_FILE = JOBS_DIR / "state.json"

REFRESH_HOURS = 4
MAX_AGE_DAYS = 45
MAX_SITE_ITEMS = 600

# Public ATS boards verified to return Remote and/or India AI/Data openings.
GREENHOUSE_BOARDS = [
    ("anthropic", "Anthropic", True),
    ("databricks", "Databricks", True),
    ("togetherai", "Together AI", True),
    ("snorkelai", "Snorkel AI", True),
    ("fivetran", "Fivetran", True),
    ("rubrik", "Rubrik", True),
    ("zscaler", "Zscaler", True),
    ("groww", "Groww", True),
    ("gitlab", "GitLab", True),
    ("datadog", "Datadog", True),
    ("mongodb", "MongoDB", True),
    ("elastic", "Elastic", True),
    ("stripe", "Stripe", True),
    ("coinbase", "Coinbase", True),
    ("airbnb", "Airbnb", True),
]

ASHBY_BOARDS = [
    ("openai", "OpenAI", True),
    ("perplexity", "Perplexity", True),
    ("cohere", "Cohere", True),
    ("langchain", "LangChain", True),
    ("pinecone", "Pinecone", True),
    ("modal", "Modal", True),
    ("replit", "Replit", True),
    ("sarvam", "Sarvam AI", True),
    ("posthog", "PostHog", True),
    ("supabase", "Supabase", True),
    ("elevenlabs", "ElevenLabs", True),
    ("linear", "Linear", True),
    ("harvey", "Harvey", True),
    ("abridge", "Abridge", True),
    ("writer", "Writer", True),
    ("cognition", "Cognition", True),
]

_INDIA_RE = re.compile(
    r"\b(india|bengaluru|bangalore|hyderabad|pune|mumbai|delhi|new delhi|gurgaon|gurugram|noida|chennai|kolkata|ahmedabad)\b",
    re.I,
)
_REMOTE_RE = re.compile(r"\b(remote|anywhere|worldwide|distributed|work from home|wfh)\b", re.I)
_GLOBAL_REMOTE_RE = re.compile(r"\b(worldwide|anywhere|global|international|all countries|remote\s*-\s*global)\b", re.I)

_AI_DATA_TITLE_RE = re.compile(
    r"\b(ai|a\.i\.|artificial intelligence|machine learning|ml\b|mlops|llmops|agentops|llm|genai|"
    r"generative ai|agentic|agents?|data scientist|data science|data engineer|analytics engineer|"
    r"bi engineer|business intelligence|nlp|computer vision|multimodal|deep learning|rag\b|"
    r"research scientist|research engineer|applied scientist|post[- ]training|fine[- ]tun|"
    r"inference|gpu|cuda|triton|pytorch|vector|ai architect|solution architect|solutions architect|"
    r"forward deployed|ai governance|responsible ai|ai security|ai safety|evals?|evaluation)\b",
    re.I,
)
_NON_TECH_NOISE_RE = re.compile(
    r"\b(account executive|sales development|sdr\b|bdr\b|recruiter|talent acquisition|"
    r"people partner|human resources|hr\b|payroll|accountant|controller|tax\b|paralegal|"
    r"counsel|attorney|copywriter|social media|events manager|office manager|receptionist|"
    r"executive assistant|customer success manager|field marketing|"
    r"speakers needed|help train ai|data labeler|annotator|freelance writer|translation)\b",
    re.I,
)

_FIELD_RULES = [
    ("AI Security, Evals & Governance", re.compile(r"\b(security|red[- ]team|safety|governance|compliance|responsible ai|evals?|evaluation|guardrails?|trust)\b", re.I)),
    ("AI Architecture & Solutions", re.compile(r"\b(architect|forward[- ]deployed|solutions? engineer|field engineer|pre[- ]sales)\b", re.I)),
    ("MLOps, LLMOps & Infra", re.compile(r"\b(mlops|llmops|agentops|inference|serving|kubernetes|k8s|sre|infrastructure|platform|gpu|cuda|triton|distributed systems|compute)\b", re.I)),
    ("AI Research & Fine-Tuning", re.compile(r"\b(research scientist|research engineer|post[- ]training|fine[- ]tun|rlhf|pre[- ]training|foundation model|alignment|distill)\b", re.I)),
    ("Data Engineering & Analytics", re.compile(r"\b(data engineer|analytics engineer|data scientist|data science|lakehouse|spark|databricks|snowflake|dbt|etl|kafka|bi\b|business intelligence|data platform)\b", re.I)),
    ("AI Product & Enablement", re.compile(r"\b(product manager|product lead|program manager|enablement|transformation)\b", re.I)),
]

_SKILL_PATTERNS = [
    ("Python", r"\bpython\b"), ("TypeScript", r"\btypescript\b"), ("PyTorch", r"\bpytorch\b"),
    ("LLM / Agents", r"\b(llms?|agents?|agentic)\b"), ("RAG", r"\brag\b|\bretrieval\b"),
    ("MCP", r"\bmcp\b|model context protocol"), ("Kubernetes", r"\bkubernetes\b|\bk8s\b"),
    ("vLLM / Inference", r"\bvllm\b|\bsglang\b|\binference\b|\btensorrt\b"),
    ("Spark / Databricks", r"\bspark\b|\bdatabricks\b"), ("dbt / Snowflake", r"\bdbt\b|\bsnowflake\b"),
    ("Kafka", r"\bkafka\b"), ("SQL", r"\bsql\b"), ("AWS / GCP / Azure", r"\b(aws|gcp|azure)\b"),
    ("Evals / Safety", r"\b(evals?|evaluation|guardrails?|safety)\b"),
    ("CUDA / GPU", r"\b(cuda|triton|gpus?)\b"),
]
_COMPILED_SKILLS = [(label, re.compile(pat, re.I)) for label, pat in _SKILL_PATTERNS]


def _job_id(key: str) -> str:
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def _classify_field(title: str, tags_text: str) -> str:
    text = f"{title} {tags_text}"
    for field, pat in _FIELD_RULES:
        if pat.search(title):
            return field
    for field, pat in _FIELD_RULES:
        if pat.search(text):
            return field
    return "Agentic & Applied AI"


def _extract_skills(text: str) -> list[str]:
    found = []
    for label, pat in _COMPILED_SKILLS:
        if pat.search(text):
            found.append(label)
        if len(found) == 5:
            break
    return found


def _parse_salary_text(raw: str | None) -> tuple[str, int]:
    if not raw:
        return "", 0
    s = clean_html(raw)
    # Match explicit salary ranges like "$180,000 - $260,000", "$180K - $250K", or "$220k"
    range_pat = r"\$\s*(\d{2,3}(?:,\d{3})+|\d{2,3}\s*[kK])\s*(?:[–—-]|to)\s*\$\s*(\d{2,3}(?:,\d{3})+|\d{2,3}\s*[kK])"
    def _to_usd(tok: str) -> int:
        t = tok.strip().lower().replace(",", "")
        return int(t[:-1]) * 1000 if t.endswith("k") else int(t)

    for m in re.finditer(range_pat, s):
        a, b = _to_usd(m.group(1)), _to_usd(m.group(2))
        lo, hi = min(a, b), max(a, b)
        if 40000 <= hi <= 1500000 and lo >= 30000:
            return f"${round(lo / 1000)}k – ${round(hi / 1000)}k/yr", hi

    single_pat = r"\$\s*(\d{3},\d{3}|\d{3}\s*[kK])\b"
    vals = [_to_usd(m.group(1)) for m in re.finditer(single_pat, s)]
    vals = [v for v in vals if 45000 <= v <= 1500000]
    if vals:
        mx = max(vals)
        mn = min(vals)
        if mn < mx and mn >= 45000:
            return f"${round(mn / 1000)}k – ${round(mx / 1000)}k/yr", mx
        return f"${round(mx / 1000)}k/yr", mx
    return "", 0


def _region_info(location: str, is_remote_flag: bool, loc_restrictions: list[str] | None = None) -> tuple[str | None, bool, str]:
    loc = (location or "").strip()
    rest = " ".join(loc_restrictions or [])
    combined = f"{loc} {rest}".strip()
    is_india = bool(_INDIA_RE.search(combined))
    is_remote = bool(is_remote_flag or _REMOTE_RE.search(loc))
    if not is_india and not is_remote:
        return None, False, ""
    if is_india and is_remote:
        return "india", True, "India · Remote"
    if is_india:
        return "india", False, f"India · {loc or 'On-site / Hybrid'}"
    if not loc or _GLOBAL_REMOTE_RE.search(combined) or (loc_restrictions is not None and len(loc_restrictions) == 0):
        return "remote", True, "Remote · Worldwide / Anywhere"
    return "remote", True, f"Remote · {loc[:48]}"


def _is_relevant_ai_data(title: str, dept: str = "", tags: str = "") -> bool:
    if _NON_TECH_NOISE_RE.search(title):
        return False
    if _AI_DATA_TITLE_RE.search(title):
        return True
    # Allow general "Software Engineer" / "Product" at dedicated AI-native labs if tagged with AI/ML/Data.
    if re.search(r"\b(software engineer|backend engineer|full[- ]stack|staff engineer|principal engineer|security engineer|platform engineer|product designer)\b", title, re.I):
        return bool(_AI_DATA_TITLE_RE.search(f"{dept} {tags}"))
    return False


def _parse_dt(raw: str | int | float | None, now: datetime) -> str:
    if isinstance(raw, (int, float)) and raw > 1e9:
        dt = datetime.fromtimestamp(raw, tz=timezone.utc)
        return to_utc_iso(min(dt, now))
    if isinstance(raw, str) and raw.strip():
        try:
            dt = parse_iso(raw.strip())
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return to_utc_iso(min(dt, now))
        except Exception:
            pass
    return to_utc_iso(now)


def _fetch_greenhouse(http: HttpClient, slug: str, company: str, high_comp: bool, now: datetime) -> list[dict]:
    resp = http.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", params={"content": "true"})
    data = resp.json()
    out = []
    for j in data.get("jobs", []):
        title = (j.get("title") or "").strip()
        loc = ((j.get("location") or {}).get("name") or "").strip()
        dept = " ".join((d.get("name") or "") for d in (j.get("departments") or []) if isinstance(d, dict))
        meta_txt = " ".join(f"{m.get('name') or ''} {m.get('value') or ''}" for m in (j.get("metadata") or []) if isinstance(m, dict))
        is_rem = bool(_REMOTE_RE.search(loc))
        region, rem_flag, work_mode = _region_info(loc, is_rem)
        if not region:
            continue
        desc = clean_html(j.get("content") or "")
        if not _is_relevant_ai_data(title, dept, f"{slug} {desc[:400]}"):
            continue
        url = j.get("absolute_url") or ""
        if not url:
            continue
        sal_str, sal_usd = _parse_salary_text(desc)
        out.append({
            "id": _job_id(f"gh:{slug}:{j.get('id') or url}"),
            "title": title,
            "company": company,
            "location": loc or ("India" if region == "india" else "Remote"),
            "region": region,
            "is_remote": rem_flag,
            "work_mode": work_mode,
            "field": _classify_field(title, f"{dept} {desc[:250]}"),
            "salary": sal_str,
            "salary_usd": sal_usd,
            "high_comp": high_comp or sal_usd >= 120000,
            "source": "Greenhouse",
            "posted": _parse_dt(j.get("updated_at") or j.get("first_published"), now),
            "url": url,
            "summary": summarize(desc, 190),
            "skills": _extract_skills(f"{title} {dept} {desc[:1500]}"),
        })
    return out


def _fetch_ashby(http: HttpClient, slug: str, company: str, high_comp: bool, now: datetime) -> list[dict]:
    resp = http.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}", params={"includeCompensation": "true"})
    data = resp.json()
    out = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        title = (j.get("title") or "").strip()
        loc = (j.get("location") or "").strip()
        sec_locs = [(s.get("location") or "") for s in (j.get("secondaryLocations") or []) if isinstance(s, dict)]
        full_loc = " | ".join([x for x in [loc, *sec_locs] if x])
        dept = f"{j.get('department', '')} {j.get('team', '')}"
        wtype = (j.get("workplaceType") or "").lower()
        is_rem = (wtype == "remote") or bool(_REMOTE_RE.search(full_loc))
        region, rem_flag, work_mode = _region_info(full_loc or loc, is_rem)
        if not region:
            continue
        desc = clean_html(j.get("descriptionHtml") or j.get("descriptionPlain") or "")
        if not _is_relevant_ai_data(title, dept, f"{slug} {desc[:400]}"):
            continue
        url = j.get("applyUrl") or j.get("jobUrl") or ""
        if not url:
            continue
        comp = j.get("compensation") or {}
        comp_sum = comp.get("compensationTierSummary") or comp.get("scrapeableCompensationSalarySummary") or ""
        sal_str, sal_usd = _parse_salary_text(comp_sum or desc)
        out.append({
            "id": _job_id(f"ashby:{slug}:{j.get('id') or url}"),
            "title": title,
            "company": company,
            "location": loc or ("India" if region == "india" else "Remote"),
            "region": region,
            "is_remote": rem_flag,
            "work_mode": work_mode,
            "field": _classify_field(title, f"{dept} {desc[:250]}"),
            "salary": sal_str,
            "salary_usd": sal_usd,
            "high_comp": high_comp or sal_usd >= 120000,
            "source": "Ashby",
            "posted": _parse_dt(j.get("publishedAt"), now),
            "url": url,
            "summary": summarize(desc, 190),
            "skills": _extract_skills(f"{title} {dept} {desc[:1500]}"),
        })
    return out


def _fetch_himalayas(http: HttpClient, now: datetime) -> list[dict]:
    out = []
    for offset in (0, 50):
        resp = http.get("https://himalayas.app/jobs/api", params={"limit": 50, "offset": offset})
        for j in resp.json().get("jobs", []):
            title = (j.get("title") or "").strip()
            cats = " ".join(j.get("categories", []) or [])
            desc = clean_html(j.get("description") or j.get("excerpt") or "")
            if not _is_relevant_ai_data(title, cats, desc[:400]):
                continue
            locs = j.get("locationRestrictions") or []
            region, rem_flag, work_mode = _region_info(", ".join(locs), True, locs)
            if not region:
                continue
            mn, mx = j.get("minSalary") or 0, j.get("maxSalary") or 0
            cur = j.get("currency") or "USD"
            sal_str = ""
            sal_usd = 0
            if mx and cur == "USD" and mx >= 40000:
                sal_str = f"${round(mn / 1000)}k – ${round(mx / 1000)}k/yr" if mn else f"Up to ${round(mx / 1000)}k/yr"
                sal_usd = int(mx)
            url = j.get("applicationLink") or j.get("guid") or ""
            if not url:
                continue
            out.append({
                "id": _job_id(f"him:{url}"),
                "title": title,
                "company": (j.get("companyName") or "Remote Company").strip(),
                "location": ", ".join(locs) if locs else "Worldwide",
                "region": region,
                "is_remote": rem_flag,
                "work_mode": work_mode,
                "field": _classify_field(title, f"{cats} {desc[:250]}"),
                "salary": sal_str,
                "salary_usd": sal_usd,
                "high_comp": sal_usd >= 120000,
                "source": "Himalayas",
                "posted": _parse_dt(j.get("pubDate"), now),
                "url": url,
                "summary": summarize(j.get("excerpt") or desc, 190),
                "skills": _extract_skills(f"{title} {cats} {desc[:1200]}"),
            })
    return out


def _fetch_remoteok(http: HttpClient, now: datetime) -> list[dict]:
    resp = http.get("https://remoteok.com/api")
    rows = resp.json()
    out = []
    for j in rows[1:] if isinstance(rows, list) else []:
        if not isinstance(j, dict):
            continue
        title = (j.get("position") or "").strip()
        tags = " ".join(j.get("tags") or [])
        desc = clean_html(j.get("description") or "")
        if not _is_relevant_ai_data(title, tags, desc[:400]):
            continue
        loc = (j.get("location") or "Worldwide").strip()
        region, rem_flag, work_mode = _region_info(loc, True)
        if not region:
            continue
        mn, mx = j.get("salary_min") or 0, j.get("salary_max") or 0
        sal_str = f"${round(mn / 1000)}k – ${round(mx / 1000)}k/yr" if (mx and mx >= 40000) else ""
        sal_usd = int(mx) if (mx and mx >= 40000) else 0
        url = j.get("apply_url") or j.get("url") or ""
        if not url:
            continue
        out.append({
            "id": _job_id(f"rok:{j.get('id') or url}"),
            "title": title,
            "company": (j.get("company") or "Remote Team").strip(),
            "location": loc,
            "region": region,
            "is_remote": rem_flag,
            "work_mode": work_mode,
            "field": _classify_field(title, f"{tags} {desc[:250]}"),
            "salary": sal_str,
            "salary_usd": sal_usd,
            "high_comp": sal_usd >= 120000,
            "source": "RemoteOK",
            "posted": _parse_dt(j.get("date") or j.get("epoch"), now),
            "url": url,
            "summary": summarize(desc, 190),
            "skills": _extract_skills(f"{title} {tags} {desc[:1200]}"),
        })
    return out


def _fetch_remotive(http: HttpClient, now: datetime) -> list[dict]:
    out = []
    for cat in ("software-dev", "data", "ai-ml"):
        try:
            resp = http.get("https://remotive.com/api/remote-jobs", params={"category": cat, "limit": 40})
        except Exception:
            continue
        for j in resp.json().get("jobs", []):
            title = (j.get("title") or "").strip()
            tags = " ".join(j.get("tags") or [])
            desc = clean_html(j.get("description") or "")
            if not _is_relevant_ai_data(title, tags, desc[:400]):
                continue
            loc = (j.get("candidate_required_location") or "Worldwide").strip()
            region, rem_flag, work_mode = _region_info(loc, True)
            if not region:
                continue
            sal_str, sal_usd = _parse_salary_text(j.get("salary"))
            url = j.get("url") or ""
            if not url:
                continue
            out.append({
                "id": _job_id(f"rem:{j.get('id') or url}"),
                "title": title,
                "company": (j.get("company_name") or "Remote Company").strip(),
                "location": loc,
                "region": region,
                "is_remote": rem_flag,
                "work_mode": work_mode,
                "field": _classify_field(title, f"{tags} {desc[:250]}"),
                "salary": sal_str,
                "salary_usd": sal_usd,
                "high_comp": sal_usd >= 120000,
                "source": "Remotive",
                "posted": _parse_dt(j.get("publication_date"), now),
                "url": url,
                "summary": summarize(desc, 190),
                "skills": _extract_skills(f"{title} {tags} {desc[:1200]}"),
            })
    return out


def _fetch_workingnomads(http: HttpClient, now: datetime) -> list[dict]:
    resp = http.get("https://www.workingnomads.com/api/exposed_jobs/")
    out = []
    for j in resp.json():
        title = (j.get("title") or "").strip()
        tags = f"{j.get('category_name', '')} {j.get('tags', '')}"
        desc = clean_html(j.get("description") or "")
        if not _is_relevant_ai_data(title, tags, desc[:400]):
            continue
        loc = (j.get("location") or "Worldwide").strip()
        region, rem_flag, work_mode = _region_info(loc, True)
        if not region:
            continue
        url = j.get("url") or ""
        if not url:
            continue
        sal_str, sal_usd = _parse_salary_text(desc)
        out.append({
            "id": _job_id(f"wn:{url}"),
            "title": title,
            "company": (j.get("company_name") or "Remote Company").strip(),
            "location": loc,
            "region": region,
            "is_remote": rem_flag,
            "work_mode": work_mode,
            "field": _classify_field(title, f"{tags} {desc[:250]}"),
            "salary": sal_str,
            "salary_usd": sal_usd,
            "high_comp": sal_usd >= 120000,
            "source": "WorkingNomads",
            "posted": _parse_dt(j.get("pub_date"), now),
            "url": url,
            "summary": summarize(desc, 190),
            "skills": _extract_skills(f"{title} {tags} {desc[:1200]}"),
        })
    return out


def load_items() -> list[dict]:
    if not ITEMS_FILE.exists():
        return []
    try:
        data = json.loads(ITEMS_FILE.read_text())
        return data if isinstance(data, list) else []
    except Exception:
        return []


def load_state() -> dict:
    if not STATE_FILE.exists():
        return {}
    try:
        return json.loads(STATE_FILE.read_text())
    except Exception:
        return {}


def refresh(now: datetime, force: bool = False) -> bool:
    """Fetch fresh Remote and India AI/Data job listings if due."""
    state = load_state()
    if not force and state.get("last_fetch") and ITEMS_FILE.exists():
        age_h = (now - parse_iso(state["last_fetch"])).total_seconds() / 3600
        if age_h < REFRESH_HOURS:
            return False

    http = HttpClient()
    tasks = []
    for slug, company, hc in GREENHOUSE_BOARDS:
        tasks.append((f"gh:{slug}", lambda s=slug, c=company, h=hc: _fetch_greenhouse(http, s, c, h, now)))
    for slug, company, hc in ASHBY_BOARDS:
        tasks.append((f"ashby:{slug}", lambda s=slug, c=company, h=hc: _fetch_ashby(http, s, c, h, now)))
    tasks.append(("himalayas", lambda: _fetch_himalayas(http, now)))
    tasks.append(("remoteok", lambda: _fetch_remoteok(http, now)))
    tasks.append(("remotive", lambda: _fetch_remotive(http, now)))
    tasks.append(("workingnomads", lambda: _fetch_workingnomads(http, now)))

    collected: list[dict] = []
    ok_sources = 0
    with ThreadPoolExecutor(max_workers=10) as pool:
        futs = {pool.submit(fn): name for name, fn in tasks}
        for fut in as_completed(futs):
            name = futs[fut]
            try:
                rows = fut.result()
                collected.extend(rows)
                ok_sources += 1
            except Exception as exc:
                log.debug("jobs board %s failed: %s", name, exc)

    if not collected and ITEMS_FILE.exists():
        log.warning("jobs: all fetches returned empty; keeping previous listings")
        return False

    cutoff = now - timedelta(days=MAX_AGE_DAYS)
    dedup: dict[str, dict] = {}
    for item in collected:
        if parse_iso(item["posted"]) < cutoff:
            continue
        key = f"{item['company'].lower()}::{item['title'].lower()}::{item['region']}"
        prev = dedup.get(key)
        if prev is None or (item["salary_usd"] > prev["salary_usd"]) or (item["posted"] > prev["posted"] and item["salary_usd"] == prev["salary_usd"]):
            dedup[key] = item

    items = sorted(dedup.values(), key=lambda x: (x["posted"], x["high_comp"], x["salary_usd"]), reverse=True)
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    ITEMS_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=1))
    STATE_FILE.write_text(json.dumps({
        "last_fetch": to_utc_iso(now),
        "sources_ok": ok_sources,
        "sources_total": len(tasks),
        "count": len(items),
    }, indent=1))
    log.info("jobs: %d active Remote/India AI & Data listings from %d/%d boards", len(items), ok_sources, len(tasks))
    return True


def site_payload(now: datetime) -> dict:
    """Build site/data/job_listings.json for the live Jobs Portal."""
    items = load_items()[:MAX_SITE_ITEMS]
    state = load_state()
    remote_count = sum(1 for x in items if x.get("is_remote"))
    india_count = sum(1 for x in items if x.get("region") == "india")
    salary_count = sum(1 for x in items if x.get("salary"))
    week_cut = now - timedelta(days=7)
    week_count = sum(1 for x in items if parse_iso(x["posted"]) >= week_cut)
    companies = sorted({x["company"] for x in items})
    return {
        "generated": to_utc_iso(now),
        "last_fetch": state.get("last_fetch") or to_utc_iso(now),
        "stats": {
            "total": len(items),
            "remote": remote_count,
            "india": india_count,
            "with_salary": salary_count,
            "this_week": week_count,
            "companies": len(companies),
        },
        "items": items,
    }
