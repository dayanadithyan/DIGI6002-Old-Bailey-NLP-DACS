"""
Step 2 - Parse the Old Bailey TEI-XML into one table, one row per trial.

Reads every *.xml under data/raw/ (or a folder you pass; macOS __MACOSX/ debris is skipped), keeps the
<div1 type="trialAccount"> sections, and pulls out:

  trial_id, date, year, decade
  offence_cats / offence_subcats      court's own offence tags (";"-joined)
  verdict_cats / verdict_subcats
  punishment_cats / punishment_subcats  (from the trial AND from the separate
                                         punishment summaries, linked by defendant id)
  def_genders / vic_genders           recorded genders of defendants / victims
  name_tokens                         words inside tagged personal names (used to
                                      keep names out of the distinctive-word lists)
  n_defendants, word_count, text

Output: data/processed/trials.parquet (or trials.csv.gz if pyarrow is missing;
set OB_DATA to write elsewhere),
plus a printed list of every sexual-offence subcategory code found, so you can
confirm the "tagged" lens in lexicon.py catches the right codes.

Usage:
  python scripts/02_parse.py                 # reads data/raw/
  python scripts/02_parse.py path/to/xml/dir
"""
import re
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

import pandas as pd
from lxml import etree

from paths import RAW, TRIALS, TRIALS_CSV, xml_files
WS = re.compile(r"\s+")


def _id(el):
    # TEI P4 files use plain id=; P5 uses xml:id=. Handle both.
    return el.get("id") or el.get("{http://www.w3.org/XML/1998/namespace}id") or ""


def _local(tag):
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def _interp(el, kind):
    """Values of <interp type=kind> directly describing this element."""
    return [i.get("value", "") for i in el.iter() if _local(i.tag) == "interp" and i.get("type") == kind]


def _text(el):
    # interp elements carry no running text, so itertext is safe.
    return WS.sub(" ", " ".join(el.itertext())).strip()


def _join(vals):
    seen = []
    for v in vals:
        if v and v not in seen:
            seen.append(v)
    return ";".join(seen)


def parse_file(path):
    parser = etree.XMLParser(recover=True, huge_tree=True)
    try:
        root = etree.parse(str(path), parser).getroot()
    except Exception as e:
        return [], {}, f"{path.name}: {e}"
    if root is None:
        return [], {}, f"{path.name}: empty"

    trials = []
    # Punishment summaries: defendant-id -> punishment cats/subcats.
    pun_by_defendant = defaultdict(lambda: ([], []))

    for div in root.iter():
        if _local(div.tag) != "div1":
            continue
        dtype = div.get("type", "")

        if dtype == "punishmentSummary":
            pun_rs = {}
            for rs in div.iter():
                if _local(rs.tag) == "rs" and rs.get("type") == "punishmentDescription":
                    pun_rs[_id(rs)] = (_interp(rs, "punishmentCategory"),
                                       _interp(rs, "punishmentSubcategory"))
            for j in div.iter():
                if _local(j.tag) == "join" and j.get("result") == "defendantPunishment":
                    targets = j.get("targets", "").split()
                    defs = [t for t in targets if "defend" in t]
                    puns = [t for t in targets if t in pun_rs]
                    for d in defs:
                        for p in puns:
                            pun_by_defendant[d][0].extend(pun_rs[p][0])
                            pun_by_defendant[d][1].extend(pun_rs[p][1])
            continue

        if dtype != "trialAccount":
            continue

        tid = _id(div)
        dates = _interp(div, "date")
        date = next((d for d in dates if re.fullmatch(r"\d{8}", d)), "")
        if not date:  # fall back to the id, e.g. t17260420-64
            m = re.match(r"t(\d{8})", tid)
            date = m.group(1) if m else ""

        off_cats, off_subs, ver_cats, ver_subs, pun_cats, pun_subs = ([] for _ in range(6))
        def_g, vic_g, def_ids, names = [], [], [], []
        for el in div.iter():
            name, typ = _local(el.tag), el.get("type")
            if name == "rs" and typ == "offenceDescription":
                off_cats += _interp(el, "offenceCategory")
                off_subs += _interp(el, "offenceSubcategory")
            elif name == "rs" and typ == "verdictDescription":
                ver_cats += _interp(el, "verdictCategory")
                ver_subs += _interp(el, "verdictSubcategory")
            elif name == "rs" and typ == "punishmentDescription":
                pun_cats += _interp(el, "punishmentCategory")
                pun_subs += _interp(el, "punishmentSubcategory")
            if name == "persName":
                names += re.findall(r"[a-z]{2,}", _text(el).lower())
            if name == "persName" and typ == "defendantName":
                def_ids.append(_id(el))
                def_g += _interp(el, "gender")[:1] or ["unknown"]
            elif name == "persName" and typ == "victimName":
                vic_g += _interp(el, "gender")[:1] or ["unknown"]

        text = _text(div)
        trials.append({
            "trial_id": tid,
            "date": date,
            "year": int(date[:4]) if date else None,
            "offence_cats": _join(off_cats),
            "offence_subcats": _join(off_subs),
            "verdict_cats": _join(ver_cats),
            "verdict_subcats": _join(ver_subs),
            "punishment_cats": pun_cats,   # lists for now; merged with summaries below
            "punishment_subcats": pun_subs,
            "_def_ids": def_ids,
            "def_genders": _join(def_g),
            "vic_genders": _join(vic_g),
            "n_defendants": len(def_ids),
            "name_tokens": " ".join(sorted(set(names))),
            "word_count": len(text.split()),
            "text": text,
        })

    return trials, {k: (list(v[0]), list(v[1])) for k, v in pun_by_defendant.items()}, None


