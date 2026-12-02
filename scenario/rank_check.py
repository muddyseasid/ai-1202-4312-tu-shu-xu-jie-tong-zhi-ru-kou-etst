"""Read-only ranking/recall comparison for the continuation scenario.

Runs the repository's own query-understanding + retrieval stages against the
persistent operator ledger at /workspace/state/catalog.sqlite3 and prints how
the alias repoint changes terms, per-lane scores and fused ranks.
"""
import json
import sys

sys.path.insert(0, '/workspace/src')

from renewalerts.desk import Desk, principal
from renewalerts.reminder_launches.service import head
from renewalerts.reader_request.service import prepare
from renewalerts.reader_strata.service import decide
from renewalerts.notice_candidates.service import retrieve
from renewalerts.notice_candidates.contracts import visible_listing
from renewalerts.notice_candidates.postings import Postings, rank_fuse
from renewalerts.exposure_monitor.service import snapshot
from renewalerts.primitives import RequestFrame, stable

DB = '/workspace/state/catalog.sqlite3'
AT = 1796176810  # just after the previous order, before observed-4 at +30s
RAW_QUESTION = '看 还能借'  # the previous order's stored original question
FACTS = {'reader': 'card-00912', 'branch': 'junior', 'renewals_left': 2,
         'mode': 'sms', 'exclude_group': 'reminder'}

desk = Desk(DB)
reader = principal('reader', 'local-console')
message = {'request': 'rank-probe', 'query': RAW_QUESTION, 'at': AT,
           'limit': 6, 'facts': FACTS}
frame = RequestFrame.read(message, reader)

report = {}
with desk.store.transaction() as conn:
    for seq in (1, 2):
        edition = head(conn, seq)
        live = snapshot(conn, edition, AT)
        terms = prepare(frame, edition)
        supply = retrieve(terms, edition, frame, live)

        rows = [row for _, row in sorted(edition.rows.items())
                if visible_listing(row, frame.actor, AT, live.states.get(row['key']))]
        postings = Postings(rows)
        eligible = postings.eligible(terms.excluded)
        lex = postings.lexical(terms.positive, eligible)
        anchor = postings.secondary(terms.positive, eligible)
        fused = rank_fuse({'lexical': lex, 'anchor': anchor}, max(16, frame.size * 4))

        decision = decide(supply, live, frame, terms)
        report[f'edition-{seq}'] = {
            'stamp': edition.stamp[:16],
            'aliases': edition.aliases,
            'row_keys': sorted(edition.rows),
            'tombstones': edition.tombstones,
            'terms_original': terms.original,
            'terms_effective': terms.changed,
            'positive': list(terms.positive),
            'excluded': list(terms.excluded),
            'rewrites': [{'surface': s.surface, 'replacement': s.replacement,
                          'priority': s.priority} for s in terms.rewrites],
            'visible_rows_at_at': [r['key'] for r in rows],
            'lane_counts': supply.route_counts,
            'lexical_raw': {k: round(v, 6) for k, v in sorted(lex.items())},
            'anchor_raw': {k: round(v, 6) for k, v in sorted(anchor.items())},
            'fused': {k: {'score': round(v[0], 6), 'routes': list(v[1])}
                      for k, v in sorted(fused.items(), key=lambda kv: (-kv[1][0], kv[0]))},
            'retrieval_order': [{'key': h.row['key'], 'revision': h.row['revision'],
                                 'fused_score': round(h.score, 6), 'routes': list(h.routes),
                                 'overlap': list(h.overlap)} for h in supply.hits],
            'policy_allowed': [{'key': d.hit.row['key'], 'revision': d.hit.row['revision'],
                                'reason': d.reason, 'channel': d.details.get('channel'),
                                'variant': d.details.get('variant')}
                               for d in decision.allowed],
            'policy_withheld': [{'key': d.hit.row['key'], 'reason': d.reason}
                                for d in decision.withheld],
        }

print(json.dumps(report, ensure_ascii=False, indent=2))
