#!/usr/bin/env python3
"""
Career Studio Daily Job Crawler (Asia-Priority + Dual Track: CoS/Ops & Brand Director)
Uses official public ATS JSON APIs (Ashby, Greenhouse, Lever) + Remotive API.
Zero external dependencies — runs cleanly in GitHub Actions with Python 3.
"""

import json
import os
import re
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta

TAIPEI_TZ = timezone(timedelta(hours=8))

# Curated high-signal Asia, AI, Consumer & Brand companies with public ATS boards
ASHBY_BOARDS = [
    ("berry-ai", "Berry AI"),
    ("factory", "Factory"),
    ("sierra", "Sierra"),
    ("notion", "Notion"),
    ("rabc", "Responsible AIxBio"),
    ("crosby", "Crosby"),
    ("ramp", "Ramp"),
    ("grubel", "grubel"),
    ("yubo", "Yubo"),
    ("sela", "Sela AI"),
    ("infisical", "Infisical"),
    ("openai", "OpenAI"),
    ("linear", "Linear"),
    ("supabase", "Supabase"),
    ("modal", "Modal"),
    ("elevenlabs", "ElevenLabs"),
    ("perplexity", "Perplexity"),
    ("cohere", "Cohere"),
    ("harvey", "Harvey"),
    ("clay", "Clay"),
    ("replit", "Replit"),
    ("cursor", "Cursor"),
    ("mercor", "Mercor"),
    ("legora", "Legora"),
]

GREENHOUSE_BOARDS = [
    ("airwallex", "Airwallex"),
    ("anthropic", "Anthropic"),
    ("figma", "Figma"),
    ("asana", "Asana"),
    ("stripe", "Stripe"),
    ("scaleai", "Scale AI"),
    ("vercel", "Vercel"),
    ("canva", "Canva"),
    ("wise", "Wise"),
    ("grab", "Grab"),
    ("whogivesacrap", "Who Gives A Crap"),
    ("runwayml", "Runway"),
]

LEVER_BOARDS = [
    ("pslove-pte", "Blood (pslove)"),
    ("mistral", "Mistral AI"),
]

TRACK_A_KEYWORDS = [
    "chief of staff",
    "business operations",
    "strategy & operations",
    "strategy and operations",
    "founding operations",
    "founders associate",
    "founder's associate",
    "head of operations",
    "operations lead",
    "bizops",
    "general manager",
    "gtm strategy & operations",
    "gtm strategy and operations",
    "apac lead",
]

TRACK_B_KEYWORDS = [
    "head of brand",
    "brand director",
    "director of brand",
    "vp of brand",
    "brand strategy",
    "brand marketing",
    "brand partnerships",
    "creative director",
    "head of marketing",
    "marketing manager",
]

EXCLUDE_TITLE_KEYWORDS = [
    "intern",
    "internship",
    "university grad",
    "new grad",
    "accountant",
    "payroll",
    "software engineer",
    "security engineer",
    "recruiter",
    "counsel",
    "attorney",
    "coordinator",
]

ASIA_TERMS = [
    "taipei", "taiwan", "singapore", "tokyo", "japan", "hong kong",
    "seoul", "korea", "shanghai", "apac", "asia", "sea", "southeast asia",
    "bangkok", "kuala lumpur", "manila", "jakarta", "sydney", "australia",
]

GLOBAL_REMOTE_TERMS = [
    "remote, global", "global remote", "remote - global", "anywhere",
    "full remote", "fully remote", "remote (apac)", "remote, apac",
    "remote - apac", "outside the us", "cross time zone",
]

US_REMOTE_TERMS = [
    "remote (us)", "remote - us", "remote, us", "us remote", "united states",
    "san francisco", "new york", "los angeles", "austin", "remote",
]

PALETTES = ["terracotta", "slate", "clay", "sage", "sand", "stone"]
HEIGHTS = ["tall", "medium", "compact"]


def fetch_json(url, timeout=12):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "CareerStudioBot/1.0 (+https://github.com/FYL9000/career-studio)",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def strip_html(text):
    if not text:
        return ""
    clean = re.sub(r"<[^>]+>", " ", text)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


def classify_track(title_lower):
    if any(k in title_lower for k in EXCLUDE_TITLE_KEYWORDS):
        return None
    if any(k in title_lower for k in TRACK_A_KEYWORDS):
        return "A"
    if any(k in title_lower for k in TRACK_B_KEYWORDS):
        return "B"
    return None