def main(src):
    files = xml_files(src)
    if not files:
        sys.exit(f"No XML files found under {src}. Run `python scripts/01_download.py bulk` first.")
    print(f"Parsing {len(files):,} XML files ...")

    rows, pun_map, errors = [], {}, []
    with Pool() as pool:
        for i, (t, p, err) in enumerate(pool.imap_unordered(parse_file, files, chunksize=8), 1):
            rows += t
            pun_map.update(p)
            if err:
                errors.append(err)
            if i % 200 == 0:
                print(f"  {i:,} files, {len(rows):,} trials")

    # Attach punishments recorded in separate summaries, via defendant ids.
    for r in rows:
        for d in r.pop("_def_ids"):
            if d in pun_map:
                r["punishment_cats"] += pun_map[d][0]
                r["punishment_subcats"] += pun_map[d][1]
        r["punishment_cats"] = _join(r["punishment_cats"])
        r["punishment_subcats"] = _join(r["punishment_subcats"])

    df = pd.DataFrame(rows).dropna(subset=["year"])
    df["year"] = df["year"].astype(int)
    df["decade"] = (df["year"] // 10) * 10
    df = df.sort_values(["date", "trial_id"]).reset_index(drop=True)

    TRIALS.parent.mkdir(parents=True, exist_ok=True)
    try:
        out = TRIALS
        df.to_parquet(out, index=False)
    except Exception:
        out = TRIALS_CSV
        df.to_csv(out, index=False)

    print(f"\nSaved {len(df):,} trials ({df.year.min()}-{df.year.max()}) to {out}")
    if errors:
        print(f"{len(errors)} files had problems, e.g. {errors[:3]}")

    # Show every sexual-offence subcategory so the tagged lens can be checked.
    sub = Counter()
    for cats, subs in zip(df.offence_cats, df.offence_subcats):
        if "sexual" in cats:
            sub.update(s for s in subs.split(";") if s)
    print("\nSexual-offence subcategory codes found (check lexicon.TAGGED_SUBCAT_PATTERN):")
    for k, v in sub.most_common():
        print(f"  {k:40s} {v:>6,}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else RAW)
