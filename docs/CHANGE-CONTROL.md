# Change control and quality gates

Applies to humans and AI assistants. Aim: avoid a repeat of V1's brittle, tangled implementation. MASTER-PLAN.md is canonical delivery checklist. AGENTS.md is operating rules. Shared plan is current work ownership. Feature docs/ADRs supply detail. Source code and test evidence establish what works. Historical notes are not instructions to revert architecture.

## Changes
Minor implementation fixes within an agreed requirement (e.g. correcting a bug) are allowed on the feature branch; describe in PR/test notes. ANY deviation from approved plan, scope, milestone order, architecture, shared contract, UI layout, security/permissions, storage schema, dependency/codec/decoder, budget or acceptance criteria must be logged before implementation (or immediately after emergency containment; no live RF enabled).
1. Open/update issue with CHANGE-ID (CR-YYYYMMDD-short-name) and affected master IDs. Record original decision, proposed change, reason/evidence, alternatives, compatibility and security/privacy/RF impact, cost, affected files/other contributor, tests and rollback plan.
2. Mark Proposed. Discuss with other contributor if shared files/contracts affected; owner approves/rejects material change. No silent plan rewrite, feature deletion or large refactor. If blocked, document blocker and work independent task.
3. After approval, record decision date and owner, update affected ADR/design and master checklist with trace to change; preserve old decision as superseded. Implement on scoped branch, review and test; record commit/PR and outcome. If rejected/deferred, retain record and rationale. If experiment fails, record negative result and cleanly remove or isolate code.
4. Never bypass explicit RF/consent/security gates. An owner approval alone does not establish legal authorization, equipment suitability or actual verification.

## Permanent audio compatibility checks

Native gateway changes must preserve user-selected devices in station settings and keep browser PC voice preferences separate. Test different simulated backends, rates and channel counts, enumeration changes, missing or ambiguous endpoints, and fault cleanup. Keep hardware dependencies optional and publish no default device identity or automatic forwarding behavior. See [native gateway design principles](CR-20261204-NATIVE-AUDIO-DEVICES.md).

## Definition of done
- Requirement IDs, expected behavior, scope/ownership and approved changes documented; no unrelated cleanup.
- Code modular, stable public interfaces, no hardcoded machine paths, secrets or private data; dependency licenses/versions and compatibility checked. No duplicate implementations, unbounded queues, swallowed errors, false success or fake live data.
- Unit/integration/negative tests for new behavior, full regression on actual branch and merged head, JS syntax/browser checks where relevant, Windows/Linux supported paths. Report exact commands, environment, commit, test results and skipped/not run. CI required if available; no green claim from absent status.
- Review diff against baseline, check data migrations, rollback, privacy/security, failsafe and no RF side effects; inspect conflicts with both contributors, never resolve by blindly taking one entire file.
- Owner/peer review before merging to develop; no self-merge, no force-push, main reserved for accepted release. If test fails, fix or revert; do not stack dependent features on known broken core. Review checkpoint after merge, update canonical docs and acceptance evidence.
- A branch-only implementation is not done. Mark integrated/verified/accepted separately; tick milestone only once gate evidence and owner acceptance recorded. Keep unfinished subtasks visible. No fake percentages.

## Deviation record template
ID / date / author / status (proposed, approved, rejected, deferred, implemented, verified)
Master IDs + issue / branch / PR
Original plan:
Proposed deviation:
Why and evidence:
Alternatives:
Impact (interfaces, UI, hardware, budget, compatibility, privacy, RF, other work):
Tests / acceptance / rollback:
Owner decision and date:
Implementation commit and actual results:
Remaining gaps and updated docs:

## End-of-session handoff
Task IDs, branch/head, latest develop base, what changed, what did not, shared files and any CR IDs, actual tests, failures/untested paths, next task. Put in issue/PR, avoid conflicting journal edits until integration. Review new handoff at next session. Update master status only with evidence. 
