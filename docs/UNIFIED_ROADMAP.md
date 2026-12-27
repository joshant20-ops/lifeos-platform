# Unified LifeOS / Homelab roadmap

Reconciled 27 December 2026. Sole programme priority document upon adoption. Issue #24 is the execution index, not a competing roadmap. Existing PI, ENG, OTS, M and historical issue identifiers are traceability labels, not additional programme stages. Preserve previous roadmap in Git history and acceptance evidence in existing issues.

## Direction

Deliver useful household capabilities with minimal maintenance. Organise the programme around **user-facing products and outcomes**, while specialist applications retain their own authority.

### Product map

- **Core / Reliability** — storage, recovery, monitoring, networking and security.
- **Projects & Assistant** — Projects, Attention, email, documents, calendar and Ask LifeOS.
- **Finance** — accounts, transactions, budgets, goals, forecasting and recommendations.
- **Home** — Home Assistant, devices, security and household automation.
- **Energy** — Predbat, Enphase, tariffs, EV integration and economic optimisation.
- **Media** — audiobook/download/library capabilities where selected.
- **Engineering / Platform** — Codex-assisted development, local runtime AI, OpenHands and later adaptive learning.

LifeOS is the **coordination, correlation, intelligence and attention layer**, not a replacement for specialist applications. Home Assistant owns household devices/presentation; Predbat optimisation; Enphase hardware integration; Octopus tariffs; Paperless documents; email/calendar providers their source records; the Finance application its financial ledger; OpenHands engineering execution where accepted. GitHub owns canonical source. The Pi control boundary owns privacy, credentials, bounded privilege, deployment, independent verification and evidence.

### Shared LifeOS concepts

Use a small shared organisational model without creating a universal datastore:

- **Project** — finite outcome with a lifecycle, e.g. buy/collect a vehicle or complete a trip.
- **Area** — ongoing responsibility, e.g. House, Cars, Homelab or Energy.
- **Routine** — recurring obligation, e.g. MOT, insurance renewal or boiler service.
- **Reference** — useful evidence/information with no current obligation.
- **Attention** — common derived output across specialist systems: `ACTION / WAITING / WATCH / INFORMATION / COMPLETE`.

A Project is the user-facing representation of a persistent LifeOS matter. Existing authorities keep their records; LifeOS derives relationships between them. A project may therefore correlate EmailOps evidence, Paperless documents, Finance records, Home Assistant state, calendar events and other authoritative sources without copying their authority.

Use **outcome-first organisation throughout Projects & Attention**, including small and single-source matters. A retailer, lender, payment provider and courier can contribute to one outcome; sender/company is not the organising boundary. Expose a source-backed consolidated timeline wherever accepted evidence allows it. Unconfirmed outcomes and uncertain links remain explicit; do not fabricate goals, historical events or completion to fill gaps. This does not require new Areas/Routines/Reference infrastructure during #1498.

Automatic grouping improvements should reuse accepted reply ancestry and explicit split-parcel/order evidence, with whole-component case/order conflict checks and relationship provenance. Conversation grouping remains a candidate outcome; it does not prove completion. Verify actual consumed group counts and corpus quality, not only synthetic replay or successful deployment.

Reconcile obligation state through one shared source-backed policy across outcomes. Preserve the specific action/issuer/reference scope of each accepted observation, so a later fact can resolve that obligation without closing other steps in the same project. Reuse the existing PA publisher and owner overlay; unresolved evidence remains explicit. Tesla, retailer/courier, household and other cases are acceptance examples, not separate hard-coded programmes.

Every Project should have a clear outcome and close when that outcome is reached. Permanent responsibilities belong under Areas rather than becoming never-ending projects.

### AI boundary

Use cloud development intelligence such as Codex to design, implement, test and debug where authorised, but keep private production LifeOS data local. Production classification, correlation, summarisation and answering remain local-first. Build provider boundaries and accepted test corpora so stronger local AI can replace or improve runtime reasoning without redesigning the product.

