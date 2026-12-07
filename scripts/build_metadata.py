"""
Step 4 - Describe every data file, for humans and machines.

Writes three files from the descriptions below plus what is on disk (column names,
types inferred from the data, sizes, SHA-256 checksums):

  datapackage.json    Frictionless Data Package (https://specs.frictionlessdata.io/data-package/):
                      every file in data/processed/ and outputs/, plus the raw download
  data/codebook.md    the trials table, column by column
  outputs/README.md   catalogue of every output file, with columns for each table

Re-run after anything in data/processed/ or outputs/ changes:
  python scripts/build_metadata.py
"""
import hashlib
import json
import re
from datetime import date

import pandas as pd
import pyarrow.parquet as pq

from paths import OUTPUTS, PROCESSED, RAW, ROOT

LICENCE_OUT = {"name": "CC-BY-NC-4.0", "path": "https://creativecommons.org/licenses/by-nc/4.0/",
               "title": "Creative Commons Attribution-NonCommercial 4.0"}
SOURCE = {"title": "Old Bailey Online XML Data (Howard 2017), University of Sheffield",
          "path": "https://doi.org/10.15131/shef.data.4775434.v2"}

# ---- Columns -----------------------------------------------------------------
# One description per column name; used wherever that name appears.
FIELDS = {
    "trial_id": "Old Bailey Online reference for the trial, e.g. t17260420-64 (t + session date YYYYMMDD + number)",
    "date": "Session date, YYYYMMDD",
    "year": "Year of the session",
    "decade": "Decade of the session (year rounded down to a multiple of 10)",
    "offence_cats": "Offence categories assigned by the Old Bailey Online project, semicolon-separated",
    "offence_subcats": "Offence subcategories assigned by the Old Bailey Online project, semicolon-separated",
    "verdict_cats": "Verdict categories (guilty, notGuilty, specialVerdict, miscVerdict), semicolon-separated",
    "verdict_subcats": "Verdict subcategories, semicolon-separated; pleadedGuilty and pleadedPartGuilty mark guilty pleas",
    "punishment_cats": "Punishment categories, from the trial and the separate punishment summaries, semicolon-separated",
    "punishment_subcats": "Punishment subcategories, semicolon-separated",
    "def_genders": "Recorded gender of each named defendant (male, female, indeterminate, unknown), semicolon-separated",
    "vic_genders": "Recorded gender of each named victim, semicolon-separated",
    "n_defendants": "Number of tagged defendant names",
    "name_tokens": "Lower-case words inside tagged personal names, space-separated (used to keep names out of word lists)",
    "word_count": "Whitespace-separated tokens in the printed trial text",
    "text": "Full printed text of the trial, whitespace-normalised",
    "lens": "How the trial entered the core set: both, tagged_only (court offence code only) or keyword_only (lexicon only)",
    "strand": "Lexicon strand that matched (direct, molly, euphemism, indecency, blackmail, censorship); see scripts/lexicon.py",
    "match": "Text matched by the lexicon pattern",
    "context": "Matched text with about 60 characters either side; the match is in [[double brackets]]",
    "snippets": "Up to three keyword-in-context snippets, separated by |",
    "url": "Link to the trial on www.oldbaileyonline.org",
    "include": "Left blank for hand coding: y keeps the case, n drops it as a false positive",
    "notes": "Left blank for the coder's notes",
    "male_male": "True when every recorded defendant and every recorded victim is male",
    "blackmail": "True when the trial matches the blackmail pattern (threat or accusation near a sodomy term, or an extortion code)",
    "censored": "True when the text contains a stated-censorship phrase",
    "censored_phrase": "True when the text contains a stated-censorship phrase",
    "short_record": "True when the printed trial is shorter than the notebook's SHORT_WORDS threshold (100 words)",
    "term": "Word compared in the log-odds analysis",
    "z": "Log-odds ratio with informative Dirichlet prior, as a z-score (Monroe et al. 2008); positive = distinctive of the target set",
    "count_target": "Occurrences in the target set of trials",
    "count_comparison": "Occurrences in the comparison set of trials",
    "target_doc_freq": "Number of target trials containing the word",
    "period": "Period label (start year, or start–end years)",
    "start": "First year of the period",
    "n": "Number of trials",
    "trials": "Number of trials",
    "group": "Comparison group: Same-sex, Other sexual, Non-sexual (see notebooks/02_silence_analysis.ipynb, section 2)",
    "testimony": "Share of trials whose printed report includes witness testimony",
    "median_words": "Median printed words per trial",
    "omission": "Share of trials with an editorial omission notice (e.g. 'unfit for publication')",
    "ci_low": "Lower bound of the 95% Wilson interval",
    "ci_high": "Upper bound of the 95% Wilson interval",
    "same_sex_n": "Number of same-sex trials in the period",
    "comparison_n": "Number of comparison trials in the period",
    "same_sex": "Value of the measure for same-sex trials",
    "comparison": "Value of the measure for the comparison group",
    "gap": "Same-sex minus comparison (for length: difference in mean log10 words)",
    "low": "Lower bound of the 95% bootstrap interval for the gap",
    "high": "Upper bound of the 95% bootstrap interval for the gap",
    "sample": "Comparison set: 'Not-guilty plea', or 'Not-guilty plea, evidence heard' (no-evidence and unfit-to-plead trials removed)",
    "comparison_group": "Group the same-sex trials are compared with",
    "ratio": "Ratio of geometric-mean printed length, same-sex ÷ comparison",
    "ratio_low": "Lower bound of the 95% bootstrap interval for the ratio",
    "ratio_high": "Upper bound of the 95% bootstrap interval for the ratio",
    "plea_rate": "Share of trials ending in a guilty plea (full or partial)",
    "break_year": "Estimated change-point year (minimum binomial deviance)",
    "interval_low": "2.5th percentile of the resampled change-point years",
    "interval_high": "97.5th percentile of the resampled change-point years",
    "testimony_before": "Share with testimony before the change point",
    "testimony_after": "Share with testimony after the change point",
    "word": "Word in the charge line",
    "earlier": "Count in the earlier period",
    "later": "Count in the later period",
    "per_1k_earlier": "Frequency per 1,000 words, earlier period",
    "per_1k_later": "Frequency per 1,000 words, later period",
    "G2": "Log-likelihood keyness statistic (Dunning 1993)",
    "more_frequent": "Period in which the word is relatively more frequent",
    "notice": "The omission notice with surrounding text",
    "corpus": "Trial corpus encoded as a sector of Object A",
    "radius_mm": "Sector radius in millimetres (square-root scaled so area tracks median words)",
    "sentence": "One sentence of the trial text",
    "words": "Words in the sentence",
    "entropy_bits": "Shannon entropy of the sentence's word distribution, in bits",
    "verdict": "True when the sentence contains the verdict",
    "same_sex_median": "Median printed words, contested same-sex trials",
    "non_sexual_median": "Median printed words, contested non-sexual trials",
    "missing_share": "1 − same-sex median ÷ non-sexual median, clipped to 0–1",
    "slot_length_mm": "Length of the decade's slot in Object C, mm (missing share × full length; shares under 2% get no slot)",
    "both": "Trials found by both lenses (court tag and lexicon)",
    "tagged_only": "Trials found by the court's offence tag only",
    "keyword_only": "Trials found by the lexicon only",
    "direct": "Trials matching the direct strand (explicit legal and slang terms)",
    "molly": "Trials matching the molly strand (subculture terms)",
    "euphemism": "Trials matching the euphemism strand (phrase-level circumlocutions)",
    "indecency": "Trials matching the indecency strand (later charge language)",
    "total": "Total trials across strands",
    "first_code": "First offence subcategory the court assigned",
    "offence_subcat": "Offence subcategory the court assigned",
    "punishment": "Punishment subcategory",
    "tagged": "Number of court-tagged trials",
    "no_lexicon_term": "Court-tagged trials whose text matches no lexicon term",
    "share_unnamed": "Share of court-tagged trials whose text matches no lexicon term",
    "guilty": "Trials with a guilty verdict",
    "notGuilty": "Trials with a not-guilty verdict",
    "specialVerdict": "Trials with a special verdict",
    "miscVerdict": "Trials with a miscellaneous verdict",
    "unrecorded": "Trials with no recorded verdict",
    "core_trials": "Core (same-sex) trials in the decade",
    "core_censored_share": "Share of core trials with a stated-censorship phrase",
    "core_median_words": "Median printed words, core trials",
    "other_sexual_trials": "Other sexual-offence trials in the decade",
    "other_sexual_censored_share": "Share of other sexual-offence trials with a stated-censorship phrase",
    "all_trials_median_words": "Median printed words, all trials",
    "Named explicitly": "Charge names the offence (sodomy, buggery)",
    "Redacted (b—g—y)": "Charge names the offence with letters removed",
    "Euphemism": "Charge uses a euphemism (unnatural crime, abominable offence)",
    "Reference only (&c., like offence)": "Charge refers to the offence without naming it",
    "Not described": "Charge gives no description of the offence",
    "row_0": "Era: up to 1785, or 1786–1884",
    "has_explicit": "Share of charges containing an explicit term",
    "has_euphemism": "Share of charges containing a euphemism or moralising term",
    "has_redacted": "Share of charges containing a redacted term",
    "has_reference": "Share of charges containing a reference-only phrase",
    "explicit_with_euphemism": "Share of charges containing both an explicit term and a euphemism",
    "charge_type": "Gross indecency / indecency, or sodomy / buggery / 'abominable crime'",
    "contested": "Trials without a guilty plea",
    "testimony_contested": "Share of contested trials with printed testimony",
    "guilty_plea": "Share of trials ending in a guilty plea",
    "n_pre": "Trials before the break (1740–1785)",
    "median_pre": "Median printed words before the break",
    "iqr_pre": "Interquartile range of printed words before the break",
    "n_post": "Trials after the break (1786–1830)",
    "median_post": "Median printed words after the break",
    "iqr_post": "Interquartile range of printed words after the break",
    "U": "Mann-Whitney U statistic (after vs before)",
    "p_value": "Two-sided p-value of the Mann-Whitney test",
    "rank_biserial": "Rank-biserial correlation (−1: every later trial shorter; +1: every later trial longer)",
}
STRAND_COUNT = re.compile(r"n_(\w+)$")      # n_<strand>: lexicon hits per trial
PERIOD_COL = re.compile(r"\d{4}$")          # pivot columns headed by a period's start year


