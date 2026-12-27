#!/usr/bin/env python3
"""Conservative exact-tag retrieval. No network, no automatic approval."""
import argparse, json, sys
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('cards', type=Path)
p.add_argument('--tags', nargs='+', required=True)
p.add_argument('--limit', type=int, default=4)
p.add_argument('--production', action='store_true', help='Only records explicitly authorized for production')
a = p.parse_args()
if a.limit < 1: p.error('--limit must be positive')
try:
    rows = [json.loads(l) for l in a.cards.read_text(encoding='utf-8').splitlines() if l.strip()]
except (OSError, ValueError) as exc:
    sys.exit(f'Cannot read corpus: {exc}')
if any(not isinstance(r, dict) for r in rows): sys.exit('All cards must be JSON objects')
tags = set(a.tags)
results = []
for r in rows:
    # Conservative by default: no research-only third-party material in this writing tool.
    if r.get('layer') not in {'G', 'H'} or r.get('review_status') != 'approved' or not r.get('reviewer') or not r.get('review_date'):
        continue
    if r.get('rights_status') != 'cleared' or 'production_retrieval' not in r.get('permitted_uses', []):
        continue
    if r.get('split') not in {'development', 'train'} or not r.get('source_id') or not r.get('card_id'):
        continue
    if not all(r.get(k) for k in ('context_before', 'context_after', 'mechanism', 'turns')):
        continue
    score = len(tags.intersection(r.get('tags', [])))
    if score:
        results.append((score, r))
results.sort(key=lambda x: (-x[0], x[1]['card_id']))
selected, seen = [], set()
for score, r in results:
    if r['source_id'] in seen: continue
    selected.append({'score': score, **r})
    seen.add(r['source_id'])
    if len(selected) >= a.limit: break
print(json.dumps({'status': 'ok' if selected else 'no_eligible_match', 'cards': selected}, ensure_ascii=False, indent=2))
