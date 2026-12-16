# M3 critic pass (fo-self, Dec 17 ~12:00 AM IST)

Findings before push, each with the fix applied:

1. results.md hardcoded "20 defect classes"; the real count from expected.json is 24. Fixed: the runner now computes the class count from the planted set instead of quoting a stale number.
2. e04 (env-name ordering) is killed by cross-process hash randomization. If a future runner pins PYTHONHASHSEED, that kill goes dark. Documented: the runner must never set PYTHONHASHSEED; the two-run comparison is the intended detector.
3. README pointed at docs/PLAN.md; PLAN.md lives at the repo root. Fixed the reference.
4. Verbatim claim checked mechanically: diff of both extracted originals against /data/home/driftwatch/driftwatch/*.py shows only the two provenance header lines differ. The "real modules" claim is proven, not asserted.
5. Survivor l11 (unsorted directory walk) is unobservable to the current suites without a test that would itself depend on filesystem iteration quirks; left as the documented miss (roadmap item: an ordered-yield contract test with an injected walker).
6. Kill semantics: a mutant that crashes on well-formed input counts as killed (standard mutation-testing practice). Documented in results.md.

Verdict: ship. Headline stands at 29/30 (97%) catch, FPR 0 on the originals, $0 compute.
