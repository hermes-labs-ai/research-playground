"""Match two saved batch exports to the same ordered, labelled site list."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIELDS = ('row', 'label', 'url', 'result', 'page_result')
WAITING = {'PENDING', 'INCOMPLETE'}
PAGE = {'PASS', 'FAIL', 'DOWN', 'ERROR', 'NOT RUN'} | WAITING
RESULT = (PAGE - {'NOT RUN'}) | {'NO URL', 'REVIEW'}


def roster(path):
    sites = {}
    urls = set()
    for index, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        pair = line.split(maxsplit=1)
        if len(pair) != 2 or not pair[0].startswith('https://') or pair[0] in urls:
            raise ValueError(f'expected a unique HTTPS address and label on line {index}')
        urls.add(pair[0])
        sites[str(index)] = tuple(pair)
    if not sites:
        raise ValueError('empty roster')
    return sites


def read_export(path, sites):
    rows = {}
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        names = reader.fieldnames or []
        if not set(FIELDS) <= set(names) or len(names) != len(set(names)):
            raise ValueError('missing or repeated column name')
        for record in reader:
            if None in record or None in record.values():
                raise ValueError(f'wrong number of fields at line {reader.line_num}')
            key = record['row']
            if key in rows or key not in sites:
                raise ValueError(f'duplicate or unplanned row at line {reader.line_num}')
            if sites[key] != (record['url'], record['label']):
                raise ValueError(f'address or label changed for row {key}')
            result, page = record['result'], record['page_result']
            if result not in RESULT or page not in PAGE:
                raise ValueError(f'unknown status for row {key}')
            if result == 'PASS' and page not in ({'PASS', 'NOT RUN'} | WAITING):
                raise ValueError(f'inconsistent pass for row {key}')
            rows[key] = result, page
    if sites.keys() != rows.keys():
        raise ValueError('missing rows ' + ', '.join(k for k in sites if k not in rows))
    return rows


def counts(rows):
    # Before the page check settles, the result column still describes files.
    passed = sum(r == 'PASS' and p not in WAITING for r, p in rows.values())
    decided = sum(p in {'PASS', 'FAIL'} for r, p in rows.values())
    both = sum(r == p == 'PASS' for r, p in rows.values())
    return f'batch passes {passed}, page verdicts {decided}, passes with a page pass {both}'


def compare(plan, first, second):
    sites = roster(plan)
    a, b = (read_export(path, sites) for path in (first, second))
    lines = [f'{len(sites)} planned sites', 'A  ' + counts(a), 'B  ' + counts(b), '',
             'Row  A (result / page)      B (result / page)']
    for key in sites:
        left, right = ' / '.join(a[key]), ' / '.join(b[key])
        lines.append(f'{key:>3}  {left:<23}{right}')
    return '\n'.join(lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, default=ROOT / 'sites.txt')
    parser.add_argument('--first', type=Path, default=ROOT / 'files.csv')
    parser.add_argument('--second', type=Path, default=ROOT / 'pages.csv')
    args = parser.parse_args()
    try:
        print(compare(args.plan, args.first, args.second))
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
