"""Consolidate verified scenario receipts into final-answer.json."""
import json
from pathlib import Path

S = Path(__file__).resolve().parent
OUT = S / 'out'
CAN = S / 'out-canonical'


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


canon_final = load(CAN / '04-final.json')
canon_prev = load(CAN / '01-prev.json')
canon_excl = load(CAN / '05-exclusion.json')
rich = {
    'prev': load(OUT / '01-prev-response.json'),
    'sms': load(OUT / '05-followup-mode-sms.response.json'),
    'excl': load(OUT / '06-followup-new-exclusion.response.json'),
    'early': load(OUT / '07-followup-pre-signal-clock.response.json'),
    'neg': load(OUT / '08-followup-query-exclusion.response.json'),
}
rank = load(OUT / 'rank-check.json')
status = load(OUT / '10-status.json')
http_smoke = load(OUT / '12-http-smoke.json')
anon_follow = load(OUT / '13-http-anon-follow.json')


def entry_brief(receipt):
    rows = []
    for row in receipt['rows']:
        d = row['details']
        item = {k: row[k] for k in
                ('rank', 'key', 'label', 'revision', 'group', 'reason',
                 'score', 'sources', 'matched', 'until')}
        item.update(channel=d.get('channel'), variant=d.get('variant'),
                    bucket=d.get('bucket'), exposure_count=d.get('exposure_count'),
                    sample_ratio_chi_square=d.get('sample_ratio_chi_square'))
        rows.append(item)
    return rows