def describe(name):
    if name in FIELDS:
        return FIELDS[name]
    if m := STRAND_COUNT.match(name):
        return f"Number of {m.group(1)}-strand lexicon matches in the trial text"
    if PERIOD_COL.match(name):
        return f"Value for the period starting in {name}"
    return None

# ---- Files -------------------------------------------------------------------
# Relative path -> one-line description. Paths not listed are still catalogued, flagged as undescribed.
FILES = {
    "data/raw/oldbailey.zip": "Bulk download of the Old Bailey Online TEI-XML, as published (Howard 2017)",
    "data/processed/trials.parquet": "One row per trial account (197,751 trials, 1674–1913), parsed from the bulk TEI-XML",
    # 03_analyse.py
    "outputs/pipeline/summary.md": "Headline numbers from scripts/03_analyse.py",
    "outputs/pipeline/kwic.csv": "Every lexicon hit in the core set, with context",
    "outputs/pipeline/review_sheet.csv": "Keyword-only cases for hand coding (fill include with y/n)",
    "outputs/pipeline/tables/core_cases.csv": "The core analysis set: one row per same-sex offence trial, with lens and lexicon counts (n_<strand>)",
    "outputs/pipeline/tables/fig1_cases_by_decade.csv": "Core trials per decade by lens (values for fig1)",
    "outputs/pipeline/tables/fig2_verdicts_by_period.csv": "Verdicts in tagged trials per period (values for fig2)",
    "outputs/pipeline/tables/fig3_fig4_silence_by_decade.csv": "Censorship-phrase share and median length per decade (values for fig3 and fig4)",
    "outputs/pipeline/tables/fig5_vocabulary_by_period.csv": "Share of core trials using each lexicon strand, per period (values for fig5)",
    "outputs/pipeline/tables/keyword_only_offence_codes.csv": "Offence codes the court gave keyword-only cases",
    "outputs/pipeline/tables/logodds_core_vs_other_sexual_1720_1789.csv": "Distinctive words, core vs other sexual-offence trials, 1720–1789",
    "outputs/pipeline/tables/logodds_core_vs_random_trials_1720_1789.csv": "Distinctive words, core vs random trials, 1720–1789",
    "outputs/pipeline/tables/overlap.csv": "Core trials by lens",
    "outputs/pipeline/tables/punishments_by_period.csv": "Punishments in tagged trials per period",
    "outputs/pipeline/figures/fig1_cases_by_decade.png": "Core trials per decade by lens",
    "outputs/pipeline/figures/fig2_verdicts_by_period.png": "Verdicts in tagged trials per period",
    "outputs/pipeline/figures/fig3_censorship_share.png": "Share of trials with a stated-censorship phrase, per decade",
    "outputs/pipeline/figures/fig4_trial_length.png": "Median printed length, core trials vs all trials",
    "outputs/pipeline/figures/fig5_vocabulary_by_period.png": "Lexicon strands used per period",
    "outputs/pipeline/figures/fig6_logodds_vs_other_sexual.png": "Distinctive words vs other sexual-offence trials",
    "outputs/pipeline/figures/fig6_logodds_vs_random_trials.png": "Distinctive words vs random trials",
    # notebooks/01_oldbailey_analysis.ipynb
    "outputs/analysis/summary.md": "Headline numbers from notebooks/01_oldbailey_analysis.ipynb",
    "outputs/analysis/kwic.csv": "Every lexicon hit in the core set, with context",
    "outputs/analysis/review_sheet.csv": "Keyword-only cases for hand coding (fill include with y/n)",
    "outputs/analysis/tables/blackmail_cases.csv": "Trials matching the blackmail pattern",
    "outputs/analysis/tables/cases_by_decade_lens.csv": "Core trials per decade by lens",
    "outputs/analysis/tables/core_cases.csv": "The core analysis set: one row per same-sex offence trial, with lens and lexicon counts (n_<strand>)",
    "outputs/analysis/tables/keyword_only_codes_by_strand.csv": "Offence codes of keyword-only cases, by the lexicon strand that selected them",
    "outputs/analysis/tables/logodds_tagged_vs_other_sexual-offence_trials_nostop.csv": "Distinctive words, tagged vs other sexual-offence trials, stopwords removed",
    "outputs/analysis/tables/logodds_tagged_vs_random_trials_nostop.csv": "Distinctive words, tagged vs random trials, stopwords removed",
    "outputs/analysis/tables/punishments_by_period.csv": "Punishments in tagged trials per period (columns are period start years)",
    "outputs/analysis/tables/silence_by_decade.csv": "Silence measures per decade and group (two header rows: group, then measure)",
    "outputs/analysis/tables/tagged_unnamed_by_decade.csv": "Court-tagged trials whose text uses no lexicon term, per decade",
    "outputs/analysis/tables/verdicts_by_period.csv": "Verdicts in tagged trials per period",
    "outputs/analysis/tables/vocabulary_by_period.csv": "Share of core trials using each lexicon strand, per period",
    "outputs/analysis/figures/fig1_cases_by_decade.png": "Core trials per decade by lens",
    "outputs/analysis/figures/fig2_verdicts_by_period.png": "Verdicts in tagged trials per period",
    "outputs/analysis/figures/fig3_median_words.png": "Median printed words per decade",
    "outputs/analysis/figures/fig3_short_share.png": "Share of short records per decade",
    "outputs/analysis/figures/fig4_length_ratio.png": "Printed length of core trials relative to all trials",
    "outputs/analysis/figures/fig5_vocabulary.png": "Lexicon strands used per period",
    "outputs/analysis/figures/fig6_logodds_tagged_vs_other_sexual-offence_trials.png": "Distinctive words vs other sexual-offence trials",
    "outputs/analysis/figures/fig6_logodds_tagged_vs_random_trials.png": "Distinctive words vs random trials",
    # notebooks/02_silence_analysis.ipynb
    "outputs/silence/summary.md": "Headline numbers from notebooks/02_silence_analysis.ipynb",
    "outputs/silence/tables/change_points.csv": "Change-point year for printed testimony, per group, with resampling interval",
    "outputs/silence/tables/charge_naming_by_period.csv": "How same-sex charges were named (explicit, redacted, euphemism, reference, none), share per period",
    "outputs/silence/tables/charge_naming_flags_by_period.csv": "Independent naming flags per period (a charge can have several)",
    "outputs/silence/tables/guilty_plea_rate.csv": "Guilty-plea rate per group and decade",
    "outputs/silence/tables/keyness_charge_lines_pre_post_1785.csv": "Keyness of charge-line words, up to 1785 vs 1786–1884",
    "outputs/silence/tables/length_ratio_vs_not_guilty_plea.csv": "Printed length of same-sex trials relative to trials with a not-guilty plea, same period (section 5b)",
    "outputs/silence/tables/naming_pre_post_1785.csv": "Charge naming, up to 1785 vs 1786–1884 (counts)",
    "outputs/silence/tables/omission_notices.csv": "Every trial with an editorial omission notice in a sexual-offence or bestiality trial",
    "outputs/silence/tables/post1885_charge_type.csv": "Same-sex trials after 1885: gross indecency vs sodomy charges",
    "outputs/silence/tables/silence_by_decade_contested.csv": "Testimony share, median length and omission notices per group and decade, contested trials",
    "outputs/silence/tables/testimony_gap_vs_non_sexual.csv": "Testimony share, same-sex minus contested non-sexual trials, per period",
    "outputs/silence/tables/testimony_gap_vs_other_sexual.csv": "Testimony share, same-sex minus contested other sexual trials, per period",
    "outputs/silence/tables/word_count_mann_whitney.csv": "Printed length 1740–1785 vs 1786–1830 per group: medians, Mann-Whitney U, rank-biserial r",
    "outputs/silence/figures/fig1_testimony_share.png": "Share of contested trials with printed testimony, per decade and group",
    "outputs/silence/figures/fig1b_testimony_all_vs_contested.png": "Testimony share, all trials vs contested trials",
    "outputs/silence/figures/fig2_median_length.png": "Median printed length of contested trials, per decade and group",
    "outputs/silence/figures/fig3_change_points.png": "Change-point year for printed testimony per group",
    "outputs/silence/figures/fig4_plea_rate.png": "Guilty-plea rate per decade and group",
    "outputs/silence/figures/fig5_testimony_gap.png": "Testimony gap, same-sex vs comparison groups, per period",
    "outputs/silence/figures/fig5b_length_ratio.png": "Length ratio, same-sex vs trials with a not-guilty plea, per period",
    "outputs/silence/figures/fig6_charge_naming.png": "How same-sex charges were named, per period",
    "outputs/silence/figures/fig6b_charge_naming_flags.png": "Naming flags per period",
    "outputs/silence/figures/fig7_object_A_preview.png": "Preview of Object A, the volume-of-voice column",
    "outputs/silence/figures/fig7b_object_A_skirt_preview.png": "Preview of Object A with the 45° support-free skirt",
    "outputs/silence/figures/fig7e_object_A_variants.png": "Previews of every Object A variant (A, A with skirt, A2, A3; single piece and multi-part)",
    "outputs/silence/figures/fig8_object_B_preview.png": "Preview of Object B, the type blocks",
    "outputs/silence/figures/fig9_object_C_preview.png": "Preview of Object C, the void relief",
    "outputs/silence/3d/A_column_values.csv": "Values encoded in Object A: median words per corpus and decade, with sector radius",
    "outputs/silence/3d/A_volume_of_voice_column.stl": "Object A, single piece (mm)",
    "outputs/silence/3d/A_volume_of_voice_column_chamfered.stl": "Object A with 45° skirt, one body, prints without supports",
    "outputs/silence/3d/A_volume_of_voice_column_skirt.stl": "The 45° skirt alone, for a second material",
    "outputs/silence/3d/A_multipart/A_part_0_base_and_core.stl": "Object A multi-part: base plate, tab and spine",
    "outputs/silence/3d/A_multipart/A_part_1_same_sex.stl": "Object A multi-part: same-sex sectors",
    "outputs/silence/3d/A_multipart/A_part_2_rape.stl": "Object A multi-part: rape sectors",
    "outputs/silence/3d/A_multipart/A_part_3_extortion.stl": "Object A multi-part: extortion sectors",
    "outputs/silence/3d/A_multipart/A_part_4_theft_baseline.stl": "Object A multi-part: theft (baseline) sectors",
    "outputs/silence/3d/B_type_block_1726_t17260420-64.stl": "Object B, type block for Gabriel Lawrence, 1726",
    "outputs/silence/3d/B_type_block_1726_sentences.csv": "Values encoded in the 1726 type block, one row per sentence",
    "outputs/silence/3d/B_type_block_1810_t18101205-1.stl": "Object B, type block for White and Hepburn, 1810",
    "outputs/silence/3d/B_type_block_1810_sentences.csv": "Values encoded in the 1810 type block, one row per sentence",
    "outputs/silence/3d/C_void_relief.stl": "Object C, the void relief: one open slot per decade, single piece",
    "outputs/silence/3d/C_multipart/C_part_0_body.stl": "Object C multi-part: body and plinth",
    "outputs/silence/3d/C_multipart/C_part_1_red_voids.stl": "Object C multi-part: red slot floors",
    "outputs/silence/3d/C_multipart/C_part_2_blue_rule.stl": "Object C multi-part: blue 100% rule",
    "outputs/silence/3d/C_multipart/C_part_3_black_type.stl": "Object C multi-part: black decade ticks and date range",
    "outputs/silence/3d/C_void_block_values.csv": "Values encoded in Object C: missing share per decade",
}

