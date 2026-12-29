"""Create an operator-local trained-rank index from reviewed TBC metadata."""
import argparse
import json
import os
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'community'))
from talent_resolution import compile_aliases
from talent_pack import fingerprint, validate


def select_rows(talents, lines):
    selected = []
    for line in lines:
        fields = line.rstrip('\r\n').split('\t')
        if len(fields) != 5 or any(not x.isascii() or not x.isdecimal() or len(x) > 10 for x in fields):
            raise ValueError('Expected five unsigned integers per tab-separated row')
        row = list(map(int, fields))
        root = talents.get(str(row[2]))
        if root and len(root) == 7 and root[2:4] == [1, 1]:
            selected.append(row)
    aliases = compile_aliases(talents, selected)
    keep = set(aliases) | set(aliases.values())
    result = {'format': 'talent-chains/1', 'catalog': fingerprint(talents),
              'chains': sorted(row for row in selected if str(row[0]) in keep)}
    result['coverage']=fingerprint(result['chains'])
    validate(talents, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sheet', type=Path)
    parser.add_argument('tsv', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if any(p.is_symlink() or not p.is_file() or p.stat().st_size > 32000000
           for p in (args.sheet, args.tsv)):
        raise SystemExit('Check private, regular input files with a maximum size of 32 MB each.')
    try:
        with args.tsv.open(encoding='ascii') as stream:
            data = select_rows(json.loads(args.sheet.read_text(encoding='utf-8'))['talents'], stream)
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError, RecursionError):
        raise SystemExit('Check sheet.json, matching TBC build, TSV column order and complete chains.') from None
    with args.output.open('x', encoding='utf-8') as f:
        json.dump(data, f, separators=(',', ':'))
        f.write('\n')
    print('Prepared', len(data['chains']), 'verified chain rows. Review locally before use.')


if __name__ == '__main__':
    try:
        main()
    except FileExistsError:
        raise SystemExit('Output exists. Choose a fresh private file.') from None
    except OSError:
        raise SystemExit('Check local file access and free space. Discard incomplete output.') from None
