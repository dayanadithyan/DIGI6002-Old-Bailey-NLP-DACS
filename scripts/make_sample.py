"""Build small synthetic files shaped like Old Bailey TEI-XML (P4, id= attributes).

Usage: python scripts/make_sample.py [out_dir]     # default data/sample/xml
"""
import random, sys
from pathlib import Path

from paths import SAMPLE
random.seed(1)
out = Path(sys.argv[1]) if len(sys.argv) > 1 else SAMPLE / "xml"; out.mkdir(parents=True, exist_ok=True)
FILLER = ("the prisoner was seen in the street near the house of the prosecutor and the "
          "constable took him into custody the witness deposed that she knew him well ").split()
def filler(n): return " ".join(random.choice(FILLER) for _ in range(n))

def person(tid, n, typ, g, name):
    pid = f"{tid}-{'defend' if typ=='defendantName' else 'victim'}{n}"
    return pid, (f'<persName id="{pid}" type="{typ}">{name}'
                 f'<interp inst="{pid}" type="gender" value="{g}"/></persName>')

def trial(tid, date, off_cat, off_sub, body, verdict, pun=None, defg="male", vicg=None):
    did, d = person(tid, 1, "defendantName", defg, "John Smith")
    v = ""
    if vicg:
        _, v = person(tid, 2, "victimName", vicg, "Thomas Brown")
    pun_xml = (f'<rs id="{tid}-pun3" type="punishmentDescription">'
               f'<interp inst="{tid}-pun3" type="punishmentCategory" value="{pun[0]}"/>'
               f'<interp inst="{tid}-pun3" type="punishmentSubcategory" value="{pun[1]}"/>'
               f'{pun[1]}</rs>') if pun else ""
    return (f'<div1 type="trialAccount" id="{tid}">'
            f'<interp inst="{tid}" type="date" value="{date}"/>'
            f'<p>{d}, was indicted for <rs id="{tid}-off1" type="offenceDescription">'
            f'<interp inst="{tid}-off1" type="offenceCategory" value="{off_cat}"/>'
            f'<interp inst="{tid}-off1" type="offenceSubcategory" value="{off_sub}"/>'
            f'the offence</rs> {v} {body}</p>'
            f'<p><rs id="{tid}-verdict2" type="verdictDescription">'
            f'<interp inst="{tid}-verdict2" type="verdictCategory" value="{verdict}"/>'
            f'{verdict}</rs> {pun_xml}</p></div1>')

sessions = {}
def add(year, i, *a, **k):
    date = f"{year}0115"
    tid = f"t{date}-{i}"
    sessions.setdefault(date, []).append(trial(tid, date, *a, **k))
    return tid

early = ("committing the abominable sin of sodomy with Thomas Brown. Witness: I went to the "
         "molly-house in Field Lane where the mollies met; they called him a molly and kissed "
         "and used vile expressions. {f}")
late = "for an unnatural offence. The evidence in this case was unfit for publication. {f}"
tagged_ids = []
n = 1
for year in [1721, 1726, 1726, 1730, 1745, 1760, 1776, 1785]:
    tagged_ids.append(add(year, n, "sexual", "sodomy", early.format(f=filler(400)),
                          random.choice(["guilty", "notGuilty"]), pun=("death", "executed"), vicg="male")); n += 1
for year in [1800, 1812, 1825, 1835, 1850, 1870, 1890, 1905]:
    add(year, n, "sexual", random.choice(["sodomy", "assaultWithSodomiticalIntent"]),
        late.format(f=filler(30)), random.choice(["guilty", "notGuilty"]),
        pun=("imprison", "hardLabour"), vicg="male"); n += 1
# keyword-only: extortion / blackmail and theft at a molly-house
add(1730, n, "theft", "extortion", "threatening to accuse him of sodomy unless he paid money. " + filler(200), "guilty", pun=("miscPunish","pillory")); n += 1
add(1726, n, "theft", "pocketpicking", "he picked a pocket at a molly house in Holborn. " + filler(150), "guilty"); n += 1
add(1752, n, "breakingPeace", "assault", "for an assault with an attempt to commit an unnatural crime. " + filler(150), "guilty", vicg="male"); n += 1
# late indecent assault: male-male counts, male-female does not
add(1895, n, "sexual", "indecentAssault", "for indecently assaulting Thomas Brown. " + filler(40), "guilty", vicg="male"); n += 1
add(1895, n, "sexual", "indecentAssault", "for indecently assaulting Mary Brown. " + filler(40), "guilty", vicg="female"); n += 1
# false-positive check: a woman named Molly
add(1760, n, "theft", "grandLarceny", "Molly Jones deposed that she lost a cloak. " + filler(120), "guilty", defg="female"); n += 1
# other sexual offences + background thefts
for year in range(1720, 1910, 5):
    add(year, n, "sexual", "rape", "for a rape. " + ("The evidence was of too indecent a nature to be published. " if year > 1790 else filler(200)) + filler(40), "notGuilty", vicg="female"); n += 1
    for _ in range(6):
        add(year, n, "theft", "grandLarceny", "for stealing a silver watch value 40s. " + filler(random.randint(80, 600)),
            random.choice(["guilty","notGuilty"]), pun=("transport","")); n += 1

# punishment summary for one early trial (tests defendant-id linking)
first = tagged_ids[0]; date = first[1:9]
sessions[date].append(f'<div1 type="punishmentSummary" id="s{date}-1"><p>'
    f'<rs id="s{date}-pun9" type="punishmentDescription">'
    f'<interp inst="s{date}-pun9" type="punishmentCategory" value="miscPunish"/>'
    f'<interp inst="s{date}-pun9" type="punishmentSubcategory" value="pillory"/>pilloried</rs>'
    f'<join result="defendantPunishment" targets="{first}-defend1 s{date}-pun9"/></p></div1>')

for date, divs in sessions.items():
    (out / f"{date}.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?><TEI.2><text><body>'
        f'<div0 type="sessionsPaper" id="{date}">{"".join(divs)}</div0></body></text></TEI.2>')
print(f"wrote {len(sessions)} session files, {n-1} trials")
