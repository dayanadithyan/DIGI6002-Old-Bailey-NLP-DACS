# The vanishing record: same-sex trials at the Old Bailey, 1674–1913

A reproducible pipeline and two notebooks that study how the *Proceedings of the Old Bailey*
recorded, and then stopped recording, trials for same-sex offences. They look at the same trials
through two lenses:

- **Tagged:** the court's own offence codes (sodomy, assault with sodomitical intent).
- **Keyword:** the trial text matches a lexicon of legal terms, slang ("molly"),
  euphemisms ("unnatural crime") and later indecency charges.

The gap between the two lenses, and the printed record's growing silence, are the central findings.
`notebooks/02_silence_analysis.ipynb` measures the silence. It tests the effect of guilty pleas and
turns the results into three 3D-printable objects.

**Author:** Dayan Surendranathan · **Code licence:** MIT · **Outputs licence:** CC BY-NC 4.0 ·
**Source data:** Howard (2017), doi:10.15131/shef.data.4775434.v2, CC BY-NC 4.0

## Layout

```text
.
├── README.md               this file
├── CITATION.cff            how to cite the project (machine-readable)
├── LICENSE                 MIT, for the code
├── datapackage.json        every data file: description, columns, size, SHA-256 (generated)
├── requirements.txt        minimum package versions
├── requirements-lock.txt   exact versions used to make outputs/ (Python 3.12.10)
├── scripts/                command-line pipeline
│   ├── paths.py            every path the scripts use, in one place
│   ├── lexicon.py          the search terms (edit here)
│   ├── 01_download.py      fetch the bulk XML (and optional API checks)
│   ├── 02_parse.py         XML -> data/processed/trials.parquet
│   ├── 03_analyse.py       tables, figures, review sheet -> outputs/pipeline/
│   ├── object_a2.py        Object A2, the testimony column (needs notebook 02 outputs)
│   ├── object_a3.py        Object A3, A2 without supports or posts (needs notebook 02 outputs)
│   ├── scale_h2d.py        optional: 3x copies of the 3D objects for a Bambu H2D
│   ├── build_metadata.py   writes datapackage.json, data/codebook.md, outputs/README.md
│   └── make_sample.py      synthetic test data
├── notebooks/
│   ├── 01_oldbailey_analysis.ipynb   standalone: download, parse, two-lens analysis -> outputs/analysis/
│   └── 02_silence_analysis.ipynb     silence, plea control, 3D objects -> outputs/silence/
├── data/
│   ├── README.md           source, licence, checksum, provenance
│   ├── codebook.md         every column of the trials table (generated)
│   ├── raw/                the download, untouched
│   ├── processed/          trials.parquet (rebuildable)
│   └── annotations/        your hand-coded files
└── outputs/
    ├── README.md           catalogue of every output file (generated)
    ├── LICENSE.md          CC BY-NC 4.0, and why
    ├── pipeline/           from scripts/03_analyse.py
    ├── analysis/           from notebooks/01_oldbailey_analysis.ipynb
    └── silence/            from notebooks/02_silence_analysis.ipynb (incl. 3d/ STL files)
```

Every script and notebook finds the project root by itself, so they work from any working directory.
Each one can also be pointed elsewhere with environment variables: `OB_PROJECT` (root), `OB_RAW_DIR` (XML
folder), `OB_DATA` (trials table) and `OB_OUT` (where that step writes).

