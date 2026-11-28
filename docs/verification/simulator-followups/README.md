# Simulator QA follow-ups · #232 · 2026-11-28

## Changes

- Wrap the initial note-mode fallback in SafeAreaView so its saved-record message clears the status bar.
- Explain ambiguous menu products using capacity/ABV and wine vintage/whisky age, rather than telling every category to check vintage.
- Start home context and recommendation reads concurrently. Keep generation cancellation, snapshot recheck and tasteHash validation; no stale recommendation cache added. Server refresh still uses skeletons.

## Native verification

iPhone 17 Pro, iOS 27.2 arm64, latest JS through Metro 8085 in the existing native Debug build. Isolated temporary production QA account; no real user records touched.

Observed the initial mode sheet with the saved-record text below the status bar, and its light-question transition. Selected the synthetic menu in the actual system picker: native OCR read 5 lines, server parse produced 4 menu items. New candidate guidance wrapped without clipping. [Menu screenshot](menu-guidance.png).

Seeded eight synthetic positive notes across four categories. Home showed recent records independently, seven pager slots, then four category recommendations; moving to taste and back worked. [Loaded home](home-ready.png). No claim of measured latency improvement: the dependency waterfall is removed, but actual server/network delay remains.

Retested editing and saving a real note. First save displayed a retryable error; retry reached detail. Separate DB read verified nine total records and the exact edited note with edited_by_user=true. This is a recovered failure, not a failure-free save test. Do not treat the UI changes as eliminating network timeouts.

Temporary account deletion verified, temporary authentication route removed before commit. Android, physical devices, Release and keyboard/accessibility-size QA were not rerun.

## Automated validation

npm run check: typecheck, lint, tasting contracts and 496 passing tests / 15 environment skips. Home loader regression covers recommendation start before context resolves, no early result publication, cancellation, mismatched snapshots and optional failures.