# scripts/object_a2.py
FILES |= {
    "outputs/silence/3d/A2_column_values.csv": "Values encoded in Object A2: share of contested trials with printed testimony per group and decade",
    "outputs/silence/3d/A2_testimony_column.stl": "Object A2, the testimony column, single piece",
    "outputs/silence/3d/A2_multipart/A2_part_0_base_spine_posts.stl": "Object A2 multi-part: base plate, spine and 100% posts",
    "outputs/silence/3d/A2_multipart/A2_part_1_same_sex.stl": "Object A2 multi-part: same-sex sector",
    "outputs/silence/3d/A2_multipart/A2_part_2_other_sexual.stl": "Object A2 multi-part: other sexual sector",
    "outputs/silence/3d/A2_multipart/A2_part_3_non_sexual.stl": "Object A2 multi-part: non-sexual sector",
    "outputs/silence/3d/A2_multipart/A2_part_4_labels.stl": "Object A2 multi-part: text labels (rim names and year inlays)",
    "outputs/silence/figures/fig7c_object_A2_preview.png": "Preview of Object A2, the testimony column",
}

# scripts/object_a3.py
FILES |= {
    "outputs/silence/3d/A3_column_values.csv": "Values encoded in Object A3 (same shares as A2)",
    "outputs/silence/3d/A3_testimony_column.stl": "Object A3, the testimony column with 45° ramps and no posts, prints without supports, single piece",
    "outputs/silence/3d/A3_multipart/A3_part_0_base_spine.stl": "Object A3 multi-part: base plate and spine",
    "outputs/silence/3d/A3_multipart/A3_part_1_same_sex.stl": "Object A3 multi-part: same-sex sector",
    "outputs/silence/3d/A3_multipart/A3_part_2_other_sexual.stl": "Object A3 multi-part: other sexual sector",
    "outputs/silence/3d/A3_multipart/A3_part_3_non_sexual.stl": "Object A3 multi-part: non-sexual sector",
    "outputs/silence/3d/A3_multipart/A3_part_4_labels.stl": "Object A3 multi-part: text labels (rim names and V-cut year inlays)",
    "outputs/silence/figures/fig7d_object_A3_preview.png": "Preview of Object A3, the support-free testimony column",
}
FIELDS |= {
    "with_testimony": "Contested trials with printed testimony (count)",
    "pooled": "True where the share is pooled over several decades (same-sex, 1740s-1770s)",
    "share_shown": "Share encoded in the object (pooled where pooled is true)",
}