def score_and_format(company, title, location, url, desc_text, comp_text=""):
    t_low = title.lower()
    track = classify_track(t_low)
    if not track:
        return None

    loc_low = (location or "").lower()
    desc_low = (desc_text or "")[:2500].lower()
    combined = f"{t_low} {loc_low} {desc_low}"

    score = 50
    region = "global"
    region_label = location.split(";")[0].split(",")[0].strip() if location else "Global"

    # Region priority: Asia first!
    if "taipei" in loc_low or "taiwan" in loc_low or "taiwan" in t_low:
        score += 45
        region = "asia"
        region_label = "Taipei, Taiwan"
    elif any(k in loc_low or k in t_low for k in ["singapore", "tokyo", "japan", "hong kong", "seoul", "apac", "asia", "sea"]):
        score += 38
        region = "asia"
        if "singapore" in loc_low or " sg" in t_low:
            region_label = "Singapore"
        elif "tokyo" in loc_low or "japan" in loc_low:
            region_label = "Tokyo, Japan"
        elif "hong kong" in loc_low:
            region_label = "Hong Kong"
        elif "seoul" in loc_low:
            region_label = "Seoul"
        else:
            region_label = "Remote · APAC" if "remote" in loc_low else "APAC"
    elif any(k in loc_low or k in desc_low for k in GLOBAL_REMOTE_TERMS):
        score += 30
        region = "asia"  # Workable from Taipei!
        region_label = "Remote · Asia Friendly"
    elif any(k in loc_low for k in ["remote", "san francisco", "new york", "los angeles", "austin", "london", "paris", "amsterdam", "berlin"]):
        score += 18 if "remote" in loc_low else 12
        region = "global"
        if "remote" in loc_low:
            region_label = "Remote · US" if "us" in loc_low else "Remote · Global"
        elif "new york" in loc_low:
            region_label = "New York City"
        elif "san francisco" in loc_low:
            region_label = "San Francisco"
        elif "london" in loc_low:
            region_label = "London"
        elif "paris" in loc_low:
            region_label = "Paris"
    else:
        # Skip obscure on-site US-only non-hub or irrelevant geos unless title is Chief of Staff / Head of Brand
        if "chief of staff" not in t_low and "head of brand" not in t_low:
            return None

    # Exact title boost
    if "chief of staff" in t_low or "head of brand" in t_low or "brand director" in t_low:
        score += 16
    if "founding" in t_low or "apac" in t_low:
        score += 10

    # Keyword fit boost for Felicia's strengths
    bonus_hits = []
    if any(k in combined for k in ["ai ", "llm", "agent", "artificial intelligence"]):
        score += 8
        bonus_hits.append("AI-native")
    if any(k in combined for k in ["mandarin", "chinese", "bilingual", "taiwan"]):
        score += 12
        bonus_hits.append("EN/ZH bilingual edge")
    if any(k in combined for k in ["0 to 1", "0-to-1", "from scratch", "first hire", "founder"]):
        score += 6
        bonus_hits.append("0-to-1 builder fit")
    if any(k in combined for k in ["wellness", "consumer", "luxury", "hospitality", "packaging", "hardware"]):
        score += 6
        bonus_hits.append("domain overlap")

    # Clean concise "why" summary
    snippet = strip_html(desc_text)[:220].strip()
    if len(snippet) > 190:
        snippet = snippet[:187].rsplit(" ", 1)[0] + "..."
    prefix = f"{' · '.join(bonus_hits)}. " if bonus_hits else ""
    why = f"{prefix}{snippet}" if snippet else f"Strong {'Track A (Chief of Staff / Ops)' if track == 'A' else 'Track B (Brand Director / GTM)'} match at {company}."

    slug_id = re.sub(r"[^a-z0-9]+", "-", f"{company}-{title}".lower()).strip("-")[:48]
    return {
        "id": slug_id,
        "company": company,
        "role": title,
        "region": region,
        "regionLabel": region_label[:26],
        "location": (location or region_label)[:90],
        "comp": comp_text or ("AI / Tech · Competitive" if "AI-native" in bonus_hits else "Competitive + Equity"),
        "track": track,
        "score": score,
        "url": url,
        "why": why,
    }


