# Licence for outputs and processed data

Everything under `outputs/` (figures, tables, summaries, 3D models) and `data/processed/` is licensed under
**Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)**.

- Licence text: https://creativecommons.org/licenses/by-nc/4.0/legalcode
- SPDX identifier: `CC-BY-NC-4.0`

**Why non-commercial.** These files are derived from the *Old Bailey Online XML Data* (Howard 2017), which is
licensed CC BY-NC 4.0 (see `data/raw/licence.txt`). Several files contain verbatim trial text: `kwic.csv`,
`review_sheet.csv`, `tables/core_cases.csv`, `tables/omission_notices.csv`, `3d/B_type_block_*_sentences.csv`,
and the whole of `data/processed/trials.parquet`. The non-commercial condition of the source applies to that text
whatever licence is put on the derived file, so all outputs carry the same licence to keep reuse simple.

**Attribution.** When reusing these files, credit both:

1. This project: Surendranathan, D. (2026) *The vanishing record: silence in Old Bailey same-sex trials,
   1674–1913* (see `CITATION.cff`).
2. The source: Howard, S. (2017) *Old Bailey Online XML Data*. University of Sheffield.
   doi:10.15131/shef.data.4775434.v2.

The code that produced these files is MIT-licensed; see `LICENSE` at the project root.
