"""
Step 1 - Get the data.

Two jobs:
  bulk   Download the Old Bailey TEI-XML bulk dataset (Howard 2017, CC BY-NC 4.0)
         and unzip it into data/raw/. This is the main dataset for the project.
  probe  Query the live Old Bailey API for each lexicon term and record how many
         records it reports. Also tests whether the (undocumented) paging
         parameters `size` and `from` work. Use the counts as a cross-check
         against what the local pipeline finds.
  record Fetch one full record by id (for close reading), e.g. t17260420-64,
         into data/raw/api/.

Usage:
  python scripts/01_download.py bulk
  python scripts/01_download.py probe
  python scripts/01_download.py record t17260420-64
"""
import json
import sys
import time
import zipfile

import requests

from lexicon import API_PROBE_TERMS
from paths import API_RECORDS, PIPELINE_OUT as OUT, RAW, xml_files

BULK_URL = "https://www.dhi.ac.uk/san/data/oldbailey/oldbailey.zip"
API = "https://www.dhi.ac.uk/api/data"
HEADERS = {"User-Agent": "oldbailey-class-project (academic research; polite rate)"}
PAUSE = 1.0  # seconds between API calls - be polite to a free academic service


def download_bulk():
    RAW.mkdir(parents=True, exist_ok=True)
    zpath = RAW / "oldbailey.zip"

    # Resume a partial download if one exists.
    have = zpath.stat().st_size if zpath.exists() else 0
    headers = dict(HEADERS)
    if have:
        headers["Range"] = f"bytes={have}-"
    with requests.get(BULK_URL, headers=headers, stream=True, timeout=60) as r:
        if r.status_code == 416:
            print("Zip already fully downloaded.")
        else:
            r.raise_for_status()
            mode = "ab" if r.status_code == 206 else "wb"
            total = int(r.headers.get("Content-Length", 0)) + (have if mode == "ab" else 0)
            done = have if mode == "ab" else 0
            with open(zpath, mode) as f:
                for chunk in r.iter_content(chunk_size=1 << 20):
                    f.write(chunk)
                    done += len(chunk)
                    if total:
                        print(f"\r  {done/1e6:,.0f} / {total/1e6:,.0f} MB", end="")
            print()

    print("Unzipping ...")
    with zipfile.ZipFile(zpath) as z:
        z.extractall(RAW, members=[m for m in z.namelist() if not m.startswith("__MACOSX/")])
    n = len(xml_files(RAW))
    print(f"Done: {n:,} XML files under {RAW}")


def _get(endpoint, params):
    r = requests.get(f"{API}/{endpoint}", params=params, headers=HEADERS, timeout=60)
    r.raise_for_status()
    time.sleep(PAUSE)
    return r.json()


def _total(js):
    t = js.get("hits", {}).get("total", 0)
    return t.get("value", t) if isinstance(t, dict) else t


def probe_api():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for term in API_PROBE_TERMS:
        try:
            js = _get("oldbailey_record", {"text": term})
            rows.append({"term": term, "api_hits": _total(js)})
        except Exception as e:  # keep going if one term fails
            rows.append({"term": term, "api_hits": None, "error": str(e)})
        print(rows[-1])

    # Paging test: does `size`/`from` change what comes back?
    paging = {}
    try:
        a = _get("oldbailey_record", {"text": "sodomy", "size": 50})
        b = _get("oldbailey_record", {"text": "sodomy", "size": 10, "from": 10})
        ids_a = [h.get("_id") for h in a["hits"]["hits"]]
        ids_b = [h.get("_id") for h in b["hits"]["hits"]]
        paging = {
            "size_param_works": len(ids_a) > 10,
            "from_param_works": bool(ids_b) and ids_b[0] != ids_a[0],
            "first_hit_fields": list(a["hits"]["hits"][0].get("_source", {}).keys())
            if a["hits"]["hits"] else [],
        }
    except Exception as e:
        paging = {"error": str(e)}
    print("Paging test:", paging)

    with open(OUT / "api_probe.json", "w") as f:
        json.dump({"term_counts": rows, "paging": paging}, f, indent=2)
    print(f"Saved {OUT / 'api_probe.json'}")


def fetch_record(idkey):
    API_RECORDS.mkdir(parents=True, exist_ok=True)
    js = _get("oldbailey_record_single", {"idkey": idkey})
    path = API_RECORDS / f"record_{idkey}.json"
    path.write_text(json.dumps(js, indent=2))
    print(f"Saved {path}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "bulk"
    if cmd == "bulk":
        download_bulk()
    elif cmd == "probe":
        probe_api()
    elif cmd == "record" and len(sys.argv) > 2:
        fetch_record(sys.argv[2])
    else:
        print(__doc__)
