# Data

| Folder | Contents | Made by | Edit? |
|---|---|---|---|
| `raw/` | The Old Bailey bulk download, exactly as unzipped | `scripts/01_download.py bulk` | Never |
| `raw/api/` | Single records from the live API, as JSON (optional) | `scripts/01_download.py record <id>` | Never |
| `processed/trials.parquet` | One row per trial; columns in `codebook.md` | `scripts/02_parse.py` or notebook 01, section 3 | No: rebuild it |
| `annotations/` | Files you code by hand, e.g. `review_sheet_coded.csv` | You | Yes |
| `sample/` | Synthetic Old Bailey-shaped XML for testing (invented text) | `scripts/make_sample.py` | No |

Everything in `processed/` and `sample/` can be rebuilt from `raw/` and the code, so you can delete and recreate it.
`annotations/` cannot be rebuilt, so back it up.

## Source

| | |
|---|---|
| Dataset | *Old Bailey Online XML Data*, Sharon Howard (2017), University of Sheffield |
| Persistent identifier | doi:[10.15131/shef.data.4775434.v2](https://doi.org/10.15131/shef.data.4775434.v2) |
| Download URL used | https://www.dhi.ac.uk/san/data/oldbailey/oldbailey.zip |
| Licence | **CC BY-NC 4.0** (attribution, non-commercial), stated in `raw/licence.txt` |
| File used | `raw/oldbailey.zip`, 326,259,415 bytes |
| SHA-256 | `60d1e3b889089d0b47c933cf24b8db62838ab0fec793569bf516173a12622ca0` |
| Downloaded | 27 October 2026 |
| Contents | 2,163 Sessions Papers (`raw/sessionsPapers/`, one file per court session, 1674–1913) and 475 Ordinary's Accounts (`raw/ordinarysAccounts/`), TEI-XML (P4, `id=` attributes); `raw/_README.pdf` documents the markup |

To check that your copy is identical:

```bash
shasum -a 256 data/raw/oldbailey.zip      # Windows: certutil -hashfile data\raw\oldbailey.zip SHA256
```

The zip also contains a `__MACOSX/` folder of macOS metadata files. They aren't data: the download script doesn't extract them, and the parser skips them.

**Cite trials as:** *Old Bailey Proceedings Online* (www.oldbaileyonline.org, version 9.0), [month year], trial of [name] ([trial id]).

## Processed table

`processed/trials.parquet` holds one row for each `<div1 type="trialAccount">`: 197,751 trials from 1674–1913. `codebook.md` lists every column. Its checksum and the checksum of every output are recorded in `datapackage.json` at the project root, which `scripts/build_metadata.py` regenerates.

The offence, verdict and punishment codes are the Old Bailey Online project's editorial classification, added when the text was digitised. They are not the court's own categories.

## Ethics

The records name real people, including victims of sexual assault, some of them children, and defendants who were executed. The analysis reports aggregates. The outputs quote trial text only where close reading needs it. Before republishing names or excerpts, consider whether they are needed and how they are presented.
