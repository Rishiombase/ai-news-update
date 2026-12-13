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
MAX_AGE_DAYS = 90
MAX_SITE_ITEMS = 1200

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
    ("canonical", "Canonical", True),
    ("inmobi", "InMobi", True),
    ("druva", "Druva", True),
    ("celonis", "Celonis", True),
    ("okta", "Okta", True),
    ("twilio", "Twilio", True),
    ("samsara", "Samsara", True),
    ("mixpanel", "Mixpanel", True),
    ("cockroachlabs", "Cockroach Labs", True),
    ("purestorage", "Pure Storage", True),
    ("highradius", "HighRadius", True),
    ("zenoti", "Zenoti", True),
    ("commerceiq", "CommerceIQ", True),
    ("observeai", "Observe.AI", True),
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
    ("composio", "Composio", True),
    ("deepgram", "Deepgram", True),
    ("zapier", "Zapier", True),
    ("temporal", "Temporal", True),
    ("anyscale", "Anyscale", True),
]

_INDIA_RE = re.compile(
    r"\b(india|bengaluru|bangalore|hyderabad|pune|mumbai|delhi|new delhi|gurgaon|gurugram|noida|chennai|kolkata|ahmedabad)\b",
    re.I,
)
_REMOTE_RE = re.compile(r"\b(remote|anywhere|worldwide|distributed|work from home|wfh)\b", re.I)
_GLOBAL_REMOTE_RE = re.compile(r"\b(worldwide|anywhere|global|international|all countries|apac|asia)\b", re.I)
_EXCLUDED_LOC_RE = re.compile(
    r"\b(united states|usa|u\.s\.|us only|north america|americas|amer\b|canada|latam|"
    r"brazil|mexico|argentina|chile|colombia|emea|europe|eu\b|united kingdom|uk\b|"
    r"england|germany|france|spain|poland|netherlands|ireland|australia|new zealand|"
    r"singapore|japan|korea|au\b|nz\b|sg\b|anz\b|california|new york|texas|washington|seattle|austin|"
    r"chicago|boston|san francisco|mountain view|london|paris|munich|berlin|toronto|dublin)\b",
    re.I,
)
_EXCLUDED_DESC_RE = re.compile(
    r"(must be (?:located|based|residing|authorized to work) in (?:the )?(?:united states|u\.s\.|us\b|canada|uk|europe|eu\b|emea|north america)|"
    r"u\.?s\.? (?:citizenship|citizen|work authorization|residents? only|weekends)|"
    r"us\s*-\s*remote eligible|live in a state where|"
    r"only open to (?:us|u\.s\.|canada|uk|europe|emea) candidates|"
    r"must have (?:us|u\.s\.|uk|eu|canadian) work authorization)",
    re.I,
)

