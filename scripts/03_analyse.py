"""
Step 3 - Select cases through two lenses and run the core analyses.

Lens A "tagged":  the court's own offence subcategory mentions sodomy
                  (sodomy, assault with sodomitical intent).
Lens B "keyword": the trial text matches the lexicon (see lexicon.py).
Core set = A or B, labelled both / tagged_only / keyword_only.

Outputs (outputs/pipeline/, or OB_OUT):
  tables/  one CSV per figure (the table view of each chart) + case lists
  figures/ PNG charts
  review_sheet.csv   keyword-only cases with context snippets and a blank
                     `include` column - code these by hand in week 1
  kwic.csv           every lexicon hit in the core set with context
  summary.md         headline numbers to drop into the report

Usage:
  python scripts/03_analyse.py
  python scripts/03_analyse.py --detail-start 1720 --detail-end 1789 --period 25
  python scripts/03_analyse.py --reviewed data/annotations/review_sheet_coded.csv
"""
import argparse
import math
import re
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from lexicon import (COMPILED, SELECTING_STRANDS, TAGGED_SUBCAT_PATTERN,
                     all_matches, strand_hits)
from paths import PIPELINE_OUT as OUT, TRIALS, TRIALS_CSV
TAB, FIG = OUT / "tables", OUT / "figures"

# ---- Chart style (validated categorical palette; recessive axes) -------------
C = {"blue": "#2a78d6", "orange": "#eb6834", "aqua": "#1baf7a", "yellow": "#eda100"}
SERIES = [C["blue"], C["orange"], C["aqua"], C["yellow"]]
INK, INK2, MUTED, GRID, AXIS, SURF = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.labelsize": 10, "xtick.color": MUTED, "ytick.color": MUTED,
    "xtick.labelsize": 9, "ytick.labelsize": 9, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "legend.fontsize": 9, "lines.linewidth": 2,
    "font.family": "DejaVu Sans", "axes.axisbelow": True,
})


def legend_above(ax, ncols=3):
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncols=ncols, borderaxespad=0.3)
    ax.set_title(ax.get_title(loc="left"), loc="left", pad=26)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / f"{name}.png", dpi=200)
    plt.close(fig)


# ---- Load and flag ----------------------------------------------------------
PREFILTER = re.compile(
    r"sodom|bugger|moll|unnatural|detestable|abominable|horrid|to be named|infamous"
    r"|order of nature|against nature|indecen", re.I)


def load():
    df = pd.read_parquet(TRIALS) if TRIALS.exists() else pd.read_csv(TRIALS_CSV)
    for c in ["offence_cats", "offence_subcats", "verdict_cats", "verdict_subcats",
              "punishment_cats", "punishment_subcats", "def_genders", "vic_genders", "text"]:
        df[c] = df[c].fillna("").astype(str)
    return df


def flag(df):
    strands = list(COMPILED)
    hits = pd.DataFrame(0, index=df.index, columns=strands)
    # Only run the full regex set on trials that could possibly match (fast).
    cand = df.text.str.contains(PREFILTER) | df.offence_cats.str.contains("sexual")
    for i in df.index[cand]:
        h = strand_hits(df.at[i, "text"])
        for k, v in h.items():
            hits.at[i, k] = v
    df = pd.concat([df, hits.add_prefix("n_")], axis=1)

    def all_male(s):
        parts = [x for x in s.split(";") if x]
        return bool(parts) and all(x == "male" for x in parts)

    df["male_male"] = df.def_genders.map(all_male) & df.vic_genders.map(all_male)
    df["tagged"] = df.offence_subcats.str.contains(TAGGED_SUBCAT_PATTERN)
    df["keyword"] = (df[[f"n_{s}" for s in SELECTING_STRANDS]].sum(axis=1) > 0) | (
        (df.n_indecency > 0) & df.male_male)
    df["core"] = df.tagged | df.keyword
    df["lens"] = np.select([df.tagged & df.keyword, df.tagged, df.keyword],
                           ["both", "tagged_only", "keyword_only"], "")
    df["censored"] = df.n_censorship > 0
    df["blackmail"] = df.n_blackmail > 0
    return df


