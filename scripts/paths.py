"""
Every path the scripts read or write, in one place.

Layout (relative to the project root):
  data/raw/                 the bulk download, exactly as unzipped (never edited)
  data/raw/api/             single records fetched from the live API
  data/processed/           tables built from data/raw/ by 02_parse.py
  data/annotations/         hand-coded files (e.g. the coded review sheet)
  data/sample/              synthetic test data from make_sample.py
  outputs/pipeline/         results of 03_analyse.py and 01_download.py probe
  outputs/analysis/         results of notebooks/01_oldbailey_analysis.ipynb
  outputs/silence/          results of notebooks/02_silence_analysis.ipynb

Environment overrides (all optional):
  OB_PROJECT   project root
  OB_RAW_DIR   folder holding the bulk XML
  OB_DATA      the parsed trials table (read by 03_analyse.py, written by 02_parse.py)
  OB_OUT       where 03_analyse.py writes its outputs
"""
import os
from pathlib import Path

ROOT = Path(os.environ.get("OB_PROJECT", Path(__file__).resolve().parents[1]))

DATA = ROOT / "data"
RAW = Path(os.environ.get("OB_RAW_DIR", DATA / "raw"))
API_RECORDS = DATA / "raw" / "api"
PROCESSED = DATA / "processed"
ANNOTATIONS = DATA / "annotations"
SAMPLE = DATA / "sample"
TRIALS = Path(os.environ.get("OB_DATA", PROCESSED / "trials.parquet"))
TRIALS_CSV = TRIALS.with_name("trials.csv.gz")   # fallback when pyarrow is missing

OUTPUTS = ROOT / "outputs"
PIPELINE_OUT = Path(os.environ.get("OB_OUT", OUTPUTS / "pipeline"))


def xml_files(src):
    # Session and Ordinary's Account files; skips macOS zip debris (__MACOSX/, ._*.xml).
    return sorted(p for p in Path(src).rglob("*.xml")
                  if "__MACOSX" not in p.parts and not p.name.startswith("._"))