_AI_DATA_TITLE_RE = re.compile(
    r"\b(ai|a\.i\.|artificial intelligence|machine learning|ml\b|mlops|llmops|agentops|llm|genai|"
    r"generative ai|agentic|(?:ai|ml|llm|autonomous|multi)[- ]agents?|data scientist|data science|"
    r"data engineer|analytics engineer|bi engineer|business intelligence|nlp|computer vision|"
    r"multimodal|deep learning|rag\b|research scientist|research engineer|applied scientist|"
    r"post[- ]training|fine[- ]tun|inference|gpu|cuda|triton|pytorch|vector|ai architect|"
    r"solution architect|solutions architect|forward deployed|ai governance|responsible ai|"
    r"ai security|ai safety|evals?|evaluation|ml platform|data platform|finops data)\b",
    re.I,
)
_AI_NATIVE_SLUGS = {
    "anthropic", "openai", "perplexity", "cohere", "langchain", "pinecone", "modal",
    "sarvam", "togetherai", "snorkelai", "composio", "deepgram", "anyscale",
    "cognition", "elevenlabs", "harvey", "abridge", "writer", "databricks",
}
_NON_TECH_NOISE_RE = re.compile(
    r"\b(account executive|sales development|sdr\b|bdr\b|recruiter|talent acquisition|"
    r"people partner|human resources|hr\b|payroll|accountant|controller|tax\b|paralegal|"
    r"counsel|attorney|copywriter|social media|events manager|office manager|receptionist|"
    r"executive assistant|customer success manager|field marketing|"
    r"speakers needed|help train ai|data labeler|annotator|annotation|ai training specialist|"
    r"ai trainer|llm trainer|bilingual evaluator|ai feedback|model trainer|ai tutor|freelance writer|translation)\b",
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


def _region_info(
    location: str,
    is_remote_flag: bool,
    loc_restrictions: list[str] | None = None,
    title: str = "",
    desc: str = "",
) -> tuple[str | None, bool, str]:
    """Return (region, is_remote, work_mode) ONLY for India jobs or Remote jobs open to India."""
    loc = (location or "").strip()
    rest = " ".join(loc_restrictions or [])
    combined = f"{loc} {rest}".strip()
    is_india = bool(_INDIA_RE.search(combined))
    is_remote = bool(is_remote_flag or _REMOTE_RE.search(loc))
    if is_india:
        return ("india", is_remote, "India · Remote" if is_remote else f"India · {loc or 'On-site / Hybrid'}")
    if not is_remote:
        return None, False, ""

    # Remote outside explicit India mention: require explicit Worldwide/Anywhere/Global/APAC/Asia signal
    # (bare "Remote" without global/APAC wording is usually US-only in ATS boards)
    # and must NOT restrict to US/EMEA/Europe/UK/LATAM/specific non-India countries.
    has_explicit_global = bool(_GLOBAL_REMOTE_RE.search(combined))
    if not has_explicit_global:
        return None, False, ""
    if loc_restrictions is not None and len(loc_restrictions) > 0:
        if _EXCLUDED_LOC_RE.search(rest) and not _GLOBAL_REMOTE_RE.search(rest):
            return None, False, ""
    if _EXCLUDED_LOC_RE.search(f"{loc} {title}"):
        return None, False, ""
    if desc and _EXCLUDED_DESC_RE.search(desc):
        return None, False, ""
    if re.search(r"\bapac\b|\basia\b", combined, re.I):
        return "remote", True, "Remote · APAC (India Eligible)"
    return "remote", True, "Remote · Worldwide (India Eligible)"


def _is_relevant_ai_data(title: str, dept: str = "", tags: str = "", ai_native: bool = False) -> bool:
    if _NON_TECH_NOISE_RE.search(title):
        return False
    if _AI_DATA_TITLE_RE.search(title):
        return True
    if _AI_DATA_TITLE_RE.search(dept):
        return bool(re.search(r"\b(software|backend|full[- ]stack|staff|principal|security|platform|systems|engineer|developer)\b", title, re.I))
    if ai_native and re.search(r"\b(software engineer|backend engineer|full[- ]stack|staff engineer|principal engineer|security engineer|platform engineer|systems engineer)\b", title, re.I):
        return True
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
        desc = clean_html(j.get("content") or "")
        region, rem_flag, work_mode = _region_info(loc, is_rem, title=title, desc=desc)
        if not region:
            continue
        if not _is_relevant_ai_data(title, dept, "", ai_native=(slug in _AI_NATIVE_SLUGS)):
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
        desc = clean_html(j.get("descriptionHtml") or j.get("descriptionPlain") or "")
        region, rem_flag, work_mode = _region_info(full_loc or loc, is_rem, title=title, desc=desc)
        if not region:
            continue
        if not _is_relevant_ai_data(title, dept, "", ai_native=(slug in _AI_NATIVE_SLUGS)):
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


def _parse_himalayas_row(j: dict, now: datetime) -> dict | None:
    title = (j.get("title") or "").strip()
    cats = " ".join(j.get("categories", []) or [])
    desc = clean_html(j.get("description") or j.get("excerpt") or "")
    if not _is_relevant_ai_data(title, cats, desc[:400]):
        return None
    locs = j.get("locationRestrictions") or []
    region, rem_flag, work_mode = _region_info(", ".join(locs), True, locs, title=title, desc=desc)
    if not region:
        return None
    mn, mx = j.get("minSalary") or 0, j.get("maxSalary") or 0
    cur = j.get("currency") or "USD"
    sal_str = ""
    sal_usd = 0
    if mx and cur == "USD" and mx >= 40000:
        sal_str = f"${round(mn / 1000)}k – ${round(mx / 1000)}k/yr" if mn else f"Up to ${round(mx / 1000)}k/yr"
        sal_usd = int(mx)
    else:
        sal_str, sal_usd = _parse_salary_text(desc)
    url = j.get("applicationLink") or j.get("guid") or ""
    if not url:
        return None
    return {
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
    }


def _fetch_himalayas(http: HttpClient, now: datetime) -> list[dict]:
    out = []
    seen_urls: set[str] = set()
    queries = [("https://himalayas.app/jobs/api", {"limit": 50, "offset": off}) for off in (0, 50)]
    for q in ("AI", "Machine Learning", "Data Engineer", "Data Scientist", "MLOps", "LLM"):
        for page in (1, 2):
            queries.append(("https://himalayas.app/jobs/api/search", {"q": q, "country": "IN", "page": page}))
        queries.append(("https://himalayas.app/jobs/api/search", {"q": q, "worldwide": "true", "page": 1}))

    for endpoint, params in queries:
        try:
            resp = http.get(endpoint, params=params)
            jobs = resp.json().get("jobs", [])
        except Exception:
            continue
        for j in jobs:
            row = _parse_himalayas_row(j, now)
            if not row or row["url"] in seen_urls:
                continue
            seen_urls.add(row["url"])
            out.append(row)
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
        region, rem_flag, work_mode = _region_info(loc, True, title=title, desc=desc)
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
            region, rem_flag, work_mode = _region_info(loc, True, title=title, desc=desc)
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
        region, rem_flag, work_mode = _region_info(loc, True, title=title, desc=desc)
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


def _fetch_jobicy(http: HttpClient, now: datetime) -> list[dict]:
    out = []
    for geo in ("anywhere", "apac"):
        try:
            resp = http.get("https://jobicy.com/api/v2/remote-jobs", params={"count": 50, "geo": geo})
        except Exception:
            continue
        for j in resp.json().get("jobs", []):
            title = (j.get("jobTitle") or "").strip()
            tags = " ".join(j.get("jobIndustry") or [])
            desc = clean_html(j.get("jobDescription") or j.get("jobExcerpt") or "")
            if not _is_relevant_ai_data(title, tags, desc[:400]):
                continue
            loc = (j.get("jobGeo") or "Anywhere").strip()
            region, rem_flag, work_mode = _region_info(loc, True, title=title, desc=desc)
            if not region:
                continue
            mn, mx = j.get("salaryMin") or 0, j.get("salaryMax") or 0
            cur = j.get("salaryCurrency") or "USD"
            sal_str, sal_usd = "", 0
            if mx and cur == "USD" and int(mx) >= 40000:
                sal_usd = int(mx)
                sal_str = f"${round(int(mn) / 1000)}k – ${round(sal_usd / 1000)}k/yr" if mn else f"Up to ${round(sal_usd / 1000)}k/yr"
            else:
                sal_str, sal_usd = _parse_salary_text(desc)
            url = j.get("url") or ""
            if not url:
                continue
            out.append({
                "id": _job_id(f"jobicy:{j.get('id') or url}"),
                "title": title,
                "company": (j.get("companyName") or "Remote Company").strip(),
                "location": loc,
                "region": region,
                "is_remote": rem_flag,
                "work_mode": work_mode,
                "field": _classify_field(title, f"{tags} {desc[:250]}"),
                "salary": sal_str,
                "salary_usd": sal_usd,
                "high_comp": sal_usd >= 120000,
                "source": "Jobicy",
                "posted": _parse_dt(j.get("pubDate"), now),
                "url": url,
                "summary": summarize(j.get("jobExcerpt") or desc, 190),
                "skills": _extract_skills(f"{title} {tags} {desc[:1200]}"),
            })
    return out


def _workday_posted_iso(posted_on: str, now: datetime) -> str:
    txt = (posted_on or "").lower()
    days = 20
    if "today" in txt:
        days = 0
    elif "yesterday" in txt:
        days = 1
    elif m := re.search(r"(\d+)\+\s*days", txt):
        days = int(m.group(1)) + 5
    elif m := re.search(r"(\d+)\s*days?", txt):
        days = int(m.group(1))
    return to_utc_iso(now - timedelta(days=days))


def _fetch_salesforce_india(http: HttpClient, now: datetime) -> list[dict]:
    base = "https://salesforce.wd12.myworkdayjobs.com"
    api_url = f"{base}/wday/cxs/salesforce/External_Career_Site/jobs"
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    out = []
    seen_paths: set[str] = set()
    for offset in range(0, 160, 20):
        resp = http.session.post(
            api_url,
            json={"limit": 20, "offset": offset, "searchText": "India", "appliedFacets": {}},
            headers=headers,
            timeout=20,
        )
        resp.raise_for_status()
        rows = resp.json().get("jobPostings") or []
        if not rows:
            break
        for j in rows:
            title = (j.get("title") or "").strip()
            ext_path = (j.get("externalPath") or "").strip()
            if not title or not ext_path or ext_path in seen_paths:
                continue
            seen_paths.add(ext_path)
            loc = (j.get("locationsText") or "").strip()
            path_words = re.sub(r"[/\-_]+", " ", ext_path)
            if not _INDIA_RE.search(f"{loc} {path_words}"):
                continue
            if not _is_relevant_ai_data(title, ai_native=True):
                continue
            is_rem = bool(_REMOTE_RE.search(f"{loc} {title}"))
            display_loc = loc if _INDIA_RE.search(loc) else "India"
            city_m = re.search(r"India\s+([A-Za-z]+)", path_words)
            if display_loc == "India" and city_m and city_m.group(1).lower() not in {"remote", "virtual"}:
                display_loc = f"India · {city_m.group(1)}"
            out.append({
                "id": _job_id(f"wd:salesforce:{ext_path}"),
                "title": title,
                "company": "Salesforce",
                "location": display_loc,
                "region": "india",
                "is_remote": is_rem,
                "work_mode": "India · Remote" if is_rem else f"India · {display_loc}",
                "field": _classify_field(title, ""),
                "salary": "",
                "salary_usd": 0,
                "high_comp": True,
                "source": "Workday",
                "posted": _workday_posted_iso(j.get("postedOn") or "", now),
                "url": f"{base}/en-US/External_Career_Site{ext_path}",
                "summary": f"{title} at Salesforce ({display_loc}). Live role on Salesforce Careers.",
                "skills": _extract_skills(title),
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
    tasks.append(("jobicy", lambda: _fetch_jobicy(http, now)))
    tasks.append(("wd:salesforce", lambda: _fetch_salesforce_india(http, now)))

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