# scripts/scale_h2d.py: the same objects, 3x, for the Bambu H2D
FILES |= {p.replace("/3d/", "/3d/H2D/").replace(".stl", "_H2D.stl"):
          d + " (3x, for the Bambu H2D" + ("; laid on its back)" if "/C_" in p else ")")
          for p, d in FILES.items() if p.endswith(".stl")}

MEDIA = {".csv": "text/csv", ".md": "text/markdown", ".png": "image/png", ".stl": "model/stl",
         ".json": "application/json", ".parquet": "application/vnd.apache.parquet", ".zip": "application/zip"}
SKIP = {"LICENSE.md", "README.md", ".DS_Store"}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def field_type(dtype):
    if pd.api.types.is_bool_dtype(dtype):
        return "boolean"
    if pd.api.types.is_integer_dtype(dtype):
        return "integer"
    if pd.api.types.is_float_dtype(dtype):
        return "number"
    return "string"


def fields(df):
    return [{"name": str(c), "type": field_type(df[c].dtype), **({"description": d} if (d := describe(str(c))) else {})}
            for c in df.columns]


def resource(path):
    rel = path.relative_to(ROOT).as_posix()
    r = {"name": re.sub(r"[^a-z0-9._-]+", "-", rel.lower()).strip("-"), "path": rel,
         "description": FILES.get(rel, ""), "mediatype": MEDIA.get(path.suffix, "application/octet-stream"),
         "bytes": path.stat().st_size, "hash": f"sha256:{sha256(path)}"}
    if path.suffix == ".csv":
        r |= {"format": "csv", "encoding": "utf-8", "schema": {"fields": fields(pd.read_csv(path, low_memory=False))}}
    elif path.suffix == ".parquet":
        schema = pq.ParquetFile(path).schema_arrow
        r |= {"format": "parquet", "schema": {"fields": fields(schema.empty_table().to_pandas())}}
    return r


