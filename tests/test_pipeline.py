"""Unit tests for the parts of the pipeline most likely to break silently."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from pipeline import config
from pipeline.classify import Classifier, is_ai_relevant
from pipeline.dedupe import cluster, merge_exact, same_story
from pipeline.embeddings import Embedder
from pipeline.enrich import _candidates, generic_summaries
from pipeline.focus import FocusFilter, usage_tags
from pipeline.newsletter import build_issue, periods
from pipeline.scoring import importance
from pipeline.textutil import article_id, canonical_url, clean_html, summarize, to_utc_iso, tokens

NOW = datetime(2026, 11, 13, 12, tzinfo=timezone.utc)
LEXICON_ONLY = Embedder(enabled=False)


def art(title, source="techcrunch", summary="", days_ago=0.0, kind="news", **extra):
    url = f"https://example.com/{abs(hash((title, source)))}"
    return {"id": article_id(canonical_url(url)), "url": url, "title": title, "summary": summary,
            "source_id": source, "kind": kind, "published": to_utc_iso(NOW - timedelta(days=days_ago)),
            "extra": extra, "coverage": []}


# ------------------------------------------------------------------ text
@pytest.mark.parametrize("a,b", [
    ("https://www.Example.com/post/?utm_source=x&id=3#top", "https://example.com/post?id=3"),
    ("http://arxiv.org/pdf/2611.01234v2", "https://arxiv.org/abs/2611.01234"),
    ("https://arxiv.org/abs/2611.01234v1", "https://arxiv.org/abs/2611.01234"),
])
def test_canonical_url(a, b):
    assert canonical_url(a) == b


def test_clean_html_handles_gt_inside_attributes():
    raw = '<div class="[&>a]:hidden">Back</div><p>Real <b>text</b> &amp; more</p>'
    out = clean_html(raw)
    assert "hidden" not in out and "Real text & more" in out


def test_clean_html_strips_feed_boilerplate():
    assert clean_html("Great news. The post Great news appeared first on Example.") == "Great news."


def test_summarize_respects_sentence_boundaries():
    text = "First sentence is here. Second one follows. " + "Third is very long " * 30
    out = summarize(text, 60)
    assert out == "First sentence is here. Second one follows."


def test_tokens_drop_stopwords_and_plurals():
    assert tokens("OpenAI launches the new models") == ["openai", "launche", "model"]


# ------------------------------------------------------------------ dedupe
def test_same_story_on_rewritten_headline():
    a = set(tokens("Jensen Huang is out at Nvidia — who is Colette Kress, his interim replacement"))
    b = set(tokens("Meet Colette Kress, Nvidia's new interim CEO"))
    idf = {"colette": 4.0, "kres": 4.0, "interim": 3.0, "nvidia": 1.0}
    assert same_story(a, b, emb_sim=0.93, idf=idf)


def test_different_stories_from_same_company_do_not_merge():
    a = set(tokens("OpenAI launches Sora app for Android"))
    b = set(tokens("OpenAI launches GPT-6 with longer context"))
    # Realistic IDF: company names and "launches" are common, product names are rare.
    idf = {"openai": 0.4, "launche": 0.6, "sora": 4.0, "android": 3.5, "app": 1.5, "gpt-6": 3.0,
           "longer": 2.5, "context": 2.5}
    assert not same_story(a, b, emb_sim=0.8, idf=idf)


def test_cluster_promotes_more_authoritative_source():
    store = {}
    press = art("Google introduces Gemini 9 Ultra model", source="techcrunch", days_ago=0.2)
    official = art("Introducing Gemini 9 Ultra model", source="google-ai", days_ago=0.1)
    to_classify, merged = cluster([press, official], store, LEXICON_ONLY)
    assert merged == 1
    assert list(store) == [official["id"]]
    assert [c["source_id"] for c in store[official["id"]]["coverage"]] == ["techcrunch"]


def test_merge_exact_keeps_max_upvotes_and_better_source():
    a = art("Paper", source="arxiv", kind="paper")
    b = dict(art("Paper", source="hf-papers", kind="paper"), extra={"upvotes": 40})
    merged = merge_exact(a, b)
    assert merged["source_id"] == "hf-papers" and merged["extra"]["upvotes"] == 40


# ------------------------------------------------------------------ classification
@pytest.mark.parametrize("title,expected", [
    ("How a bank uses AI agents to automate customer support in production", "enterprise"),
    ("Meta releases open-weights Llama model under Apache 2.0", "open-source"),
    ("New guardrails defend LLM apps against prompt injection and jailbreaks", "security"),
    ("New humanoid robot learns household manipulation tasks", "robotics"),
    ("Multi-agent framework lets AI agents coordinate tool calling", "agents"),
])
def test_lexicon_classification(title, expected):
    a = art(title)
    Classifier(LEXICON_ONLY).classify([a])
    assert expected in a["categories"]


def test_papers_always_tagged_research():
    p = art("Segmentation with vision transformers", source="arxiv", kind="paper", arxiv_category="cs.CV")
    Classifier(LEXICON_ONLY).classify([p])
    assert p["categories"][0] == "computer-vision" and "research" in p["categories"]


def test_ai_relevance_filter():
    assert is_ai_relevant("New GPU boosts LLM inference", "")
    assert not is_ai_relevant("Our new gaming laptop lineup", "Faster displays and better battery life.")


# ------------------------------------------------------------------ enrichment
def test_generic_summaries_detected_per_source():
    items = [art(f"Post {i}", source="anthropic", summary="Anthropic is an AI safety company.") for i in range(2)]
    assert generic_summaries(items)["anthropic"] == {"Anthropic is an AI safety company."}


def test_page_candidates_skip_bylines():
    html = ('<meta property="og:description" content="Short.">'
            '<article><p>Published August 25, 2026 by Someone Important at the Company Blog</p>'
            '<p>' + "This release closes the gap between simulation and real robots with new tools. " * 2 + '</p></article>')
    cands = _candidates(html)
    assert cands and cands[0].startswith("This release closes the gap")


# ------------------------------------------------------------------ scoring & newsletters
def test_coverage_from_other_orgs_raises_importance():
    solo = art("Introducing a new model", source="openai")
    covered = dict(solo, coverage=[{"source_id": "techcrunch"}, {"source_id": "verge"}])
    same_org = dict(art("Introducing a new model", source="google-ai"), coverage=[{"source_id": "deepmind"}])
    assert importance(covered) > importance(solo)
    assert importance(same_org) == importance(dict(same_org, coverage=[]))


def test_periods_only_include_fully_tracked_ranges():
    ps = periods(datetime(2026, 7, 1, tzinfo=timezone.utc), NOW)
    ids = {p["id"] for p in ps}
    assert {"2026-07", "2026-10", "2026-11", "2026-Q3", "2026-Q4"} <= ids
    assert "2026-06" not in ids
    assert next(p for p in ps if p["id"] == "2026-11")["status"] == "in_progress"
    assert next(p for p in ps if p["id"] == "2026-10")["status"] == "final"


def test_build_issue_and_render_pdf(tmp_path):
    from pipeline.pdf_render import render_pdf
    cls = Classifier(LEXICON_ONLY)
    items = [art(f"OpenAI launches tool number {i} for developers", source=s, days_ago=1 + i % 9,
                 summary="A new tool for developers. It ships today with an API.")
             for i, s in enumerate(["openai", "techcrunch", "verge", "anthropic", "deepmind"] * 5)]
    items.append(art("A paper on agents", source="hf-papers", kind="paper", days_ago=2, upvotes=50,
                     summary="We propose agents. Café ünïcode — and emoji 🚀 are handled."))
    cls.classify(items)
    for a in items:
        a["score"] = importance(a)
    period = next(p for p in periods(datetime(2026, 11, 1, tzinfo=timezone.utc), NOW) if p["id"] == "2026-11")
    issue = build_issue(period, items, {"first_run": "2026-11-01T00:00:00Z"}, NOW)
    assert issue and issue["stats"]["stories"] == 25
    assert len({a["source"] for a in issue["top_stories"]}) >= 3  # diversity cap
    research = issue["chapters"][-1]
    assert research["research"] and research["items"][0]["upvotes"] == 50
    assert all(c["advice"] for c in issue["chapters"])
    # Fallback (ReportLab) renderer
    out = tmp_path / "issue.pdf"
    render_pdf(issue, out)
    data = out.read_bytes()
    assert data.startswith(b"%PDF") and b"/URI" in data  # clickable source links present
    # Primary (HTML) layout: one A4 page per section, logo embedded, links to sources
    from pipeline.pdf_html import build_html
    page = build_html(issue)
    assert page.count('class="page') == 2 + len(issue["chapters"]) + 1
    assert "data:image/svg+xml;base64," in page and 'href="https://example.com/' in page
    assert "AIT GLOBAL" not in page.upper()


# ------------------------------------------------------------------ editorial focus
@pytest.mark.parametrize("title,source,expected", [
    ("Jensen Huang resigns as Nvidia CEO amid scandal", "wired", "off"),
    ("Senators launch investigation into AI company's lobbying", "techcrunch", "off"),
    ("AI startup raises $300 million Series D at $5 billion valuation", "techcrunch", "off"),
    ("Meta releases open-weights Llama model with a new API for developers", "techcrunch", "tech"),
    ("How NVIDIA AI agents investigate production failures on the factory floor", "nvidia-dev", "tech"),
])
def test_focus_filter(title, source, expected):
    a = art(title, source=source)
    FocusFilter(LEXICON_ONLY).apply([a])
    assert a["focus"] == expected


def test_papers_are_always_technical():
    p = art("Lawsuit-proof training: a study of court records", source="arxiv", kind="paper")
    FocusFilter(LEXICON_ONLY).apply([p])
    assert p["focus"] == "tech"


def test_usage_tags():
    a = art("Mistral releases open-weights model with an API, now available", summary="")
    assert usage_tags(a) == ["Open source", "API", "Available now"]


def test_quarterly_selection_spreads_across_months():
    from pipeline.newsletter import _spread
    oct_items = [dict(art(f"October story {i}", days_ago=30 + i), score=40.0) for i in range(5)]
    nov_items = [dict(art(f"November story {i}", days_ago=1 + i), score=40.0) for i in range(5)]
    first_four = _spread(oct_items + nov_items)[:4]
    months = {a["published"][:7] for a in first_four}
    assert len(months) == 2, "equal scores must not let the newest month crowd out the others"


# ------------------------------------------------------------------ repos
def _repo(name, stars, days_old, desc="An AI agent framework", **kw):
    created = to_utc_iso(NOW - timedelta(days=days_old))
    return {"full": f"org/{name}", "name": name, "owner": "org", "desc": desc, "stars": stars, "forks": stars // 8,
            "watchers": stars // 150, "created": created, "pushed": to_utc_iso(NOW - timedelta(days=1)),
            "topics": ["ai-agents"], "license": "MIT", "owner_type": "Organization", **kw}


def test_quickstart_extraction_and_cleanup():
    from pipeline.repos import clean_command, quickstart
    readme = "# Tool\n```bash\npip install -r requirements.txt\n```\n```bash\n$ pip install mytool  # latest\n```"
    assert quickstart(readme) == "pip install mytool"
    assert clean_command("curl -LsSf https://astral.sh/uv/install.sh | sh") is None   # installer for another tool
    assert clean_command("docker run -d \\") is None                                    # cut off mid-command


def test_inflated_and_non_ai_repos_are_excluded():
    from pipeline.repos import build_sections, is_ai_project, low_engagement
    fake = _repo("fake", 80000, 40, watchers=60, forks=1500)
    assert low_engagement(fake)
    assert not is_ai_project(_repo("tv-debloat", 500, 40, desc="Debloat your Android TV", topics=["claude-code"]))
    records = {"org/fake": fake, "org/real": _repo("real", 9000, 20)}
    built = build_sections(records, {}, NOW)
    shown = {e["id"] for sec in built["sections"].values() for e in sec}
    assert "org/real" in shown and "org/fake" not in shown


def test_new_repo_growth_and_hidden_gem():
    from pipeline.repos import build_sections
    records = {"org/brand-new": _repo("brand-new", 3000, 3),
               "org/gem": _repo("gem", 800, 120, release={"tag": "v0.9.0", "date": to_utc_iso(NOW - timedelta(days=5))},
                                home="https://example.com", topics=["ai-agents", "rag", "mcp"])}
    built = build_sections(records, {}, NOW)
    trending = built["sections"]["trending"]
    assert trending[0]["id"] == "org/brand-new" and "+3,000 stars this week" in trending[0]["reason"]
    assert [e["id"] for e in built["sections"]["gems"]] == ["org/gem"]


def test_why_it_matters_guard_rails():
    from pipeline.insights import accept
    src = "OpenAI releases GPT-6.2 with a 1M token context window for the API"
    assert accept("Long-context work on 1M tokens becomes practical via the API", src).endswith(".")
    assert accept("Cuts costs by 40% for long documents.", src) is None       # number not in the source
    assert accept("A revolutionary leap for every team.", src) is None         # hype
    assert accept("", src) is None


def test_insights_skip_without_a_configured_service(monkeypatch):
    import pipeline.insights as ins
    monkeypatch.setattr(ins, "ENDPOINT", "")
    assert ins.run({}, {}, NOW) == 0


def test_repo_history_keeps_repos_and_counts_days_once():
    import pipeline.repos as rp
    from pathlib import Path
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        rp.HISTORY_FILE = Path(t) / "history.json"
        recs = {"org/a": _repo("a", 5000, 10), "org/b": _repo("b", 900, 60)}
        sections = {"trending": [{"id": "org/a", "reason": "+100 stars this week"}],
                    "gems": [{"id": "org/b", "reason": "small but healthy"}]}
        h = rp.update_history(recs, sections, "2026-11-20")
        rp.save_history(h)
        h = rp.update_history(recs, sections, "2026-11-20")          # same day again: no double count
        rp.save_history(h)
        assert h["org/a"]["days"] == 1
        recs["org/a"]["stars"] = 6000
        h = rp.update_history(recs, {"trending": sections["trending"]}, "2026-11-21")
        rp.save_history(h)
        saved = rp.load_history()
        assert saved["org/a"]["days"] == 2 and saved["org/a"]["first_featured"] == "2026-11-20"
        assert saved["org/a"]["stars_then"] == 5000                    # growth is measured from first feature
        assert "org/b" in saved                                         # not featured today, but never forgotten


# ------------------------------------------------------------------ buzz (social discussion)
def _post(p="hn", title="New open-weight LLM released", days_ago=1.0, s=100, c=10, u=None, **kw):
    from pipeline.social import _item
    return _item(p, str(abs(hash((title, p, days_ago)))), title, u or "https://example.com/x",
                 "https://news.ycombinator.com/item?id=1", NOW - timedelta(days=days_ago), s, c, **kw)


def test_buzz_heat_decays_with_age_and_is_capped():
    from pipeline.social import heat
    fresh, old = _post(days_ago=0.1, s=400, c=200), _post(days_ago=6, s=400, c=200)
    assert heat(fresh, NOW) > heat(old, NOW) * 3
    assert heat(_post("youtube", s=10**9, c=0, days_ago=0), NOW) <= 10.0


def test_buzz_mood_comes_from_votes_vs_comments():
    from pipeline.social import mood
    assert mood(_post(s=200, c=250)) == "debated"
    assert mood(_post(s=500, c=60)) == "loved"
    assert mood(_post(s=100, c=20)) is None
    assert mood(_post("youtube", s=10**6, c=0)) is None


def test_buzz_filters_business_and_people_headlines():
    from pipeline.social import _ok_title
    assert _ok_title("Show HN: A local LLM runtime in Rust")
    assert not _ok_title("Nasdaq erases 2026 gains as AI sell-off deepens")
    assert not _ok_title("OpenAI names new CTO as AI chief steps down")
    assert not _ok_title("My cat photos")


def test_buzz_trends_need_both_weeks_and_label_direction():
    from pipeline.social import trends
    items = ([_post(title=f"New AI agent framework {i}", days_ago=1 + i * 0.1) for i in range(6)]
             + [_post(title=f"AI agent benchmark {i}", days_ago=8 + i * 0.1) for i in range(2)]
             + [_post(title=f"Local LLM with ollama {i}", days_ago=9 + i * 0.1) for i in range(5)]
             + [_post("mastodon", title="AI agents everywhere right now", days_ago=1)] * 3)
    t = trends(items, NOW, {"hn"})
    rows = {r["name"]: r for r in t["topics"]}
    assert rows["AI agents"]["state"] == "rising" and rows["AI agents"]["now"] == 6   # mastodon excluded
    assert rows["Local & on-device"]["state"] == "cooling"


def test_buzz_links_discussions_to_stories_and_repos():
    from pipeline.social import link_index
    a = art("A real story")
    hn_story = _post(u=a["url"], s=300, c=120)
    hn_repo = _post(title="Show HN: tinyagent", u="https://github.com/Acme/TinyAgent", s=90, c=10)
    self_post = _post(title="Ask HN: which LLM?", u="https://news.ycombinator.com/item?id=1")
    by_article, by_repo = link_index([hn_story, hn_repo, self_post], {a["id"]: a}, {"acme/tinyagent": {}})
    assert by_article[a["id"]]["s"] == 300 and "_e" not in by_article[a["id"]]
    assert "acme/tinyagent" in by_repo and len(by_article) == 1


def test_buzz_mastodon_body_drops_links_and_hashtags():
    from pipeline.social import _body
    assert _body('<p>Claude shipped a new agent mode <a href="https://x.co/a">https://x.co/a</a> #AI #LLM</p>') == "Claude shipped a new agent mode"


def test_jobs_payload_structure_and_live_signals():
    from pipeline import jobs
    sample_articles = {
        "a1": art("MCP server for multi-agent tool use", days_ago=2.0),
        "a2": art("Automated LLM evaluation benchmark for agents", days_ago=5.0),
        "a3": art("Old agent framework", days_ago=40.0),
    }
    payload = jobs.site_payload(sample_articles, NOW, repo_themes={"2026-11-12": {"ai-agents": 500.0, "mcp": 200.0}})
    assert payload["roles"] and payload["skills"] and payload["portfolios"]
    assert payload["it_market_shift"]["migrations"] and len(payload["career_mapping"]) >= 40
    assert payload["week_label"].startswith("2026-W")
    for row in payload["career_mapping"]:
        assert 4 <= row["in_range"][0] <= row["in_range"][1] <= 200, f"Bad in_range on {row['field']} {row['exp']}"
        assert 60 <= row["us_range"][0] <= row["us_range"][1] <= 600, f"Bad us_range on {row['field']} {row['exp']}"


    skill_ids = {s["id"] for s in payload["skills"]}
    for role in payload["roles"]:
        assert 0 <= role["demand_score"] <= 100
        for sid in role["must_have"] + role["good_to_have"]:
            assert sid in skill_ids, f"Unknown skill id {sid} on role {role['id']}"
    for pf in payload["portfolios"]:
        for sid in pf["skills"]:
            assert sid in skill_ids, f"Unknown skill id {sid} on portfolio {pf['id']}"
    signals = {x["id"]: x for x in payload["live_signals"]["items"]}
    assert signals["agents-mcp"]["mentions_30d"] >= 2
    assert signals["agents-mcp"]["repo_heat"] == 700.0

    sample_jobs = [
        {
            "title": "Senior Agentic AI Engineer (LangGraph, MCP)",
            "company": "Acme AI",
            "field": "Agentic & Applied AI",
            "region": "remote",
            "is_remote": True,
            "posted": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "skills": ["Python", "LLM / Agents", "MCP"],
            "tags": ["LangGraph", "MCP"],
        },
        {
            "title": "AI Evals & Guardrails Engineer",
            "company": "Beta Labs",
            "field": "AI Security, Evals & Governance",
            "region": "india",
            "is_remote": False,
            "posted": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "skills": ["Python", "Evals / Safety"],
            "tags": ["Promptfoo"],
        },
    ]
    live_payload = jobs.site_payload(
        sample_articles,
        NOW,
        repo_themes={"2026-11-12": {"ai-agents": 500.0, "mcp": 200.0}},
        job_items=sample_jobs,
    )
    assert live_payload["live_market"]["jobs_total"] == 2
    assert live_payload["live_market"]["jobs_remote"] == 1
    assert live_payload["live_market"]["jobs_india"] == 1
    assert live_payload["live_market"]["companies"] == 2
    assert live_payload["kpis"][0]["value"] == "2"
    skills_by_id = {s["id"]: s for s in live_payload["skills"]}
    assert skills_by_id["mcp-tool-use"]["live_jobs"] == 1
    assert skills_by_id["automated-evals"]["live_jobs"] == 1
    assert "live jobs" in skills_by_id["mcp-tool-use"]["live_note"]


def test_job_listings_salary_region_and_relevance():
    from pipeline import job_listings as jl
    assert jl._parse_salary_text("Base salary: $180,000 - $260,000 plus equity") == ("$180k – $260k/yr", 260000)
    assert jl._parse_salary_text("Ready to do impactful work ($180K - $245K)") == ("$180k – $245k/yr", 245000)
    assert jl._parse_salary_text("No numeric salary here $") == ("", 0)
    assert jl._region_info("Bengaluru, India", False) == ("india", False, "India · Bengaluru, India")
    assert jl._region_info("Remote - India", True) == ("india", True, "India · Remote")
    assert jl._region_info("Worldwide", True) == ("remote", True, "Remote · Worldwide (India Eligible)")
    assert jl._region_info("Remote, APAC", True) == ("remote", True, "Remote · APAC (India Eligible)")
    assert jl._region_info("APAC", True, title="Customer Solution Architect (AU, NZ, SG)") == (None, False, "")
    assert jl._region_info("Remote", True, desc="This position is US - Remote Eligible.") == (None, False, "")
    assert jl._region_info("Remote - USA", True) == (None, False, "")
    assert jl._region_info("San Francisco, CA", False) == (None, False, "")
    assert jl._is_relevant_ai_data("Staff Agentic AI Engineer")
    assert jl._is_relevant_ai_data("Senior Data Engineer")
    assert not jl._is_relevant_ai_data("Live Chat Agent")
    assert not jl._is_relevant_ai_data("Principal Software Engineer - macOS", dept="Identity")
    assert not jl._is_relevant_ai_data("Enterprise Account Executive, AI")
    assert not jl._is_relevant_ai_data("Czech Speakers Needed to Help Train AI Agents on Tasks")
    assert not jl._is_relevant_ai_data("AI Training Specialist - SQL Data Expert")
    assert not jl._is_relevant_ai_data("AI Data Annotation and SQL Specialist")
    assert not jl._is_relevant_ai_data("AI Safety Expert - AI Trainer")