def crawl_ashby():
    found = []
    for slug, name in ASHBY_BOARDS:
        try:
            data = fetch_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true")
            for job in data.get("jobs", []):
                title = job.get("title", "")
                loc = job.get("location", "")
                if job.get("isRemote"):
                    loc = f"Remote · {loc}" if loc and "remote" not in loc.lower() else (loc or "Remote")
                comp = ""
                comp_obj = job.get("compensation") or {}
                if comp_obj.get("compensationTierSummary"):
                    comp = comp_obj["compensationTierSummary"]
                url = job.get("jobUrl") or job.get("applyUrl") or f"https://jobs.ashbyhq.com/{slug}"
                desc = job.get("descriptionPlain") or job.get("descriptionHtml") or ""
                item = score_and_format(name, title, loc, url, desc, comp)
                if item:
                    found.append(item)
        except Exception as e:
            print(f"[Ashby skip] {slug}: {e}")
    return found


def crawl_greenhouse():
    found = []
    for slug, name in GREENHOUSE_BOARDS:
        try:
            data = fetch_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
            for job in data.get("jobs", []):
                title = job.get("title", "")
                loc = (job.get("location") or {}).get("name", "")
                url = job.get("absolute_url") or f"https://boards.greenhouse.io/{slug}"
                desc = job.get("content") or ""
                item = score_and_format(name, title, loc, url, desc)
                if item:
                    found.append(item)
        except Exception as e:
            print(f"[Greenhouse skip] {slug}: {e}")
    return found


def crawl_lever():
    found = []
    for slug, name in LEVER_BOARDS:
        try:
            jobs = fetch_json(f"https://api.lever.co/v0/postings/{slug}?mode=json")
            for job in jobs:
                title = job.get("text", "")
                cats = job.get("categories") or {}
                loc = cats.get("location", "")
                url = job.get("hostedUrl") or f"https://jobs.lever.co/{slug}"
                desc = job.get("descriptionPlain") or job.get("description") or ""
                item = score_and_format(name, title, loc, url, desc)
                if item:
                    found.append(item)
        except Exception as e:
            print(f"[Lever skip] {slug}: {e}")
    return found


def crawl_remotive():
    found = []
    try:
        for q in ["chief of staff", "head of brand", "brand director"]:
            data = fetch_json(f"https://remotive.com/api/remote-jobs?search={urllib.parse.quote(q)}&limit=15")
            for job in data.get("jobs", []):
                title = job.get("title", "")
                company = job.get("company_name", "Remote Startup")
                loc = f"Remote · {job.get('candidate_required_location', 'Global')}"
                url = job.get("url", "")
                comp = job.get("salary") or ""
                desc = job.get("description") or ""
                item = score_and_format(company, title, loc, url, desc, comp)
                if item:
                    found.append(item)
    except Exception as e:
        print(f"[Remotive skip] {e}")
    return found


def main():
    import urllib.parse  # noqa: ensure available

    out_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "daily_jobs.json")

    existing = []
    if os.path.exists(out_path):
        try:
            with open(out_path, "r", encoding="utf-8") as f:
                existing = json.load(f).get("jobs", [])
        except Exception:
            existing = []

    crawled = []
    crawled.extend(crawl_ashby())
    crawled.extend(crawl_greenhouse())
    crawled.extend(crawl_lever())
    crawled.extend(crawl_remotive())

    print(f"Crawled {len(crawled)} matching roles across public ATS boards.")

    # Deduplicate by URL and keep highest-scoring Asia-first set (max 2 per company for diversity)
    if crawled:
        by_url = {}
        for j in crawled:
            if j["url"] not in by_url or j["score"] > by_url[j["url"]]["score"]:
                by_url[j["url"]] = j

        ranked = sorted(by_url.values(), key=lambda x: (-x["score"], x["company"]))
        diverse = []
        company_counts = {}
        for j in ranked:
            c = j["company"].lower()
            if company_counts.get(c, 0) >= 2:
                continue
            company_counts[c] = company_counts.get(c, 0) + 1
            diverse.append(j)
            if len(diverse) >= 18:
                break

        # Assign Pinterest palettes, heights & Top 5 badge (Asia-priority leads!)
        for idx, j in enumerate(diverse):
            j["palette"] = PALETTES[idx % len(PALETTES)]
            j["height"] = HEIGHTS[idx % len(HEIGHTS)]
            j["isTop5"] = idx < 5
        final_jobs = diverse
    else:
        print("No live roles fetched; retaining existing curated feed.")
        final_jobs = existing

    now = datetime.now(TAIPEI_TZ)
    payload = {
        "updatedAt": now.isoformat(timespec="seconds"),
        "updatedLabel": now.strftime("%B %-d, %Y · %H:%M TPE"),
        "source": "Automated Daily Crawl (Ashby · Greenhouse · Lever · Remotive)",
        "jobs": final_jobs,
    }

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"Wrote {len(final_jobs)} roles to {out_path}")


if __name__ == "__main__":
    import urllib.parse
    main()