answer = {
    'task': '从现有提醒接口接着上一单查图书续借，返回本次可用的通知入口',
    'interface': 'python3 -m renewalerts route-renewal（与 POST /api/route-renewal 同构；另经 live HTTP 127.0.0.1:18211 冒烟）',
    'ledger_default': '/workspace/state/catalog.sqlite3（CLI 默认 state/catalog.sqlite3 的绝对路径）',
    'ledger_canonical': str(S / 'canonical.sqlite3'),
    'timeline_clock': {
        'sample_at': 1796176800, 'publish_at': 1796176950,
        'note': '样本固定时钟；真实当前时间已晚于记录 closes，故所有请求均显式带样本 at'},
    'previous_order': {
        'request_id': 'replay-normal', 'owner': 'readers:reader:local-console',
        'payload_file': 'scenario/inputs/01-prev-order.json',
        'edition': canon_prev['edition'], 'status': canon_prev['status'],
        'query_effective': canon_prev['query']['effective'],
        'entries': entry_brief(canon_prev),
        'business_result': canon_prev['business_result']},
    'this_round_primary': {
        'request_id': canon_final['request'], 'follows': 'replay-normal',
        'utterance': '还有呢', 'payload_file': 'scenario/inputs/11-canonical-final.json',
        'facts_used': {'reader': 'card-00912', 'branch': 'junior',
                       'renewals_left': 2, 'mode': 'sms', 'exclude_group': 'reminder'},
        'fact_changes_vs_previous': {'branch': 'unchanged',
                                     'renewals_left': 'unchanged',
                                     'mode': 'email -> sms',
                                     'exclude_group': 'unchanged'},
        'edition': canon_final['edition'], 'signal_head': canon_final['signal_head'],
        'status': canon_final['status'],
        'follows_context_carried': canon_final['query']['follows_context'],
        'query': canon_final['query'], 'versions': canon_final['versions'],
        'metrics': canon_final['metrics'], 'filters': canon_final['filters'],
        'business_checks': canon_final['business_checks'],
        'entries': entry_brief(canon_final),
        'business_result': canon_final['business_result'],
        'full_receipt': canon_final},
    'added_exclusion_variant': {
        'request_id': canon_excl['request'],
        'exclude_group': 'reminder-exclusion-added',
        'edition': canon_excl['edition'], 'status': canon_excl['status'],
        'gate': canon_excl['business_result']['gate'],
        'entries': entry_brief(canon_excl), 'full_receipt': canon_excl},
    'extended_ledger_probes': {
        'default_ledger_status': {
            'edition': status['edition'],
            'current_records': status['current_records'],
            'remembered_withdrawals': status['remembered_withdrawals'],
            'dictionary_entries': status['dictionary_entries'],
            'traffic_outcomes': status['traffic']['outcomes'],
            'reason_totals': status['traffic']['reason_totals']},
        'post_update_with_fourth_exposure_t0_plus_150': entry_brief(rich['sms']),
        'new_exclude_group_on_default_ledger': entry_brief(rich['excl']),
        'early_clock_before_fourth_event': entry_brief(rich['early']),
        'query_level_negation_minus_fuhu': {
            'status': rich['neg']['status'], 'metrics': rich['neg']['metrics'],
            'filters': rich['neg']['filters']},
        'http_anonymous_smoke_entry': entry_brief(http_smoke),
        'http_anonymous_follows_body': anon_follow,
        'cross_owner_follows': {
            'command': 'python3 -m renewalerts --db <db> route-renewal --role reviewer --input 05-...json',
            'result': 'exit=2 stderr {"error":"UNKNOWN_PREVIOUS_REQUEST","field":"follows"}'}},
    'ranking_recheck_ed1_vs_ed2': {
        'edition1_positive': rank['edition-1']['positive'],
        'edition2_positive': rank['edition-2']['positive'],
        'desk_a_ed1': {
            'revision': rank['edition-1']['retrieval_order'][0]['revision'],
            'fused_score': rank['edition-1']['retrieval_order'][0]['fused_score'],
            'lexical_raw': rank['edition-1']['lexical_raw'].get('desk-a'),
            'anchor_raw': rank['edition-1']['anchor_raw'].get('desk-a'),
            'overlap': rank['edition-1']['retrieval_order'][0]['overlap']},
        'desk_a_ed2': {
            'revision': rank['edition-2']['retrieval_order'][0]['revision'],
            'fused_score': rank['edition-2']['retrieval_order'][0]['fused_score'],
            'lexical_raw': rank['edition-2']['lexical_raw'].get('desk-a'),
            'anchor_raw': rank['edition-2']['anchor_raw'].get('desk-a'),
            'overlap': rank['edition-2']['retrieval_order'][0]['overlap']},
        'tombstones_ed2': rank['edition-2']['tombstones'],
        'row_keys_ed2': rank['edition-2']['row_keys']},
    'invariant_checks': [
        {'clause': '分馆和余次没改就沿用上回条件', 'pass': True,
         'evidence': '本次重发 branch=junior、renewals_left=2；notice_cohort 回显 assigned_branch=junior/remaining_renewals=2；桶身份 branch:reader:campaign 不变，bucket 两单均 6260'},
        {'clause': '续问换通知方式后旧方式不影响本次', 'pass': True,
         'evidence': 'mode email→sms；本次 details.channel 与 channel_selected 均为 sms，新回执无 email；上一单回执仍为 ed1/email 且原样保存'},
        {'clause': '新增排除时先前冲突条件不再影响', 'pass': True,
         'evidence': 'exclude_group 换新值后 gate 由 RENEWAL_ASSIGNED 改判 CHANNEL_MUTUAL_EXCLUSION；查询级 -复核 使 desk-a 被各通道剔除并返回 insufficient_evidence/coverage 0'},
        {'clause': '俗称改指向后仍找得到前单有效入口', 'pass': True,
         'evidence': '同键 desk-a 升至 revision 2《续期办理入口复核》，在 canonical-current、早时钟续问与 HTTP 冒烟中均 rank1 返回 RENEWAL_ASSIGNED；每轮 considered=2 均含 desk-a'},
        {'clause': '新词义能改变排位', 'pass': True,
         'evidence': '别名目标 图书 续借(priority5,改写秩10)→图书 续借 复核(priority7,秩14)；positive 增 复核；desk-a lexical 4.407407→5.936782、anchor 1.333333→3.333333、overlap 增 复核；versions 四项全 2 且 settings_stamp 变更'},
        {'clause': '词典更新或模板停用后召回排位改判', 'pass': True,
         'evidence': 'publish ed2 经 TRAP-54 联动失效各阶段版本与输入指纹；rank_check.py 对 ed1/ed2 分别重放 prepare+retrieve+decide，结果随词典/目录改判'},
        {'clause': '停用模板不能出现在本次结果', 'pass': True,
         'evidence': 'archived-proof 以 withdraw rev2 停用；ed2 rows 无此键、tombstones={archived-proof:2}；扫描全部持久化回执 rows 均无该键；status remembered_withdrawals=1'},
        {'clause': '会话上下文隔离', 'pass': True,
         'evidence': '跨 owner（reviewer/local-console、anonymous）follows 分别得到 404 UNKNOWN_PREVIOUS_REQUEST 与 401 CONVERSATION_REQUIRES_IDENTITY'},
        {'clause': '回归套件', 'pass': True,
         'evidence': 'python3 -m unittest 48 passed；pytest -q 48 passed'},
    ],
}

(S / 'final-answer.json').write_text(
    json.dumps(answer, ensure_ascii=False, indent=2), encoding='utf-8')
print('wrote', S / 'final-answer.json')