Prefer installed functionality, native configuration/integrations, mature open-source software, then thin glue. Add bespoke components only for a demonstrated gap. No general backend, duplicate task database, notification framework or AI-agent layer for hypothetical consumers.


## Finance product requirements

The 27 October 2026 deferral is historical. The owner subsequently resumed Finance and active development has started. #17 is therefore part of the current programme again.

Current product direction is a secure self-hosted finance application with separate real-account and virtual-category accounting, immutable dated events, continuous category carry-forward, configurable budgets, multiple goals, forecasting and recommendations. Existing prototype/accounting work must be treated as implementation progress, not production acceptance until its current repository/runtime evidence is reconciled.

Finance remains a specialist authority. LifeOS should consume useful derived finance Attention — for example a goal projected to miss its target or a material budget exception — rather than duplicate the ledger.


## Mandatory consolidation and completion programme

Added 27 December 2026 following [build audit](https://github.com/joshant20-ops/homelab-control/issues/6#issuecomment-8118426979). These C identifiers are execution gates within this roadmap, not a separate roadmap. Existing issue owners retain responsibility. No new framework, scheduler or database to manage consolidation. Source duplication is not proof of simultaneous runtime ownership.

| Gate | Work and terminal acceptance | Owner / initial status |
|---|---|---|
| C01 | Adopt this roadmap; redirect subordinate priority documents and issue index; preserve historical evidence | #24 / adopted via #2154 |
| C02 | Inventory four repositories, active branches, PRs, workflows and canonical artifacts; classify retained/candidate/superseded | homelab-control #6 / refs and dispositions recorded |
| C03 | Read-only host inventory of containers, image IDs, compose owners, enabled/active services, timers, cron, runner identities and entrypoint hashes; redact secrets | #6 / runtime sample captured |
| C04 | Record each capability's source, test result, deployed revision and operational acceptance separately; unknown remains unknown | #6 / evidence matrix recorded |
| C05 | Map callers, data ownership, triggers, privileges and recovery dependencies before retirement | #6 / dependencies recorded, retirement holds active |
| C06 | Codex + hosted CI + existing domain tests; reconcile branch-only work in small reviewed PRs; retire obsolete OpenHands workflows only after caller check | #6 ENG-01/04 |
| C07 | Existing bounded broker + reviewed transactions + Ansible; isolate runner from broad sudo/Docker privilege; demonstrate fixed noncritical deployment, negative authorization tests and rollback | #6 ENG-02/04 |
| C08 | One scheduling owner per operation; preserve HA 05:45 and Predbat 04:17; verify no duplicate triggers or missed work | #6 / PI05/06 |
| C09 | Existing native HA/Predbat lifecycle; legacy updater retirement proof; Renovate proposal-only; actual unattended acceptance | #6 / PI09 |
| C10 | Kuma availability plus necessary specialist diagnostics; alert delivery and failure/recovery test; no new monitoring stack | #3 OTS-03 |
| C11 | Restic plus application-specific recovery; verify current coverage, scheduled cycle and isolated restoration; preserve historical archives | #3 PI03 / M14 |
| C12 | One ingestion owner; native mail rule stays disabled while verified custom loader owns ingestion; reconcile identity and attachment completeness before any cutover | #2122/#652 M06/M08/M09 |
| C13 | Native IQ where parity demonstrated; retain source-linked legacy consumer until retrieval, provenance, persistence and recovery pass | #2122 M11–M13 |
| C14 | One authoritative task lifecycle; reconcile EmailOps and PA consumers; prove source links, dedup, closure and mobile usability | #1498 |
| C15 | For each proven duplicate: compare behavior, select owner, test migration and rollback, switch one target, verify parity, disable old triggers, archive and prevent redeployment; no deletion of recovery | owning issue |
| C16 | Reconcile actual deployed hashes and reviewed source into canonical main; resolve conflicts and broad CI failures (LifeOS CI passed on 90bc935a, two OpenHands workflows failed); verify installed broker no longer exposes retired deploy-backlog-runner after safe migration | #6 / PR2152/2153 |
| C17 | Finish reliability: isolated forecast DB benchmark before live migration, NAS reserve, startup retries, failed automation and Canvas resource test; SSD hardware lane independent | #3 PI03–08 |
| C18 | Finish Paperless M01–M14, PA, Finance and Home in existing priority order; require actual end-to-end production acceptance rather than new prototypes | #2122/#1498/#17 |
| C19 | Final operational sign-off: current inventory matches canonical source, no competing active owners, protected service health, recovery, scheduled cycles, alerts, CI and durable evidence; observe normal operation and resolve defects | #24 |

Execution: C01–C05 first, C07/C11 safety prerequisites before relevant mutations, C06–C15 in independent lanes with serialized shared production changes, C16–C17 alongside safe independent work, C18 product delivery and C19 sign-off. Do not wait for all consolidation to finish before an independent useful product task. Do not reopen accepted milestones without regression. Existing owner authorization covers routine bounded production maintenance; destructive cleanup, privilege expansion and protected-service disruption retain applicable approval/safety boundaries. Never use the public privileged runner to bypass the fixed execution boundary.

For every capability record: canonical repository/ref/path; installed digest/version; active owner and trigger; dependent callers/data; test and runtime evidence; recovery/rollback; retirement status; next action/blocker. State transitions DISCOVERED → ATTRIBUTED → TESTED → DEPLOYED → VERIFIED; superseded path RETIREMENT_PENDING → DISABLED_VERIFIED → ARCHIVED. A green CI job is not production acceptance. Unknown or inaccessible runtime is not a PASS. Track blockers in existing #6/#3 and owning issues, not a new queue. No background job claimed without a real job receipt.

Phase 0 inventory closed on 27 December 2026. The private evidence register in homelab-control #6 records the source manifest, host observations and dependency map. Unknowns remain explicit and block retirement. This milestone establishes the baseline only. C19 remains open.

Next actions are C07 execution isolation and C06 hosted workflow review, with C09 scheduled acceptance and C11 recovery evidence in parallel. No repeat HA installer. Existing Predbat strategy remains untouched. PI04 isolated SQLite benchmark remains outstanding (earlier EXPLAIN claim corrected in audit). Historical Paperless notes below are dated evidence, not active stop instructions; current owner authorization and gates above govern.

## Execution queue

| Priority | Outcome | Existing tracking | Status / next acceptance |
|---|---|---|---|
| 1 | Secure bounded engineering execution | homelab-control #6 ENG-02/04, #3 OTS-04 | Manual bounded path proven; remote production path incomplete. Isolate runner privilege; use existing fixed broker and reviewed operations; prove noncritical end-to-end deployment. No unrestricted public runner sudo. |
| 2 | Reliable component updates | PI09, ENG-03, homelab-control #6 | HA Core 2026.12.2 detects 2026.12.3; exact installer accepted Dec27, timer enabled 05:45 UTC; first unattended patch pending. Predbat v10.0.3 detects v10.1.0, observation only; reviewed native transition and recovery/runtime acceptance required. Do not change energy strategy or bypass WATCH. |
| 3 | Storage and backup reliability | PI03/04/08, OTS-06, #2072/#2074, Paperless M14 | Restic lock retry/cache and targeted restore accepted Dec27; verify scheduled cycle and current artifact coverage. Forecast collector disk workload diagnosed; isolated query benchmark and regression before live change. NAS reserve critical at last observation. SSD migration hardware dependent. |
| 4 | Startup and automation reliability | PI05/06/07, OTS-03, #1760 historical | Repair demonstrated dependency/retry defects; verify scheduled recovery, native Kuma alerts, Canvas resource impact before restart. Preserve AdGuard, DNS, WAN, HA, Predbat and recovery. |
| 5 | Standalone Paperless production acceptance | #2122/#652, M01–M14, OTS-05 | Highest product delivery priority after immediate reliability prerequisites. M02/M03 current assigned gates; continue independent recovery, intake, search, classification and knowledge acceptance. Preserve IQ suggestion-only and local processing. |
| 6 | Projects & Assistant | PI10, #1498 | Finish source-backed obligations, grouping, timelines, closure, native Paperless integration and phone acceptance. No second task database. |
| 7 | Finance | #17 | Owner resumed in existing unified roadmap; independent development permitted, not current critical path. Reconcile prototype/runtime before delivery; authoritative ledger, budgets, goals, forecasting, privacy. |
| 8 | Home | HA estate audit, #1583 historical | Evidence-driven configuration/automation and dashboard repair; preserve accepted House Status and doorbell. No speculative dashboard expansion. |
| 9 | Energy intelligence | PI11, #1071 | Deferred control/strategy changes per latest owner scope. Later native-input audit, economic shadow comparison, opportunity alerts; Predbat remains optimiser. |
| 10 | Ask LifeOS and proactive intelligence | #1498 and accepted specialist sources | Source-backed queries, confidence, useful attention and deduplication; no universal datastore. |
| 11 | Adaptive learning and broader autonomy | #1772/#935/#418 | Demand-led only; no automatic OpenHands revival, new framework, model or hardware expansion. Existing fixture acceptance remains NOT PASS. |

Priority 1–4 may progress independently in isolated lanes; serialize shared production mutations. Do not wait for a scheduled acceptance when another useful task is available. Native-first maintenance (Renovate OTS-02, Kuma OTS-03, Ansible OTS-04, Paperless OTS-05, Restic OTS-06) belongs to the owning outcome above, not a separate roadmap. Renovate proposal-only and scoped; no automatic merge. OTS-01 hosted CI baseline accepted.

## Completed baseline — do not reopen without regression
Foundation 12/12; capability stages 1–3; PI01 critical service recovery and PI02 storage diagnosis; #1760 selected storage recovery; #1995 SMART reporting; #1583 House Status/doorbell; #1588 wake-aware endpoint baseline; ENG-01 audit; ENG-02 bounded manual deployment proof; HA Core/Z-Wave prior acceptance and ENPHASE-DRIFT-01. Historical proof is not current whole-estate health. HDD is not SSD. No repeat old cutover or recovery rehearsals solely for activity.

## Blockers and acceptance
- Remote execution: existing restricted route incomplete; no broad sudo/public runner bypass. Consolidate one reviewed local setup if needed.
- Predbat: first native transition, specialist sanity WATCH and actual recovery/plan acceptance; no fabricated PASS. HA first scheduled attempt 28 Dec 05:45 GMT.
- Backup: current Paperless artifact coverage and scheduled cycle not yet accepted; historical off-device recovery evidence retained.
- Hardware: SSD migration needs physical hardware; Tower hardware/WOL/VM expansion deferred.
- Credentials: existing GitHub CLI authentication reused; no new token requested. Alert destination and scoped Renovate app authorization only if needed.
- No active background engineering job asserted; production timers remain in place.

Completion requires actual consumed-runtime evidence, regression, recovery and durable record. Protect local private data, Tier0 networking, energy control, backups and independent rollback. Keep specialist authority and prefer native/OTS functionality over bespoke code. No duplicate schedulers, task stores or control engines. Existing mission brief remains stable doctrine; its historical execution instructions are superseded.

## Retained Paperless acceptance detail

This is the sole active detailed Paperless checklist within the programme roadmap; M identifiers are tracking identifiers, not separate projects. #2122 owns processing/intelligence acceptance, #652 owns historical backlog evidence, #2072/#2074 own shared storage reliability. Supersedes earlier chat checklists; preserve historical issues and evidence. The later owner-selected intake work supersedes the earlier intake deferral, but not quality/security acceptance. #2123 engineering recovery is a separate deferred lane unless a demonstrated Paperless dependency blocks delivery; do not require OpenHands acceptance to use independently proven local inference.

Owner-reported CLI checkpoint (not independently reproduced by GitHub): 1,490 Gmail All Mail records labelled Imported, zero unlabelled; 2,772 accessible original paths; 876 legacy extracts confirmed; 11 historical failed tasks investigated. Label coverage is not proof of message/attachment completeness. Filename matches plus prior pilot evidence account for five failures; two synthetic failures, two likely inline icons and two older Word files remain to reconcile. No private identities, text or filenames belong in repository evidence. Counts are point-in-time.

| ID | Function / immediate state | Acceptance owner |
|---|---|---|
| M01 | Resource monitoring — functional | #2072 / #2074 |
| M02 | Adaptive worker governor — partial | #2122, shared reliability |
| M03 | Local AI gateway — partial, new changes pending live acceptance | #2122; historical #1588 |
| M04 | Format conversion — functional | #2122 |
| M05 | Historical Gmail label coverage — functional | #652 / #2122 |
| M06 | Independent adaptive loader — partial | #2122 |
| M07 | Original path availability audit — functional | #652 |
| M08 | Failure recovery — partial | #2122 / #652 |
| M09 | Legacy retirement — partial | #2122; preserve #1498 dependencies |
| M10 | Deduplication — outstanding | #652 |
| M11 | IQ semantic search — partial | #2122 |
| M12 | Intelligent classification — partial | #2122 |
| M13 | Persistent source-backed knowledge — outstanding | #2122 |
| M14 | Autonomous operation / production sign-off — outstanding | #2122; #2074 for storage |

Functional milestones above are not production sign-off. Baseline: 4 functional, 7 partial, 3 outstanding. Do not count overlapping historical ledger or deploy tickets as additional requirements.

### Owner priority clarification — 18 November 2026

**Full development remains authorised.** The 17 November simplification/architecture freeze means *no speculative new shared frameworks or unnecessary production changes*, not a blanket halt on existing approved product development. Paperless is the immediate delivery priority and should reach correct, reliable everyday operation as soon as practicable. Finance, Projects & Assistant, and other owner-selected capabilities may advance in parallel when isolated from Paperless's critical path and resource budget; serialize changes touching shared Pi resources, credentials, network or storage.

**Paperless evidence window:** after correcting immediate defects and demonstrating isolated recovery, run an observed multi-day acceptance period (duration evidence-driven, not an automatic fixed delay). During observation continue useful engineering: verify incoming mail and attachments, queue/worker behaviour, searchable originals, IQ indexing/classification with measured quality, backup freshness, alerts and restart/failure handling. Investigate failures promptly; do not mark production PASS merely because time elapsed. Do not postpone urgent safe fixes to wait out the window. Avoid unnecessary downtime and preserve AdGuard/Predbat/Home Assistant.

**Recovery evidence — 18 November 2026:** [Pi run 44321972100, attempt 2](https://github.com/joshant20-ops/lifeos-platform/actions/runs/44321972100) restored PostgreSQL (74 tables, 327 indexes, 304 constraints), checked all 2,772 original files with zero missing/checksum mismatches, passed both extracted IQ SQLite integrity checks and native Chroma queries (2 collections, 10,671 embeddings, 2 query tests). The run failed during temporary IQ cleanup; #2131 implements a scoped cleanup correction; live cleanup acceptance remains pending. [Earlier run 44323674044](https://github.com/joshant20-ops/lifeos-platform/actions/runs/44323674044) stopped on TIER0_HEALTH_UNAVAILABLE after five archive hashes. Subsequent diagnostic [Pi run44375658081](https://github.com/joshant20-ops/lifeos-platform/actions/runs/44375658081) identified storage_reserve as the sole failed check; network/AdGuard checks passed. Available15,252,385,792bytes was below required15,639,126,835bytes. #2134 added scoped cleanup of verified disposable restores after rehashing the original checkpoint. [Pi run44379203633](https://github.com/joshant20-ops/lifeos-platform/actions/runs/44379203633) reverified five hashes and healthy cleanup checks but refused a read-only ancestor bind reference. No cleanup or restored reserve is yet accepted. Diagnose/correct this boundary through independent review and rerun the governed workflow; full Tier0 reserve gate remains mandatory before new staging. Historical-email recovery (408 extracted files, no direct EML suffixes), application startup, IQ component compatibility and encrypted off-device copies remain open. Preserve the checkpoint.

**Recovery acceptance — 18 November19:24GMT:** [Actual Pi run44379752567](https://github.com/joshant20-ops/lifeos-platform/actions/runs/44379752567) passed DATA_RESTORE_PASS and full Tier0 health. Reverified all five checkpoint archives; removed2verified disposable rehearsal stages, increasing available space15,240,806,400→17,229,164,544bytes before new testing. Restored PostgreSQL, matched all2772original checksums, passed both extracted SQLite integrity checks and nativeChroma2collections/10671embeddings/2queries. IQtemporarycleanup and PostgreSQLstop PASS; successful run staging/container cleanup PASS. Original checkpoint and root reports preserved. Full application restoration, historical408file recovery, IQapplication compatibility and encrypted automated off-device backup coverage remain outstanding. Normal ingestion untouched; classification accuracy remains a separate gate. Next use the same governed rehearsal for native app startup, access-control, listing, original retrieval and disposable native-index/search tests; never connect it to live ingestion or integrations.


**IQ scheduler Stage 1 — 19 November 2026:** Owner requested source finalisation only; no deployment or automation activation. Candidate branch `fix/paperless-iq-bounded-classification-stage1` adds finite runs, pending review backpressure, atomic automatic deduplication, failure backoff, resource gates and suggestion-only callbacks. Tests and review evidence accompany the branch; [deployment/rollback procedure](../patches/paperless-iq/DEPLOYMENT.md) records remaining runtime preflights. M12 stays partial: no live automatic classification or tagging accuracy acceptance is claimed. Preserve the existing pending suggestions and `auto_apply=False`. Stop after Stage 1 pending a separate owner instruction.

**IQ Stage 2A — 19 November 2026:** No deployment. The candidate passed a full native-ASGI synthetic rehearsal in addition to 31 source/audit contracts: automatic five-document cap independent of queue ceiling, auth/settings lifecycle, pending backpressure, resource deferral, failure backoff/recovery, persisted restart and zero metadata writes. [Fresh read-only Pi preflight](https://github.com/joshant20-ops/lifeos-platform/actions/runs/44606910916) confirmed unchanged IQ 1.2.0/image, four source hashes, local dependencies and original ten pending suggestions; DNS UDP/TCP and protected HTTP routes passed. Predbat root302 was an incorrect probe expectation; direct native `/dash`200 passed without service changes. Only about193MiB remained above the HDD reserve. **Stage 2B NO-GO:** exact-image rehearsal, two additional live preimages, actual Compose/key/worker/resource evidence, measured peak capacity and a reviewed IQ-only mutation operation remain gates. [Stage evidence and resume action](../patches/paperless-iq/STAGE2A.md). M12 remains partial; stop after Stage 2A.

**IQ readiness/pilot continuation — 20 November 2026:** Owner authorised deployment readiness and the five-document production pilot, subject to safety gates; private document processing remains local Ollama work. #2144 source/audit changes are merged, but the running IQ image is unchanged. [Fresh Pi audit, attempt 2](https://github.com/joshant20-ops/lifeos-platform/actions/runs/44481278999/attempts/2) confirmed all six live preimages, no application mount overlay, the default single-worker command and a private key file; SQLite/WAL allocation was 1,684 KiB. HDD capacity is now **below the protected reserve**, and the candidate's inside-container resource gate is false. No pilot, container restart, settings/database mutation or cleanup was performed. #2145 adds read-only capacity discovery; incomplete accounting is not deletion eligibility. Obtain a concrete native-cache lifecycle manifest and explicit owner approval before any destructive cleanup; do not lower reserves or perform broad Docker pruning. Exact-image rehearsal and governed pilot deployment remain outstanding; M12 stays partial.

### Engineering simplification and acceptance gate — 17 November 2026

Owner-directed implementation policy following the viability audit:

- **Stop expanding the LifeOS architecture** until the existing standalone services are proven recoverable, reliable and useful. This does not cancel previously approved independent Finance work; it prevents speculative cross-service frameworks and new runtime dependencies.
- **Paperless first:** preserve the current working stack and complete isolated recovery, backup encryption/off-device failure separation, capacity safeguards, Gmail integrity, loader/governor reliability, IQ acceptance and production sign-off. Keep the 14 existing milestones and issue ownership authoritative; do not create a second roadmap.
- **Simplify with evidence:** inventory each custom Paperless helper, its native/OTS alternative, measured benefit, dependencies, failure modes, and retirement/rollback plan. Retain only components with a demonstrated need; do not remove a live helper merely because it is custom.
- **Autonomy boundary:** allow unattended observation, isolated tests and explicitly bounded/reversible operations with durable logs. Require risk-appropriate authorization, rollback and runtime verification for production mutations. Never let an agent self-authorize destructive cleanup, privilege expansion, unbounded deployment or protected-service disruption.
- **Acceptance over activity:** passing source tests or creating a GitHub commit is not deployed production acceptance. Measure document integrity, search/classification quality, restoration, resource impact, alerts and sustained unattended processing with explicit denominators and evidence.
- **Safety:** AdGuard Tier 0, Predbat and Home Assistant are protected. No uncontrolled reboot, Docker prune, destructive deduplication, or exposure of private data. Keep rollback evidence and prevent retired deployments from reappearing.
- **Recovery checkpoint (owner CLI, 16 Nov):** `/mnt/docker-data/paperless-recovery/20261116-164147-XuCaRz` contains `paperless.dump`, `media.tar`, `configuration.tar`, `historical-email.tar`, `paperless-iq.tar` and `SHA256SUMS`; five checksum checks passed, total 825 MB. Live IQ SQLite integrity checks passed and IQ restarted; protected services remained running. **No isolated restore yet; unencrypted and co-located with Pi; database/media snapshots not simultaneous.** Never report this as production recovery proof or delete it before a separate verified copy.
- **Next executable gate:** inspect storage/mounts, stage the existing recovery set read-only, validate extracted IQ SQLite and media references, restore PostgreSQL into an isolated instance, record findings; then harden Restic with encryption and separate failure boundary. Do not modify live data during rehearsal.

### Latest M08 evidence — owner-reported 16 November 2026

- All 1,534 archived EML files parsed successfully; zero read errors in this audit.
- Both failed image filenames occur in three archived emails each; original payloads are present, but exact failed-task identity and inline disposition still require verification.
- Flight attachment filenames occur inside the known recovered email; exact byte comparison against separately archived originals remains pending.
- Neither outstanding older Word filename was found in archived EML; source recovery remains unresolved. Do not claim recovery or delete failure evidence.
- Next: compare attachment hashes locally, then reconcile legacy wrappers. No private filenames, message contents or hashes exported.

### Milestone acceptance checklist

- [x] M01: Prometheus/Node Exporter and HA CPU, RAM, temperature, SD/HDD/NAS sensors; Grafana removed; live samples observed.
- [x] M02: separate PI worker control and loader; target CPU 75%; grow/shrink and zero/recovery exercised; protect critical services.
- [ ] M02: resolve busy-worker shrink/recycling limitations; failure/restart safeguards; persist resource priorities and validate sustained load.
- [x] M03: existing wake-aware Ollama gateway; embedding endpoint/model; MQTT5 expiry and renewal implemented in source; regression tests reported passing.
- [ ] M03: safely deploy pending gateway fixes; reconcile obsolete retained leases without broker restart; prove long inference protection, expiry and live acceptance.
- [x] M04: Tika/Gotenberg, EML and Office conversion enabled; searchable email test and original attachment retention demonstrated in pilot.
- [x] M05: native mail rule, original EML and true attachments, no historical age limit, Imported label coverage; tested read-state preservation.
- [x] M06: independent loader, actual worker count, measured average, ceil(180/average seconds × workers), nominal 30-second schedule, singleton lock and CLI start/stop.
- [ ] M06: independent 30-second active queue observation, five-minute idle Gmail polling with automatic active resumption, new-mail acceptance; native rule remains disabled while loader owns ingestion.
- [x] M07: original path availability audit at baseline; corpus inventory and legacy wrapper count.
- [x] M08: investigate all eleven failure causes, correct pilot permission issue and identify five recovered candidates.
- [ ] M08: verify recovered bytes, inline image retention and older Word source availability; safe retry/quarantine, failure notification and escalation; verify message/attachment completeness independently of label.
- [x] M09: old archive timer disabled; legacy EmailOps deployment retired in source; conflicting native assignment/matching disabled.
- [ ] M09: live retirement and trigger/reference audit; retain legacy important-information pipeline until proven replacement; prevent redeployment and preserve rollback/evidence.
- [ ] M10: match all 876 wrappers to EML using identity/content evidence; report ambiguous/unmatched; preserve metadata/links; prove backup/restore; owner approval before destructive removal; reconcile IQ.
- [x] M11: IQ connected with local reasoning and embeddings, semantic index and live reindex webhook, progressing index.
- [ ] M11: complete retained corpus index, stale/missing entries audit, representative semantic search/discovery, restart/index recovery and access controls.
- [x] M12: naming/type/correspondent/tag policies and review prompts; pilot proposals; autoapply disabled.
- [ ] M12: stale pilot reconciliation; independent stratified reference sample (~100), OCR/text quality, type/correspondent/date/amount/reference accuracy, search recall and duplicate precision; report denominators/abstentions; set safe autoapproval gates, classify backlog and newly arriving documents, avoid metadata proliferation. Preserve #2122 proposed thresholds (processing ≥99%, type/correspondent ≥95%, financial ≥99%, date ≥98%, originals 100%, cloud disclosure zero); do not claim population accuracy from sample.
- [ ] M13: evaluate native IQ Memories/Discovery first; persistent source-linked facts, confidence, conflicts/supersession, expiry, deduplication, review/correction, incremental updates and restart proof; retire legacy only after equivalent outcome accepted.
- [ ] M14: NAS/manual intake and export freshness, mobile usability, archive/original integrity, backup/isolated off-device restore, capacity safeguards, converter isolation positive/negative tests, monitoring/alerts, restart/recovery and end-to-end standalone acceptance; canonical runtime/config and controlled boot persistence; safe synthetic cleanup; operational documentation and acceptance evidence.

Historical execution order (current priority and assigned gates above take precedence): M08 → M10 → M06 → M02 → M03 → M11 → M12 → M13 → M09 → M14; prioritize actual safety incidents and prerequisites, allow already-running safe background processing. AdGuard Tier 0 and Predbat untouched; no uncontrolled reboot, prune or destructive changes. Local-only private processing, native/OTS first, sole owner per capability, detached long jobs, serialized production changes. GitHub code/aggregate evidence only. Production completion requires consumed runtime, relevant regression/failure tests, rollback, durable config and evidence, retirement where applicable.

Historical deployment tickets and ledger entries remain evidence/demand-led until individually proven obsolete or duplicate. Wider active/deferred portfolio remains below; standalone Paperless is the selected delivery focus, not a new parallel roadmap.


## Evidence references
- [Previous unified roadmap](https://github.com/joshant20-ops/lifeos-platform/blob/ae35c19e66acf477e97c3d763cd375ba3067f295/docs/UNIFIED_ROADMAP.md)
- [Engineering and updater evidence](https://github.com/joshant20-ops/homelab-control/issues/6#issuecomment-8117549667)
- [OTS and reliability evidence](https://github.com/joshant20-ops/homelab-control/issues/3)
- [Portfolio index](https://github.com/joshant20-ops/lifeos-platform/issues/24)
