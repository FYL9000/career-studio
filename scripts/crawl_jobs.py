#!/usr/bin/env python3
"""
Career Studio Daily Job Crawler v2
Priority order:
  1. Taipei / Taiwan & Remote workable from Taiwan
  2. Shanghai, Hong Kong, Singapore (APAC hubs)
  3. Legitimate Global / US Remote

Key feature: NEVER erases pinned curated roles (Eli Lilly, LEGO, IKEA, Berry AI, etc.)
and retains recently crawled roles for 7 days so nothing disappears overnight before you review it.
"""

import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

TAIPEI_TZ = timezone(timedelta(hours=8))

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
    ("gitlab", "GitLab"),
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
    "operations manager",
    "bizops",
    "general manager",
    "gtm strategy",
    "strategic partnerships",
    "program manager",
    "apac lead",
]

TRACK_B_KEYWORDS = [
    "head of brand",
    "brand director",
    "director of brand",
    "vp of brand",
    "brand manager",
    "brand strategy",
    "brand marketing",
    "brand partnerships",
    "creative director",
    "head of marketing",
    "marketing manager",
    "account director",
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
    "data engineer",
    "recruiter",
    "counsel",
    "attorney",
    "coordinator",
    "warehouse",
]

PALETTES = ["terracotta", "sage", "slate", "sand", "clay", "stone"]
HEIGHTS = ["tall", "medium", "compact"]


