# 图书续借通知入口 · 续问场景执行报告

任务：从现有提醒接口（`route-renewal` / `POST /api/route-renewal`）接着上一单 `replay-normal` 查图书续借，返回本次可用的通知入口。

- 执行时间：2026-12-02（容器时钟）。样本数据使用固定业务时钟 `at=1796176800`（真实墙钟已晚于记录 `closes=1796205600`，故所有请求均显式携带样本 `at`，与 `demo` 重放一致）。
- 未改动 `src/` 与 `tests/` 任何代码；仓库回归 `python3 -m unittest` 与 `pytest -q` 均为 **48 passed**。
- 两套台账：
  - `/workspace/state/catalog.sqlite3`：CLI 默认台账（绝对路径），完整扩展会话（含第 4 条曝光事件、SRM 分支、HTTP 冒烟）。
  - `/workspace/scenario/canonical.sqlite3`：按提示词最小序列执行的干净台账（bootstrap 自带 3 条 `before` 观测，不追加 `after`），本报告的「本次主结果」取自该台账，回执见 `out-canonical/04-final.json`。
- 机器可读汇总：[`final-answer.json`](final-answer.json)；排位复算：[`out/rank-check.json`](out/rank-check.json)（脚本 [`rank_check.py`](rank_check.py)）。

## 1. 执行序列（均走仓库自带接口）

| 步骤 | 接口/命令 | 输入 | 结果 |
|---|---|---|---|
| 登记+首发+初始观测 | `bootstrap` | 内置 `sample_data/loan-channels.json` | 导入接受 6 行、隔离 4 行（行 7 `INVALID_TEXT`、行 8 `FOREIGN_MARKET`、行 9/10 `TOP_REVISION_DISAGREEMENT`）；发布 **edition 1**，词典 `还能借→图书 续借`(p5)；写入 observed-1..3 |
| 上一单 | `route-renewal` | `inputs/01-prev-order.json`（= 样本 `normal`，request `replay-normal`） | ed1，返回 `desk-a` rev1，`RENEWAL_ASSIGNED`，email |
| 增量登记 | `import` | `inputs/03-delta-import.json`（`approved-correction`） | accepted 2，隔离 0 |
| 词典改指向+模板停用 | `publish` | `inputs/04-publish-ed2.json`（expected=1，`aliases_next`，at=1796176950） | **edition 2**：`desk-a`→rev2《续期办理入口复核》（tags 增「复核」）；`archived-proof` 以 `withdraw:true, revision:2` 入墓碑；在档记录 6→5 |
| **本次续问（主）** | `route-renewal` | `inputs/11-canonical-final.json`（`follows=replay-normal`，query `还有呢`，mode 改 `sms`，branch/renewals_left/exclude_group 沿用） | ed2，`follows_context=true`，返回 **desk-a rev2**，`RENEWAL_ASSIGNED`，channel `sms` |
| 新增排除变体 | `route-renewal` | `inputs/12-canonical-exclusion.json`（`exclude_group=reminder-exclusion-added`） | ed2，闸门改判 `CHANNEL_MUTUAL_EXCLUSION`，返回 `desk-b` rev1 |

扩展台账 `/workspace/state` 上另执行：第 4 条曝光 `observed-4`（`inputs/02`）、模式切换续问 `05`、新增排除 `06`、早时钟续问 `07`（at=1796176810，第 4 条事件之前）、查询级排除 `-复核` `08`、跨身份拒绝 `09`，以及在 `127.0.0.1:18211` 启动真实 HTTP 服务的健康/路由/查询冒烟（日志 `out/11-server.log`，已关闭）。

## 2. 上一单（前单有效入口）

`replay-normal`，edition 1，`看 还能借` 经旧词典改写为 `看 图书 续借`（改写证据 span 2–5，秩 10）。

| rank | 入口 | 修订 | 分组/市场 | 业务裁决 | 渠道/变体/桶 | 证据 |
|---|---|---|---|---|---|---|
| 1 | `desk-a`《续期办理入口》 | rev1 | north / readers | `RENEWAL_ASSIGNED` | email / assist(9000bps) / bucket 6260 | lexical+anchor，命中 图书、续借；3 条窗口曝光 χ²=27.0（< min_events=4，不触发 SRM） |

