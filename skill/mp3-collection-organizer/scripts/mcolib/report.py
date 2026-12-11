"""Step 8: the report (Markdown) and the CSV files, in the person's language (references/verification.md).

Facts only: no advertising and no recommendation of any product.
"""
from __future__ import annotations

import collections
import datetime
import time

from .core import Names, available_locales, contract, write_csv
from .work import ARTWORK_PLAN, INVENTORY, LYRICS_RESULT, PLAN_JSON, UNDO_LOG, VERIFY, Work


def _names(plan: dict) -> Names:
    code = plan.get("locale") or "en"
    base = Names.from_locale(code if code in available_locales() else "en")
    return Names(code, plan["names"]["genres"], plan["names"]["fixed_names"], base.report)


def _duration(seconds: float) -> str:
    m = int(seconds // 60)
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


def run(work: Work, tokens: str | None = None, out=print) -> dict:
    plan = work.load(PLAN_JSON, required="plan")
    inv = work.load(INVENTORY) or {"files": []}
    ver = work.load(VERIFY)
    art = work.load(ARTWORK_PLAN) or {}
    lyr = work.load(LYRICS_RESULT) or {}
    N = _names(plan)
    tx = N.text
    entries = [e for e in plan["entries"] if e["action"] != "skip"]
    md: list[str] = [f"# {tx('title')}", "", tx("generated", date=datetime.date.today().isoformat(),
                                                  library=plan["library"]), ""]

    # 1. result
    albums = {e["album_dir"] for e in entries}
    artists = {e["tags"]["album_artist"] for e in entries}
    genres = collections.Counter(e["tags"]["genre"] for e in entries)
    acts = collections.Counter(e["action"] for e in plan["entries"])
    tagged = sum(1 for e in entries if e["write"] != "none" and e["action"] != "none")
    md += [f"## 1. {tx('section_result')}", "",
           tx("tracks_albums", tracks=len(entries), albums=len(albums), artists=len(artists), genres=len(genres)),
           "", tx("actions", copy=acts.get("copy", 0), move=acts.get("move", 0), tags=tagged,
                  skip=acts.get("skip", 0) + acts.get("none", 0)), ""]
    if ver is None:
        md.append(tx("verify_missing"))
    elif ver["failures"]:
        md.append(tx("verify_failures", failures=ver["failures"]))
    else:
        md.append(tx("verify_clean"))
    md.append("")

    # 2. genres
    md += [f"## 2. {tx('section_genres')}", ""]
    md += [f"- {tx('genre_row', genre=g, count=n)}" for g, n in sorted(genres.items(), key=lambda kv: (-kv[1], kv[0]))]
    hide = contract()["genre_rules"]["app_hides_below_songs"]
    small = [(g, n) for g, n in genres.items() if n < hide]
    if small:
        md.append("")
        md += [f"- {tx('small_genre', genre=g, count=n)}" for g, n in small]
    new = [d for d in plan["genre_decisions"] if (d.get("genre") or "").startswith("new:")]
    if new:
        md.append("")
        md += [f"- {tx('new_genre', genre=d['genre'][4:], artist=d['artist'])}" for d in new]
    checked = [d for d in plan["genre_decisions"] if d.get("genre") and d.get("confidence") != "high"]
    if checked:
        md += ["", tx("genre_decisions_intro"), ""]
        md += [f"- {tx('genre_decision', artist=d['artist'], genre=N.genre_name(d['genre']), source=d['source'], confidence=d['confidence'])}"  # noqa: E501
               for d in checked]
    md.append("")

    # 3. audio, as plain facts
    files = {r["id"]: r for r in inv["files"]}
    fmts = collections.Counter(e["format"] for e in entries)
    album_quality = {}
    for e in entries:
        q = e.get("quality")
        rank = {"hi_res": 0, "lossless": 1, "compressed": 2}.get(q, 3)
        album_quality[e["album_dir"]] = min(album_quality.get(e["album_dir"], 3), rank)
    qc = collections.Counter(album_quality.values())
    md += [f"## 3. {tx('section_audio')}", ""]
    md += [f"- {tx('format_row', format=f or '?', count=n)}" for f, n in sorted(fmts.items(), key=lambda kv: -kv[1])]
    md += ["", tx("quality", hi_res=qc.get(0, 0), lossless=qc.get(1, 0), compressed=qc.get(2, 0)), ""]

    # 4. covers and images
    md += [f"## 4. {tx('section_artwork')}", ""]
    if art:
        miss_a, miss_p = art.get("missing_album_covers", []), art.get("missing_artist_images", [])
        md.append(tx("no_cover", count=len(miss_a)))
        md += [f"  - {d}" for d in miss_a[:200]]
        md.append(tx("no_photo", count=len(miss_p)))
        md += [f"  - {d}" for d in miss_p[:200]]
        mosaics = sum(1 for a in list(art.get("albums", {}).values()) + list(art.get("artists", {}).values())
                      if "mosaic" in a.get("source", ""))
        md += [tx("mosaics", count=mosaics), tx("rejected", count=len(art.get("rejected", [])))]
    else:
        md.append(tx("artwork_missing"))
    md.append("")

    # 5. lyrics
    md += [f"## 5. {tx('section_lyrics')}", ""]
    carried = sum(1 for e in entries for x in e.get("lyrics", []) if x.get("dest"))
    conflicts = sum(1 for e in entries for x in e.get("lyrics", []) if x.get("note") == "conflict")
    orphans = [lo for lo in plan["left_out"] if lo["reason"] == "orphan_lyrics"]
    applied = work.load("apply-result.json") or {}
    conv = applied.get("lyrics_converted", 0) + sum(1 for a in lyr.get("actions", []) if a.get("convert"))
    md += [tx("lyrics_counts", count=carried, converted=conv, conflicts=conflicts, orphans=len(orphans)), ""]

    # 6. years
    no_year = [e for e in entries if not e["tags"].get("year") and e["write"] != "none"]
    by_hand = [u for u in plan["uncertain"] if u["type"] in ("year_before_career",)]
    md += [f"## 6. {tx('section_years')}", "", tx("no_year", count=len(no_year)), tx("years_fixed", count=len(by_hand)), ""]

    # 7. uncertain
    md += [f"## 7. {tx('section_uncertain')}", ""]
    if plan["uncertain"]:
        kinds = collections.Counter(u["type"] for u in plan["uncertain"])
        md += [f"- {tx('uncertain_' + k) if ('uncertain_' + k) in N.report else k}: {n}" for k, n in kinds.most_common()]
        md += ["", tx("see_file", file="uncertain.csv")]
    else:
        md.append(tx("none"))
    md.append("")

    # 8. left out
    md += [f"## 8. {tx('section_left_out')}", ""]
    reasons = collections.Counter(lo["reason"] for lo in plan["left_out"])
    reason_names = N.report.get("reasons", {})
    md += [f"- {reason_names.get(r, r)}: {n}" for r, n in reasons.most_common()] or [tx("none")]
    ronly = [e for e in entries if e["write"] == "none"]
    wav = [e for e in entries if e["format"] == "wav"]
    if ronly:
        md += ["", tx("report_only", count=len(ronly))]
    if wav:
        md += ["", tx("wav_note", count=len(wav))]
    md += ["", tx("see_file", file="left-out.csv"), ""]

    # 9. duplicates
    md += [f"## 9. {tx('section_duplicates')}", ""]
    dt = collections.Counter(d["type"] for d in plan["duplicates"])
    dup_names = N.report.get("duplicate_types", {})
    md += [f"- {dup_names.get(k, k)}: {n}" for k, n in dt.most_common()] or [tx("none")]
    md += ["", tx("see_file", file="duplicates.csv"), ""]

    # 10. undo
    md += [f"## 10. {tx('section_undo')}", "", tx("undo_text", log=str(work.path(UNDO_LOG))), "",
           "```", f"python scripts/mco.py undo --work \"{work.dir}\" --apply", "```", ""]

    # 11. credits
    md += [f"## 11. {tx('section_credits')}", "", tx("credits"), ""]

    # 12. cost
    started = work.get("started")
    md += [f"## 12. {tx('section_cost')}", ""]
    if started:
        md.append(tx("time_spent", time=_duration(time.time() - started)))
    md += [tx("tokens", tokens=tokens) if tokens else tx("tokens_unknown"), ""]

    (work.path("report.md")).write_text("\n".join(md), encoding="utf-8")
    _csvs(work, plan, files, N)
    out(f"Written: {work.path('report.md')} and the CSV files")
    return {"report": str(work.path("report.md"))}


def _csvs(work: Work, plan: dict, files: dict, N: Names) -> None:
    h = N.report.get("csv", {})

    def H(*keys):
        return [h.get(k, k) for k in keys]

    rows = []
    for e in plan["entries"]:
        t = e["tags"]
        rows.append([e["src"], e["dest"] if e["action"] != "skip" else "", t["title"], t["artist"], t["album_artist"],
                     t["album"], t.get("year"), t.get("track"), t.get("disc"), t.get("genre"), t.get("country"),
                     e.get("title_source")])
    write_csv(work.path("file-map.csv"), H("source", "destination", "title", "artist", "album_artist", "album",
                                           "year", "track", "disc", "genre", "country", "title_source"), rows)
    dup_names = N.report.get("duplicate_types", {})
    write_csv(work.path("duplicates.csv"), H("type", "file", "other_file"),
              [[dup_names.get(d["type"], d["type"]), d["a"], d["b"]] for d in plan["duplicates"]])
    reasons = N.report.get("reasons", {})
    lo = [[x["path"], reasons.get(x["reason"], x["reason"])] for x in plan["left_out"]]
    lo += [[e["src"], reasons.get("report_only", "report_only")] for e in plan["entries"] if e["write"] == "none"]
    write_csv(work.path("left-out.csv"), H("file", "reason"), lo)
    write_csv(work.path("uncertain.csv"), H("type", "item", "detail"),
              [[u["type"], u["item"], u["detail"]] for u in plan["uncertain"]])