def fetch_json(url, timeout=12):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "CareerStudioBot/2.0 (+https://github.com/FYL9000/career-studio)",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def strip_html(text):
    if not text:
        return ""
    clean = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", clean).strip()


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

    # Priority 1: Taipei / Taiwan & Remote APAC workable from Taipei
    if "taipei" in loc_low or "taiwan" in loc_low or "taiwan" in t_low:
        score += 48
        region = "taiwan"
        region_label = "Taipei, Taiwan"
    elif any(k in loc_low or k in desc_low for k in ["remote, apac", "remote - apac", "remote (apac)", "outside the us", "cross time zone", "remote, global", "global remote", "anywhere"]):
        score += 42
        region = "taiwan"
        region_label = "Remote · APAC (TW OK)" if "apac" in loc_low else "Remote · TW Friendly"
    # Priority 2: Shanghai, Hong Kong, Singapore
    elif any(k in loc_low or k in t_low for k in ["shanghai", "hong kong", "singapore", " sg", "china", "tokyo", "japan", "apac", "asia"]):
        score += 36
        region = "asia_hub"
        if "shanghai" in loc_low:
            region_label = "Shanghai, China"
        elif "hong kong" in loc_low:
            region_label = "Hong Kong"
        elif "singapore" in loc_low or " sg" in t_low:
            region_label = "Singapore"
        elif "tokyo" in loc_low or "japan" in loc_low:
            region_label = "Tokyo, Japan"
        else:
            region_label = "APAC"
    # Priority 3: Legitimate US Remote & major global hubs
    elif "remote" in loc_low:
        score += 22
        region = "global"
        region_label = "Remote · US" if "us" in loc_low else "Remote · Global"
    elif any(k in loc_low for k in ["san francisco", "new york", "los angeles", "london", "paris", "amsterdam"]):
        score += 14
        region = "global"
        if "new york" in loc_low:
            region_label = "New York City"
        elif "san francisco" in loc_low:
            region_label = "San Francisco"
        elif "london" in loc_low:
            region_label = "London"
        elif "paris" in loc_low:
            region_label = "Paris"
    else:
        if "chief of staff" not in t_low and "head of brand" not in t_low:
            return None

    # Exact role bullseye boost
    if any(k in t_low for k in ["chief of staff", "head of brand", "brand director", "director of brand"]):
        score += 15
    if any(k in t_low for k in ["founding", "apac", "regional"]):
        score += 8

    tags = []
    if any(k in combined for k in ["ai ", "llm", "agent", "artificial intelligence"]):
        score += 7
        tags.append("AI-native")
    if any(k in combined for k in ["mandarin", "chinese", "bilingual", "taiwan"]):
        score += 12
        tags.append("EN/ZH edge")
    if any(k in combined for k in ["0 to 1", "0-to-1", "from scratch", "first hire"]):
        score += 6
        tags.append("0-to-1 fit")

    snippet = strip_html(desc_text)[:210].strip()
    if len(snippet) > 185:
        snippet = snippet[:182].rsplit(" ", 1)[0] + "..."
    prefix = f"{' · '.join(tags)}. " if tags else ""
    why = f"{prefix}{snippet}" if snippet else f"Strong {'CoS/Ops (CV A)' if track == 'A' else 'Brand (CV B)'} match at {company}."

    slug_id = re.sub(r"[^a-z0-9]+", "-", f"{company}-{title}".lower()).strip("-")[:52]
    today_str = datetime.now(TAIPEI_TZ).strftime("%Y-%m-%d")
    return {
        "id": slug_id,
        "company": company,
        "role": title,
        "region": region,
        "regionLabel": region_label[:26],
        "location": (location or region_label)[:90],
        "comp": comp_text or "Competitive + Equity",
        "track": track,
        "category": "startup",
        "score": score,
        "url": url,
        "why": why,
        "pinned": False,
        "firstSeen": today_str,
        "lastSeen": today_str,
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
                comp = (job.get("compensation") or {}).get("compensationTierSummary") or ""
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
                loc = (job.get("categories") or {}).get("location", "")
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
            data = fetch_json(f"https://remotive.com/api/remote-jobs?search={urllib.parse.quote(q)}&limit=12")
            for job in data.get("jobs", []):
                title = job.get("title", "")
                company = job.get("company_name", "Remote Company")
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
    out_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "daily_jobs.json")
    now = datetime.now(TAIPEI_TZ)
    today_str = now.strftime("%Y-%m-%d")
    cutoff_date = (now - timedelta(days=7)).strftime("%Y-%m-%d")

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
    print(f"Crawled {len(crawled)} matching live roles.")

    # Merge strategy:
    # 1. Always preserve pinned curated enterprise/pharma/Asia roles (pinned: true)
    # 2. Keep non-pinned roles seen within the last 7 days so nothing vanishes overnight
    merged_by_url = {}
    for old in existing:
        url = old.get("url")
        if not url:
            continue
        if old.get("pinned") or (old.get("lastSeen", today_str) >= cutoff_date):
            merged_by_url[url] = old

    for fresh in crawled:
        url = fresh["url"]
        if url in merged_by_url:
            prev = merged_by_url[url]
            if prev.get("pinned"):
                prev["lastSeen"] = today_str
            else:
                fresh["firstSeen"] = prev.get("firstSeen", today_str)
                merged_by_url[url] = fresh
        else:
            merged_by_url[url] = fresh

    ranked = sorted(
        merged_by_url.values(),
        key=lambda x: (0 if x.get("region") == "taiwan" else (1 if x.get("region") == "asia_hub" else 2), -x.get("score", 50), x.get("company", "")),
    )

    # Cap at 24 roles max, max 2 per company (except pinned)
    final_jobs = []
    counts = {}
    for j in ranked:
        c = j["company"].lower()
        if not j.get("pinned") and counts.get(c, 0) >= 2:
            continue
        counts[c] = counts.get(c, 0) + 1
        final_jobs.append(j)
        if len(final_jobs) >= 24:
            break

    for idx, j in enumerate(final_jobs):
        j["palette"] = j.get("palette") or PALETTES[idx % len(PALETTES)]
        j["height"] = j.get("height") or HEIGHTS[idx % len(HEIGHTS)]
        j["isTop5"] = idx < 5
        j["isNew"] = j.get("firstSeen") == today_str and not j.get("pinned")

    payload = {
        "updatedAt": now.isoformat(timespec="seconds"),
        "updatedLabel": now.strftime("%B %-d, %Y · %H:%M TPE"),
        "source": "Automated Asia-First Crawl + Curated Pharma & Global Brands",
        "jobs": final_jobs,
    }

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"Saved {len(final_jobs)} roles to {out_path}")


if __name__ == "__main__":
    main()