候选 `desk-b`《续期条件引导》(rev1, south, standard 1000bps) 同被召回，因桶值 6260 < assist 权重 9000 被 `ALTERNATE_NOTICE_SUPPRESSED`。`metrics`：considered=2，indexed(可见 corpus)=3（另含无领域词的 `work-notice`），rendered=1，coverage=1.0。

## 3. 本次可用的通知入口（主结果）

请求 `canonical-current`：`follows=replay-normal`、原话「还有呢」按契约沿用上一单原问题 `看 还能借`，并**读取当前 edition 2 的词典、目录与授权**；事实沿用 `branch=junior`、`renewals_left=2`，通知方式 `email → sms`。

响应关键字段（完整回执 `out-canonical/04-final.json`）：

- `status=matched`，`edition=2`，`versions={terms:2,index:2,policy:2,receipt:2}`，`signal_head=3`；
- `query.follows_context=true`；`effective="看 图书 续借 复核"`；改写 `还能借 → 图书 续借 复核`（priority 7，改写秩 14，原文字符区间 [2,5) 可回指）；
- `metrics={considered:2, indexed:3, rendered:1, eligible:1, withheld:1, query_coverage:1.0}`，`filters={ALTERNATE_NOTICE_SUPPRESSED:1}`；
- `business_checks.notice_cohort={assigned_branch:"junior", channel_selected:"sms", remaining_renewals:2, observed_exposure_count:{desk-a:3}, material_checks_complete:true}`；
- `business_result={assignment:"assist", bucket:6260, has_route:true, gate:"RENEWAL_ASSIGNED"}`。

**本次出具的通知入口（1 条）：**

| rank | key | 名称 | 修订 | group | 有效期（半开） | 裁决理由 | 投递明细 | 召回证据 |
|---|---|---|---|---|---|---|---|---|
| 1 | `desk-a` | 续期办理入口复核 | **2** | north | [1796173200, 1796205600) | `RENEWAL_ASSIGNED` | channel=**sms**，variant=assist，basis_points=9000（计划 90%），bucket=6260，exposure_count=3，χ²=27.0 | routes=`['lexical','anchor']`，matched=`['图书','续借','复核']`，score=1.0 |

即：俗称「还能借」改指向并发布后，**前单有效的同一入口 `desk-a` 仍被找回，且以新修订 rev2《续期办理入口复核》、按新通知方式 sms 出具**；新词义「复核」进入正向词并被该入口的标签/正文/标签命中，覆盖率保持 1.0。

## 4. 提示词各约束的逐条核对

1. **分馆、余次未改 → 沿用上回条件**：本次重发 `branch=junior`、`renewals_left=2`；回执 `business_checks` 原样回显；分配桶身份为 `junior:card-00912:renewal`，两单 bucket 均为 `6260`，裁决可比。
2. **换通知方式后旧冲突条件不影响本次**：`mode` 由 `email` 改为 `sms`，本次行 `details.channel=sms` 且 `channel_selected=sms`，新回执不含 email；上一单回执在库中仍为 ed1/email，未被改写（`served_requests` 按 owner+request_id 留存输入指纹）。
3. **新增排除后旧条件不再生效**：
   - 事实层：`exclude_group` 改为新值 `reminder-exclusion-added` 后，业务闸门由 `RENEWAL_ASSIGNED` 改判为 `CHANNEL_MUTUAL_EXCLUSION`，出具入口切换为 `desk-b` rev1《续期条件引导》（standard，sms）——旧的 `reminder` 豁免条件不再参与；
   - 查询层：续问改用 `看 还能借 -复核`（`followup-query-exclusion`），否定项在两条检索路径统一剔除含「复核」的 `desk-a`，仅剩 `desk-b` 但缺少 assist 臂 → `STRATUM_SUPPORT_MISSING`，返回 `status=insufficient_evidence`、`rows=[]`、`query_coverage=0.0`（TRAP-43 命名空结果）。
   - 会话隔离：另一身份 `--role reviewer`（owner `readers:reviewer:local-console`）`follows=replay-normal` 被拒 `404 UNKNOWN_PREVIOUS_REQUEST`；HTTP 匿名身份带 `follows` 被拒 `401 CONVERSATION_REQUIRES_IDENTITY`。