def codebook(res):
    rows = [f"| `{f['name']}` | {f['type']} | {f.get('description', '')} |" for f in res["schema"]["fields"]]
    return "\n".join([
        "# Codebook: `data/processed/trials.parquet`", "",
        "*Generated by `scripts/build_metadata.py`; edit the descriptions there, not here.*", "",
        f"One row per `<div1 type=\"trialAccount\">` in the Old Bailey bulk TEI-XML, built by `scripts/02_parse.py` "
        f"(or section 3 of `notebooks/01_oldbailey_analysis.ipynb`). {res['bytes'] / 1e6:,.0f} MB, "
        f"SHA-256 `{res['hash'][7:]}`.", "",
        "Empty strings, not nulls, mean \"no value\". Category codes are the Old Bailey Online project's editorial "
        "classification, not the court's own wording.", "",
        "| Column | Type | Description |", "|---|---|---|", *rows, ""])


def catalogue(resources):
    out = ["# Outputs", "",
           "*Generated by `scripts/build_metadata.py`; edit the descriptions there, not here.* "
           "Licence: CC BY-NC 4.0 (see `LICENSE.md`). Machine-readable version: `datapackage.json` at the project root.", "",
           "| Folder | Made by |", "|---|---|",
           "| `pipeline/` | `scripts/03_analyse.py` (and `scripts/01_download.py probe`) |",
           "| `analysis/` | `notebooks/01_oldbailey_analysis.ipynb` |",
           "| `silence/` | `notebooks/02_silence_analysis.ipynb` |", ""]
    folder = None
    for r in resources:
        if not r["path"].startswith("outputs/"):
            continue
        top = r["path"].split("/")[1]
        if top != folder:
            folder = top
            out += [f"## `{folder}/`", ""]
        out.append(f"- **`{r['path'][len('outputs/'):]}`**: {r['description'] or '*(no description yet)*'}")
        if "schema" in r:
            cols = ", ".join(f"`{f['name']}`" for f in r["schema"]["fields"])
            out.append(f"  Columns: {cols}")
    return "\n".join(out + [""])


