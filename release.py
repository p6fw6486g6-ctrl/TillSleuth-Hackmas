"""Deterministic public candidate source packaging. The allowlist is exhaustive."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo

ROOT=Path(__file__).resolve().parent
FILES=sorted("""artwork.py test_art.py 01_bowl_back_shadow.png 02_mint_detective.png 03_vanilla_mr_chill.png 04_chocolate_toppings.png 05_bowl_front_rim.png 06_single_cherry.png JUDGE.md OPERATOR.md PARITY.md build_guest.py route-hashes.json serve.py test_snapshot.py README.md SUBMISSION.md SHA256SUMS VALIDATION.md
answers.json app.py browser_check.py direct_check.py freeze.py guest_service.py
index.html ledger.py manifest_check.py owner_agent.py recorded-test.json
release.py source-manifest.json statements.json test_agent.py test_close.py
test_fee_basis.py test_gemini.py test_record.py test_service.py ui.js""".split())
MANIFEST='MANIFEST.sha256'

def contents():
    files={}
    for name in FILES:
        path=ROOT/name
        if path.is_symlink() or not path.is_file():
            raise ValueError(name)
        files[name]=path.read_bytes()
    hashes=[sha256(files[n]).hexdigest() for n in FILES]
    if len(set(hashes))!=len(FILES):
        raise ValueError('Duplicate release contents')
    files[MANIFEST]=''.join(f'{h}  {n}\n' for h,n in zip(hashes,FILES)).encode()
    return files

def build(files,target):
    with ZipFile(target,'w') as archive:
        for name,data in sorted(files.items()):
            entry=ZipInfo('TillSleuth/'+name,(2026,12,27,0,0,0))
            entry.create_system=3
            entry.external_attr=0o100644 << 16
            archive.writestr(entry,data)
    print(sha256(target.read_bytes()).hexdigest(),target.name)

if __name__=='__main__':
    if sys.argv[1:] not in (['verify'],['build']):
        raise SystemExit('Use verify or build')
    files=contents()
    if files[MANIFEST]!=(ROOT/MANIFEST).read_bytes():
        raise SystemExit('Manifest mismatch')
    print(len(FILES),'unique payloads verified')
    if sys.argv[1]=='build':
        build(files,ROOT.parent/'TillSleuth-RC3-Source-rebuilt.zip')