def kwic(text, m, width=60):
    a, b = max(0, m.start() - width), min(len(text), m.end() + width)
    return f"{text[a:m.start()]}[[{m.group(0)}]]{text[m.end():b]}".replace("\n", " ")


# ---- Analyses ---------------------------------------------------------------
def counts_by_decade(core):
    t = (core.groupby(["decade", "lens"]).size().unstack(fill_value=0)
         .reindex(columns=["both", "tagged_only", "keyword_only"], fill_value=0))
    t.to_csv(TAB / "fig1_cases_by_decade.csv")
    fig, ax = plt.subplots(figsize=(9, 4))
    bottom = np.zeros(len(t))
    labels = {"both": "Tagged and keyword", "tagged_only": "Tagged only", "keyword_only": "Keyword only"}
    for col, color in zip(t.columns, SERIES):
        ax.bar(t.index, t[col], bottom=bottom, width=7.6, color=color, label=labels[col],
               edgecolor=SURF, linewidth=1)
        bottom += t[col].values
    ax.set_title("Same-sex offence trials at the Old Bailey, by decade and selection lens")
    ax.set_ylabel("Trials")
    ax.grid(axis="x", visible=False)
    ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    legend_above(ax)
    save(fig, "fig1_cases_by_decade")
    return t


def overlap(core, df):
    o = core.lens.value_counts().rename_axis("lens").reset_index(name="trials")
    o.to_csv(TAB / "overlap.csv", index=False)
    # What were keyword-only cases officially charged with?
    ko = core[core.lens == "keyword_only"]
    codes = Counter(s for v in ko.offence_subcats for s in v.split(";") if s)
    pd.DataFrame(codes.most_common(), columns=["offence_subcat", "trials"]).to_csv(
        TAB / "keyword_only_offence_codes.csv", index=False)
    return o, codes