def main():
    version = re.search(r'^version:\s*"?([^"\n]+)', (ROOT / "CITATION.cff").read_text(), re.M).group(1)
    files = [RAW / "oldbailey.zip"] if (RAW / "oldbailey.zip").exists() else []
    files += sorted(p for p in PROCESSED.rglob("*") if p.is_file() and p.name not in SKIP)
    files += sorted(p for p in OUTPUTS.rglob("*") if p.is_file() and p.name not in SKIP)
    resources = []
    for p in files:
        print(f"  {p.relative_to(ROOT)}")
        resources.append(resource(p))
    for r in resources:
        if r["path"].startswith("data/raw/"):
            r["licenses"] = [{"name": "CC-BY-NC-4.0", "path": "https://creativecommons.org/licenses/by-nc/4.0/",
                              "title": "Source licence (data/raw/licence.txt)"}]

    package = {
        "profile": "data-package", "name": "oldbailey-vanishing-record", "version": version,
        "title": "The vanishing record: silence in Old Bailey same-sex trials, 1674–1913",
        "description": "Processed table and analysis outputs; see README.md and CITATION.cff.",
        "created": date.today().isoformat(), "licenses": [LICENCE_OUT], "sources": [SOURCE],
        "contributors": [{"title": "Dayan Surendranathan", "role": "author"}],
        "keywords": ["Old Bailey", "archival silence", "history of sexuality", "text mining"],
        "resources": resources,
    }
    (ROOT / "datapackage.json").write_text(json.dumps(package, indent=2, ensure_ascii=False) + "\n")
    trials = next((r for r in resources if r["path"].endswith("trials.parquet")), None)
    if trials:
        (ROOT / "data" / "codebook.md").write_text(codebook(trials))
    (OUTPUTS / "README.md").write_text(catalogue(resources))
    missing = [r["path"] for r in resources if not r["description"]]
    print(f"\nDescribed {len(resources)} files in datapackage.json, data/codebook.md and outputs/README.md")
    if missing:
        print(f"{len(missing)} files have no description yet; add them to FILES in this script:")
        for m in missing:
            print(f"  {m}")


if __name__ == "__main__":
    main()
