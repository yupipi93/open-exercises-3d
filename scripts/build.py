#!/usr/bin/env python3
"""data/exercises/*.json (what people edit) -> every other file of data/ and docs/index.json. Only the standard library.

    python3 scripts/build.py            writes them
    python3 scripts/build.py --check    writes nothing; exit 1 if one of them is not up to date
"""
import csv, io, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FULL = ['en', 'es', 'fr', 'de', 'it', 'pt']
STATUS = ('source', 'project', 'machine', 'community')


def order(i):
    """wger-N and everkinetic-N by their number, then community-<name> and gw-<name> by name"""
    head, rest = i.split('-', 1)
    return (head, int(rest) if rest.isdigit() else 0, rest)


def load():
    folder = os.path.join(ROOT, 'data', 'exercises')
    ids = sorted((f[:-5] for f in os.listdir(folder) if f.endswith('.json')), key=order)
    return [json.load(open(os.path.join(folder, i + '.json'), encoding='utf-8')) for i in ids]


def dump(x, indent=None):
    return json.dumps(x, ensure_ascii=False, indent=indent, separators=None if indent else (',', ':')) + '\n'


def outputs(ex, meta):
    head = {k: meta[k] for k in ('name', 'version', 'license', 'url')}
    langs = sorted({l for r in ex for k in ('name', 'steps', 'description') for l in r[k]}, key=lambda l: (FULL.index(l) if l in FULL else 9, l))
    counts = {}
    for l in langs:
        counts[l] = {k: {s: sum(r['provenance'].get(k, {}).get(l, {}).get('status') == s for r in ex) for s in STATUS} for k in ('name', 'steps', 'description')}
    out = {'data/exercises.json': dump({**head, 'count': len(ex), 'languages': langs, 'exercises': ex})}
    for l in langs:
        rows = []
        for r in ex:
            row = {'id': r['id']}
            for k in ('name', 'steps', 'description'):
                if l in r[k]:
                    p = r['provenance'][k][l]
                    row[k] = r[k][l]
                    row.setdefault('credits', {})[k] = {x: p[x] for x in ('status', 'from', 'author', 'license') if x in p}
            if len(row) > 1:
                rows.append(row)
        out[f'data/lang/{l}.json'] = dump({**head, 'language': l, 'count': len(rows), 'exercises': rows})
    f = io.StringIO()
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['id', 'region', 'kind', 'pattern', 'equipment', 'machine', 'primary_muscles', 'secondary_muscles']
               + [f'{k}_{l}{s}' for l in FULL for k in ('name', 'steps') for s in ('', '_status')] + ['thumb', 'card', 'animation', 'license_name_en', 'author_name_en', 'license_steps_en', 'author_steps_en'])
    for r in ex:
        im, pv = r['images'] or {}, r['provenance']
        row = [r['id'], '|'.join(r['region']), r['movement']['kind'], r['movement']['pattern'] or '', '|'.join(r['equipment']), r['machine'] or '', '|'.join(r['muscles']['primary']), '|'.join(r['muscles']['secondary'])]
        for l in FULL:
            row += [r['name'].get(l, ''), pv['name'].get(l, {}).get('status', ''), ' | '.join(r['steps'].get(l, [])), pv.get('steps', {}).get(l, {}).get('status', '')]
        row += [im.get('thumb', ''), im.get('card', ''), im.get('animation', '')]
        for k in ('name', 'steps'):
            row += [pv.get(k, {}).get('en', {}).get(x, '') for x in ('license', 'author')]
        w.writerow(row)
    out['data/exercises.csv'] = f.getvalue()
    out['data/index.json'] = dump({**head, 'count': len(ex), 'languages': langs, 'full_languages': FULL, 'texts_by_status': counts,
        'pictures': {'exercises_with_pictures': sum(bool(r['images']) for r in ex), 'animations': sum(bool(r['images'] and r['images'].get('animation')) for r in ex)},
        'without_steps': [r['id'] for r in ex if not r['steps']], 'without_pictures': [r['id'] for r in ex if not r['images']], 'ids': [r['id'] for r in ex]}, 1)
    people = {}
    for r in ex:
        for f in r['provenance'].values():
            for p in f.values():
                if p['source'] == 'wger':
                    for a in p['author'].replace(' (wger.de)', '').split(', '):
                        people.setdefault(a, set()).add(r['id'])
    out['AUTHORS.md'] = ('# Authors of the wger texts\n\nMade by `scripts/build.py` from the credits of each record. Each text names its own authors in `provenance`.\n'
        'Where wger shows a mail address as the name, only the part before the @ is kept.\n\n| Author at wger.de | Exercises |\n|---|---:|\n'
        + ''.join(f'| {a.replace("|", "/")} | {len(i)} |\n' for a, i in sorted(people.items(), key=lambda x: (-len(x[1]), x[0].lower()))))
    # What the gallery needs to draw and search the list, small enough to load at once.
    out['docs/index.json'] = dump({'version': meta['version'], 'exercises': [dict(i=r['id'], n={l: r['name'][l] for l in FULL if l in r['name']}, k=r['movement']['kind'], q=r['equipment'],
        r=r['region'], m=[m for m, v in sorted(r['muscles']['groups'].items(), key=lambda x: -x[1]) if v >= .5], p=0 if not r['images'] else 2 if r['images'].get('animation') else 1) for r in ex]})
    return out


if __name__ == '__main__':
    meta = json.load(open(os.path.join(ROOT, 'data', 'meta.json'), encoding='utf-8'))
    out, stale = outputs(load(), meta), []
    for path, text in out.items():
        p = os.path.join(ROOT, path)
        if '--check' in sys.argv:
            if not os.path.exists(p) or open(p, encoding='utf-8', newline='').read() != text:
                stale.append(path)
        else:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'w', encoding='utf-8', newline='').write(text)
    print('not up to date: ' + ', '.join(stale) if stale else f'{len(out)} files ' + ('up to date' if '--check' in sys.argv else 'written'))
    sys.exit(1 if stale else 0)