def outcomes(core, period):
    tg = core[core.tagged].copy()
    tg["period"] = (tg.year // period) * period
    tg["verdict"] = tg.verdict_cats.str.split(";").str[0].replace("", "unrecorded")
    v = pd.crosstab(tg.period, tg.verdict)
    v.to_csv(TAB / "fig2_verdicts_by_period.csv")
    share = v.div(v.sum(axis=1), axis=0)

    order = [c for c in ["guilty", "notGuilty", "specialVerdict", "miscVerdict", "unrecorded"]
             if c in share.columns] + [c for c in share.columns if c not in
                                       ["guilty", "notGuilty", "specialVerdict", "miscVerdict", "unrecorded"]]
    share = share[order]
    names = {"guilty": "Guilty", "notGuilty": "Not guilty", "specialVerdict": "Special verdict",
             "miscVerdict": "Other verdict", "unrecorded": "Unrecorded"}
    fig, ax = plt.subplots(figsize=(9, 0.5 * len(share) + 1.6))
    left = np.zeros(len(share))
    ylabels = [f"{p}-{p + period - 1}  (n={v.loc[p].sum()})" for p in share.index]
    colors = SERIES + [MUTED] * 4
    for col, color in zip(share.columns, colors):
        ax.barh(ylabels, share[col], left=left, color=color, label=names.get(col, col),
                edgecolor=SURF, linewidth=1.5, height=0.6)
        left += share[col].values
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    ax.grid(axis="y", visible=False)
    ax.set_title("Verdicts in trials the court tagged as sodomy offences")
    legend_above(ax, ncols=5)
    save(fig, "fig2_verdicts_by_period")

    pun = Counter((p, c) for p, cats in zip(tg.period, tg.punishment_subcats.where(
        tg.punishment_subcats != "", tg.punishment_cats)) for c in cats.split(";") if c)
    pd.DataFrame([(p, c, n) for (p, c), n in sorted(pun.items())],
                 columns=["period", "punishment", "trials"]).to_csv(
        TAB / "punishments_by_period.csv", index=False)
    return v


def silence(df, core):
    sexual_other = df[df.offence_cats.str.contains("sexual") & ~df.core]
    rows = []
    for dec in sorted(df.decade.unique()):
        c, s, a = core[core.decade == dec], sexual_other[sexual_other.decade == dec], df[df.decade == dec]
        rows.append({
            "decade": dec,
            "core_trials": len(c),
            "core_censored_share": c.censored.mean() if len(c) else np.nan,
            "other_sexual_trials": len(s),
            "other_sexual_censored_share": s.censored.mean() if len(s) else np.nan,
            "core_median_words": c.word_count.median() if len(c) else np.nan,
            "all_trials_median_words": a.word_count.median(),
        })
    t = pd.DataFrame(rows)
    t.to_csv(TAB / "fig3_fig4_silence_by_decade.csv", index=False)

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(t.decade, t.core_censored_share, color=C["blue"], marker="o", ms=5,
            label="Same-sex offence trials", zorder=3)
    ax.plot(t.decade, t.other_sexual_censored_share, color=C["orange"], marker="o", ms=4,
            label="Other sexual-offence trials", zorder=2, linestyle=(0, (4, 2)))
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    ax.set_ylim(0, 1.05)
    ax.set_title("Share of trials where the printed record withholds the evidence")
    legend_above(ax)
    save(fig, "fig3_censorship_share")

    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(t.decade, t.core_median_words, color=C["blue"], marker="o", ms=4,
            label="Same-sex offence trials")
    ax.plot(t.decade, t.all_trials_median_words, color=C["orange"], marker="o", ms=4,
            label="All trials")
    ax.set_ylim(0, None)
    ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
    ax.set_ylabel("Median words per trial")
    ax.set_title("How much of each trial the Proceedings printed")
    legend_above(ax)
    save(fig, "fig4_trial_length")
    return t


def term_trends(core, period):
    strands = ["direct", "molly", "euphemism", "indecency"]
    core = core.assign(period=(core.year // period) * period)
    t = core.groupby("period").apply(
        lambda g: pd.Series({s: (g[f"n_{s}"] > 0).mean() for s in strands} | {"n": len(g)}),
        include_groups=False)
    t.to_csv(TAB / "fig5_vocabulary_by_period.csv")
    t = t[t.n >= 3]  # hide periods too thin to read a share from
    names = {"direct": "Direct terms (sodomy, buggery)", "molly": "Molly terms",
             "euphemism": "Euphemisms (unnatural crime ...)", "indecency": "Indecency terms"}
    fig, ax = plt.subplots(figsize=(9, 4))
    for s, color in zip(strands, SERIES):
        ax.plot(t.index, t[s], color=color, marker="o", ms=4, label=names[s])
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
    ax.set_ylim(0, 1.05)
    ax.set_xticks(t.index, [f"{p}-{p + period - 1}" for p in t.index])
    ax.set_title(f"Share of same-sex offence trials using each vocabulary ({period}-year periods, 3+ trials)")
    legend_above(ax, ncols=2)
    save(fig, "fig5_vocabulary_by_period")
    return t


TOKEN = re.compile(r"[a-z]{2,}")


def log_odds(a_texts, b_texts, a0=500.0, min_df=5, exclude=()):
    """Monroe, Colaresi & Quinn (2008) log-odds with an informative Dirichlet prior."""
    ca, cb, dfa = Counter(), Counter(), Counter()
    for t in a_texts:
        toks = TOKEN.findall(t.lower())
        ca.update(toks)
        dfa.update(set(toks))
    for t in b_texts:
        cb.update(TOKEN.findall(t.lower()))
    bg = ca + cb
    nbg, na, nb = sum(bg.values()), sum(ca.values()), sum(cb.values())
    rows = []
    for w, f in bg.items():
        if w in exclude or (dfa[w] < min_df and cb[w] < min_df):
            continue
        aw = a0 * f / nbg
        ya, yb = ca[w], cb[w]
        d = (math.log((ya + aw) / (na + a0 - ya - aw)) - math.log((yb + aw) / (nb + a0 - yb - aw)))
        var = 1 / (ya + aw) + 1 / (yb + aw)
        rows.append((w, d / math.sqrt(var), ya, yb, dfa[w]))
    return pd.DataFrame(rows, columns=["term", "z", "count_target", "count_comparison",
                                       "target_doc_freq"]).sort_values("z", ascending=False)


def distinctive(df, core, start, end, k=20):
    win = df[(df.year >= start) & (df.year <= end)]
    target = win[win.core]
    if len(target) < 5:
        print(f"  Only {len(target)} core trials in {start}-{end}; skipping log-odds.")
        return {}
    comps = {
        "other_sexual": win[win.offence_cats.str.contains("sexual") & ~win.core],
        "random_trials": win[~win.core].sample(n=min(5000, (~win.core).sum()), random_state=42),
    }
    results = {}
    for name, comp in comps.items():
        if len(comp) < 5:
            continue
        # Personal names would dominate the lists; drop words that only occur as names.
        names = set(" ".join(pd.concat([target.name_tokens, comp.name_tokens])).split())
        r = log_odds(target.text, comp.text, min_df=max(2, min(5, len(target) // 10)), exclude=names)
        r.to_csv(TAB / f"logodds_core_vs_{name}_{start}_{end}.csv", index=False)
        results[name] = (r, len(target), len(comp))

        top, bot = r.head(k), r.tail(k).iloc[::-1]
        fig, axes = plt.subplots(1, 2, figsize=(10, 0.28 * k + 1.6), sharex=False)
        for ax, part, color, title in [
            (axes[0], top, C["blue"], "More typical of same-sex offence trials"),
            (axes[1], bot, C["orange"], f"More typical of {name.replace('_', ' ')}")]:
            ax.barh(part.term, part.z.abs(), color=color, height=0.6)
            ax.invert_yaxis()
            ax.set_title(title, fontsize=10)
            ax.set_xlabel("|z|  (log-odds, informative prior)")
            ax.grid(axis="y", visible=False)
        fig.suptitle(f"Distinctive words, {start}-{end}: {len(target)} same-sex offence trials "
                     f"vs {len(comp)} {name.replace('_', ' ')}", x=0.01, ha="left",
                     fontsize=12, fontweight="bold", color=INK)
        save(fig, f"fig6_logodds_vs_{name}")
    return results


def exports(core):
    kw = []
    for _, r in core.iterrows():
        for strand, m in all_matches(r.text):
            kw.append({"trial_id": r.trial_id, "year": r.year, "lens": r.lens,
                       "strand": strand, "match": m.group(0), "context": kwic(r.text, m)})
    k = pd.DataFrame(kw)
    k.to_csv(OUT / "kwic.csv", index=False)

    ko = core[core.lens == "keyword_only"]
    snippets = (k[k.trial_id.isin(ko.trial_id) & k.strand.isin(SELECTING_STRANDS + ["indecency"])]
                .groupby("trial_id").context.apply(lambda s: " | ".join(s.head(3)))
                if len(k) else pd.Series(dtype=str))
    rev = ko[["trial_id", "year", "offence_subcats", "def_genders", "vic_genders"]].copy()
    rev["snippets"] = rev.trial_id.map(snippets).fillna("")
    rev["url"] = "https://www.oldbaileyonline.org/record/" + rev.trial_id
    rev["include"] = ""
    rev["notes"] = ""
    rev.to_csv(OUT / "review_sheet.csv", index=False)

    cols = ["trial_id", "date", "year", "decade", "lens", "offence_cats", "offence_subcats",
            "verdict_cats", "verdict_subcats", "punishment_cats", "punishment_subcats",
            "def_genders", "vic_genders", "male_male", "blackmail", "censored", "word_count"] + \
           [c for c in core.columns if c.startswith("n_")]
    core[cols].to_csv(TAB / "core_cases.csv", index=False)
    return k


def write_summary(df, core, o, codes, v, sil, lo, args):
    tagged = core[core.tagged]
    g = tagged.verdict_cats.str.split(";").str[0]
    first, last = core.year.min(), core.year.max()
    peak = core.groupby("decade").size().idxmax()
    lines = [
        "# Headline numbers", "",
        f"- Trials parsed: {len(df):,} ({df.year.min()}-{df.year.max()})",
        f"- Same-sex offence trials (core set): {len(core):,}, spanning {first}-{last}; busiest decade {peak}s",
        "- By lens: " + ", ".join(f"{r.lens} {r.trials:,}" for r in o.itertuples()),
        "- Keyword-only cases were officially tagged as: "
        + ", ".join(f"{c} ({n})" for c, n in codes.most_common(6)),
        f"- Tagged cases: {len(tagged):,}; guilty share {(g == 'guilty').mean():.0%}"
        if len(tagged) else "- Tagged cases: 0",
        f"- Blackmail-pattern trials (threat/accusation + sodomy terms): {int(core.blackmail.sum())}",
        f"- Core trials with censorship language: {core.censored.mean():.0%} overall", "",
        "## Censorship and length by decade", "",
        sil[sil.core_trials > 0][["decade", "core_trials", "core_censored_share",
                                   "core_median_words", "all_trials_median_words"]]
        .astype({"decade": int, "core_trials": int})
        .to_markdown(index=False, floatfmt=(".0f", ".0f", ".0%", ".0f", ".0f")), "",
    ]
    for name, (r, nt, nc) in lo.items():
        lines += [f"## Most distinctive words vs {name.replace('_', ' ')} "
                  f"({args.detail_start}-{args.detail_end}, {nt} vs {nc} trials)", "",
                  ", ".join(r.head(25).term), ""]
    lines += ["## Next step", "",
              "Code `review_sheet.csv` by hand (include = y/n), save it as "
              "`data/annotations/review_sheet_coded.csv`, then re-run with "
              "`--reviewed data/annotations/review_sheet_coded.csv` to drop false positives."]
    (OUT / "summary.md").write_text("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--detail-start", type=int, default=1720, help="start of detailed-text window")
    ap.add_argument("--detail-end", type=int, default=1789, help="end of detailed-text window")
    ap.add_argument("--period", type=int, default=25, help="years per period for verdict chart")
    ap.add_argument("--reviewed", help="hand-coded review_sheet.csv; rows with include=n are dropped")
    args = ap.parse_args()
    for d in (OUT, TAB, FIG):
        d.mkdir(parents=True, exist_ok=True)

    print("Loading trials ...")
    df = flag(load())
    if args.reviewed:
        rv = pd.read_csv(args.reviewed, dtype=str).fillna("")
        drop = set(rv.loc[rv.include.str.lower().str.startswith("n"), "trial_id"])
        df.loc[df.trial_id.isin(drop) & ~df.tagged, ["core", "keyword"]] = False
        print(f"  Dropped {len(drop)} hand-coded false positives")
    core = df[df.core].copy()
    print(f"  {len(df):,} trials; {len(core):,} in the core set")

    counts_by_decade(core)
    o, codes = overlap(core, df)
    v = outcomes(core, args.period)
    sil = silence(df, core)
    term_trends(core, args.period)
    lo = distinctive(df, core, args.detail_start, args.detail_end)
    exports(core)
    write_summary(df, core, o, codes, v, sil, lo, args)
    print(f"Done. See {OUT}/summary.md, {FIG}/ and {OUT}/review_sheet.csv")


if __name__ == "__main__":
    main()