## Setup

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-lock.txt                   # exact versions; or requirements.txt for minimums
```

In VS Code or Jupyter, choose the `.venv` interpreter as the notebook kernel.

## Run

```bash
python scripts/01_download.py bulk      # ~330 MB; resumes if interrupted; check the SHA-256 in data/README.md
python scripts/02_parse.py              # XML -> data/processed/trials.parquet (one row per trial)
python scripts/03_analyse.py            # tables, figures, review sheet, summary.md -> outputs/pipeline/
python scripts/build_metadata.py        # refresh datapackage.json, data/codebook.md, outputs/README.md
```

Then run both notebooks top to bottom: `notebooks/01_oldbailey_analysis.ipynb`, then
`notebooks/02_silence_analysis.ipynb`. Notebook 01 also downloads and parses the data if
`data/processed/trials.parquet` is missing. Run `build_metadata.py` again after the notebooks so the
checksums match the new outputs.

Optional:

```bash
python scripts/01_download.py probe                   # live-API hit counts per term -> outputs/pipeline/api_probe.json
python scripts/01_download.py record t17260420-64     # one full record -> data/raw/api/
```

**3D objects.** Notebook 02 writes objects A, B and C to `outputs/silence/3d/`. The two redesigned
columns, and the large-format copies, come from scripts that read the notebook's outputs:

```bash
python scripts/object_a2.py     # Object A2, the testimony column
python scripts/object_a3.py     # Object A3, A2 without supports or posts
python scripts/scale_h2d.py     # 3x copies of every object for the Bambu H2D -> outputs/silence/3d/H2D/
```

For the H2D, print A3, B and C (`C_void_relief`). All three print without supports or free-standing
posts. Each object has a single-piece STL and a `*_multipart/` folder for multi-colour prints.

**Check your install first (optional).** `scripts/make_sample.py` writes a few dozen *synthetic*
Old Bailey-shaped files, so you can test the pipeline in seconds without touching the real data or outputs:

```bash
python scripts/make_sample.py                                     # -> data/sample/xml/
export OB_DATA=data/sample/trials.parquet OB_OUT=outputs/sample
python scripts/02_parse.py data/sample/xml && python scripts/03_analyse.py
unset OB_DATA OB_OUT
```

The sample is invented text. Delete `data/sample/` and `outputs/sample/` afterwards.

## Outputs

`outputs/README.md` lists every file and its columns, and `datapackage.json` holds the same information in machine-readable form. The main ones:

| File | Use |
|---|---|
| `pipeline/summary.md`, `analysis/summary.md`, `silence/summary.md` | Headline numbers for the report |
| `pipeline/review_sheet.csv` | Keyword-only cases with context snippets and a blank `include` column. **Hand-code this in week 1** |
| `pipeline/kwic.csv` | Every lexicon hit in the core set, with context |
| `pipeline/tables/core_cases.csv` | The analysis set: one row per trial, all tags and strand counts |
| `pipeline/tables/logodds_*.csv` | Distinctive-word lists (Monroe et al. 2008 log-odds, informative prior) |
| `silence/tables/length_ratio_vs_not_guilty_plea.csv` | The guilty-plea control (notebook 02, section 5b) |
| `silence/3d/*.stl` | The three 3D-printable objects, with the values they encode as CSV |

Every figure has a matching CSV, so you can rebuild charts or quote exact values.

After hand-coding the review sheet (`include` = y / n), save it as `data/annotations/review_sheet_coded.csv`.
It's an input you created, so it belongs with the data. Then:

```bash
python scripts/03_analyse.py --reviewed data/annotations/review_sheet_coded.csv
```

Notebook 01 picks the coded sheet up from the same place automatically. Other options: `--detail-start 1720
--detail-end 1789` (the window where trial texts are detailed enough for word-level analysis) and `--period 25`
(years per period for the verdict and vocabulary charts).

## Things to check on the real data (week 1)

1. **Offence codes.** `02_parse.py` prints every sexual-offence subcategory code it finds.
   Confirm the sodomy codes are caught by `TAGGED_SUBCAT_PATTERN` in `scripts/lexicon.py`.
2. **"Molly" false positives.** Bare "Molly" is a common woman's name, so it is not matched;
   only forms like *molly-house*, *mollies*, *a molly*. Still review every hit.
3. **Indecency.** Only counted when defendant and victim are both recorded as male,
   because most indecent-assault trials involve women and girls.
4. **Victims and consent.** "Assault with sodomitical intent" includes non-consensual
   assaults, some on children. Separate them in the analysis using `review_sheet.csv`
   notes and victim fields rather than counting every case as persecution.
5. **Censorship phrases.** Read a sample of `kwic.csv` rows with strand `censorship`
   and add any phrasing the court used that the lexicon misses.
6. **Bulk data vs. live site.** The bulk XML (2017) may differ slightly from the
   current website; use `01_download.py probe` counts as a sanity check, not a target.

## FAIR

| Principle | How this project meets it |
|---|---|
| **Findable** | Rich metadata in `CITATION.cff` (title, author, abstract, keywords, version) and `datapackage.json`. The source has a DOI. *Still to do:* deposit a release on Zenodo or the University of Sheffield's ORDA to get a DOI for this project, then add it to `CITATION.cff`. |
| **Accessible** | The data comes from a public, persistent source and is downloaded by a script. Licences are stated for code (`LICENSE`), outputs (`outputs/LICENSE.md`) and source data (`data/raw/licence.txt`). |
| **Interoperable** | Open formats only: CSV (UTF-8), Parquet, Markdown, PNG, STL, JSON. The tables are described in a standard schema (Frictionless Data Package) and in the codebook. The source is TEI-XML. Old Bailey trial ids are kept, so every row links back to www.oldbaileyonline.org. |
| **Reusable** | Provenance runs from raw, to processed, to outputs, with the script or notebook named at each step. SHA-256 checksums are recorded for the download and every output. Package versions are pinned. All parameters are set at the top of each script or notebook. Ethical caveats are in `data/README.md`. |

## Citation and licence

Cite this project using `CITATION.cff` (GitHub and Zenodo read it automatically). Always cite the source data
as well:

- Howard, S. (2017) *Old Bailey Online XML Data*. University of Sheffield. doi:10.15131/shef.data.4775434.v2
  (CC BY-NC 4.0).
- API documentation: https://www.dhi.ac.uk/blogs/old-bailey/api/ (only `text` and `idkey` parameters are
  documented; `size` / `from` are tested by `probe`).

Code: MIT (`LICENSE`). Outputs and processed data: CC BY-NC 4.0 (`outputs/LICENSE.md`). The outputs inherit the
source's non-commercial condition, because several of them contain verbatim trial text.
