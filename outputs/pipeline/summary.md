# Headline numbers

- Trials parsed: 197,751 (1674-1913)
- Same-sex offence trials (core set): 1,517, spanning 1674-1913; busiest decade 1890s
- By lens: tagged_only 678, both 441, keyword_only 398
- Keyword-only cases were officially tagged as: extortion (89), indecentAssault (83), highwayRobbery (57), robbery (35), murder (25), grandLarceny (19)
- Tagged cases: 1,119; guilty share 56%
- Blackmail-pattern trials (threat/accusation + sodomy terms): 145
- Core trials with censorship language: 1% overall

## Censorship and length by decade

|   decade |   core_trials |   core_censored_share |   core_median_words |   all_trials_median_words |
|---------:|--------------:|----------------------:|--------------------:|--------------------------:|
|     1670 |             8 |                    0% |                 194 |                       105 |
|     1690 |             4 |                    0% |                 288 |                        96 |
|     1700 |             3 |                    0% |                 330 |                        88 |
|     1710 |             6 |                    0% |                 225 |                       105 |
|     1720 |            42 |                    0% |                 294 |                        90 |
|     1730 |            20 |                    0% |                 843 |                        52 |
|     1740 |            11 |                    0% |                 960 |                       188 |
|     1750 |            12 |                    0% |                2078 |                       292 |
|     1760 |             8 |                    0% |                5283 |                       350 |
|     1770 |            23 |                    0% |                2693 |                       215 |
|     1780 |            37 |                    8% |                2459 |                       381 |
|     1790 |            33 |                    9% |                1050 |                       567 |
|     1800 |            22 |                    0% |                 116 |                       447 |
|     1810 |            26 |                    8% |                 275 |                       271 |
|     1820 |            26 |                    0% |                  32 |                       279 |
|     1830 |            62 |                    2% |                  24 |                       297 |
|     1840 |           102 |                    0% |                  21 |                       253 |
|     1850 |            90 |                    4% |                  28 |                       369 |
|     1860 |            65 |                    0% |                  30 |                       394 |
|     1870 |            72 |                    1% |                  30 |                       399 |
|     1880 |           130 |                    2% |                  32 |                       385 |
|     1890 |           315 |                    0% |                  29 |                        73 |
|     1900 |           303 |                    0% |                  35 |                       124 |
|     1910 |            97 |                    0% |                  48 |                       226 |

## Most distinctive words vs other sexual (1720-1789, 153 vs 404 trials)

him, he, his, we, prosecutor, them, says, man, crime, captain, sworn, money, struck, note, value, deceased, blow, breeches, stick, knife, mob, boy, robbed, other, office

## Most distinctive words vs random trials (1720-1789, 153 vs 5000 trials)

you, did, that, him, not, your, do, crime, what, commit, school, letter, constables, be, would, meet, should, captain, thing, have, if, or, says, think, now

## Next step

Code `review_sheet.csv` by hand (include = y/n), save it as `data/annotations/review_sheet_coded.csv`, then re-run with `--reviewed data/annotations/review_sheet_coded.csv` to drop false positives.