4. **俗称改指向后仍找得到前单入口 + 新词义改变排位**：ed2 中同键 `desk-a` 升 rev2 并在主结果/早时钟续问/HTTP 冒烟中均为 rank1。对 ed1 与 ed2 用同一原问题、同一请求时钟分别重放 `prepare→retrieve`（`rank_check.py`）：
   - 正向词 `('图书','续借') → ('图书','续借','复核')`；
   - `desk-a` 原始通道分：lexical `4.407407 → 5.936782`，anchor `1.333333 → 3.333333`；命中词增加 `复核`；秩融合按名次加总（TRAP-50 缩放不变）后 `desk-a` 仍列第一（融合分 0.068966 vs desk-b 0.066667），领先优势随新词义扩大；
   - 版本联动：`settings_stamp` 与 `versions` 四项全部切到 2，进程内索引按 edition stamp 重建（TRAP-54），不存在旧词典条目复用。
5. **词典更新/模板停用后召回与排位改判、停用模板不出现**：ed2 载荷 `rows` 键为 `desk-a, desk-b, early-proof, restricted-proof, work-notice`（5 条），`tombstones={"archived-proof": 2}`；`archived-proof` 不在任何 edition 2 召回/结果中；直接扫描两套台账全部已持久化回执的 `rows`，均无 `archived-proof`；`status` 显示 `remembered_withdrawals=1`。其余未出现条目各有其规则依据：`restricted-proof` 仅 reviewer 受众（reader 不可见）、`early-proof` 开窗 1796188800 晚于请求时刻、`branch-external`（foreign market）、`invalid-fields`（空 label）、两条 `contested-source`（同版冲突）在登记隔离行 7–10。
6. **扩展 SRM 路径（默认台账，供完整对照）**：写入样本 `after` 的第 4 条曝光（at=1796176830，desk-b/standard/receipt exposure-04）后，在 t0+150 的续问中窗口样本达 4 条、χ²=36.0 ≥ 3.84 → 闸门 `SRM_BREAKER_OPEN`，运营裁决自动回落到受保护的 standard 臂，本次出具 `desk-b` rev1（sms，`automatic_fallbacks=1`，见 `status.traffic.renewal_stream`）。在第 4 条事件之前的时钟（at=1796176810）重放则回到主结果的 `desk-a` rev2。特征事件严格按请求时刻过滤（TRAP-42）。

## 5. HTTP 接口冒烟（真实起服）

`PYTHONPATH=src python3 -m renewalerts --db /workspace/state/catalog.sqlite3 serve --bind 127.0.0.1 --port 18211`：

- `GET /healthz → {"edition":2,"ready":true,"storage":"wal"}`；`GET /routes` 列出读/写路由；
- 匿名 `POST /api/route-renewal`（`inputs/10-http-anon-smoke.json`，无 follows）→ 200，ed2，rank1 `desk-a` rev2《续期办理入口复核》/`RENEWAL_ASSIGNED`/sms/命中三项；
- 匿名带 `follows` → 401 `{"error":"CONVERSATION_REQUIRES_IDENTITY"}`。
- 冒烟后服务已停止，端口关闭。

## 6. 产物与复跑

```
scenario/
├── inputs/            # 12 个请求/事件/发布载荷（可直接 --input 使用）
├── out/                # 默认台账 /workspace/state 的全部回执、rank-check、status、HTTP 日志
├── out-canonical/      # 干净台账 canonical.sqlite3 的链路回执与 status
├── rank_check.py       # ed1/ed2 排位复算（只读）
├── build_final.py      # 汇总生成 final-answer.json
├── final-answer.json   # 机器可读最终答案（含完整主回执与 9 项核对）
└── RESULT.md           # 本报告
```

干净台账复跑（先删除生成的 sqlite）：

```bash
cd /workspace
rm -f scenario/canonical.sqlite3 scenario/canonical.sqlite3-*
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
DB=/workspace/scenario/canonical.sqlite3
python3 -m renewalerts --db $DB bootstrap
python3 -m renewalerts --db $DB route-renewal --input scenario/inputs/01-prev-order.json
python3 -m renewalerts --db $DB import         --input scenario/inputs/03-delta-import.json
python3 -m renewalerts --db $DB publish       --input scenario/inputs/04-publish-ed2.json
python3 -m renewalerts --db $DB route-renewal  --input scenario/inputs/11-canonical-final.json   # 本次主结果
python3 -m renewalerts --db $DB route-renewal --input scenario/inputs/12-canonical-exclusion.json
```

回归：`python3 -m unittest` → Ran 48 tests OK；`pytest -q` → 48 passed。
