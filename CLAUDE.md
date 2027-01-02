# KhanFliX TV (Saad's Apple TV fork of Nuvio)

This repo builds KhanFliX TV: bobsupra/NuvioTVOS (branch `main`) plus Saad's patches, renamed
to KhanFliX at build time. The app itself is not stored here. The skills under `.claude/` and
`.agents/` came with the repo this fork started from and are not part of the build. (Its other
leftovers, `NuvioMobile/`, `docs/`, `design/`, `marketing/` and `scaffolding/`, were removed in
Dec 2026; they are in the git history.)

## How a build is made

- `bob-patches/*.patch` holds the fork's changes, grouped by FILE: every upstream file the fork
  edits belongs to exactly one patch, so no file may appear in two patches. `bob-patches/README.md`
  maps features to patches and says which areas each patch owns. Patch names change sometimes;
  list the directory instead of assuming names.
- `bob-patches/BASE` is the full upstream SHA the patches were made against.
- `scripts/rebase_patches.py` applies the patches on BASE and rebases them onto the upstream
  commit being built. It settles simple clashes on its own (both sides adding lines, re-indents,
  else-if chains, …); a real conflict exits with code 2. Settled spots are written to the commit
  message and the release notes. Tests: `python3 scripts/test_rebase_patches.py`.
- `scripts/rebase_patches.py` and `scripts/test_rebase_patches.py` are kept byte-identical with
  skhan85/NuvioMobile: change both repos together. The test warns (never fails) when the copies drift.
- `branding/rebrand.py tvos <source>` renames the app to KhanFliX and installs the artwork after
  the patches are applied. Bundle ID, storage keys, backend URLs and the sync client name stay as
  upstream has them. Tests: `python3 branding/test_rebrand.py`.

## Workflows (`.github/workflows/`)

- `bob-fork-release.yml` (06:41 and 18:41 UTC, on push, and from Saad's Raspberry Pi) builds bobsupra's newest
  commit that is at least `SOAK_HOURS` (24) old, never older than BASE (input `newest` skips the wait): a Linux
  `verify` job checks the patches and the rebrand, then the `xcode-27` macOS job builds the
  unsigned IPA and publishes `tvos-bob-v<version>-fork.<upstream sha7>.<fork hash>`. atvloadly
  installs new releases between 3 and 6 AM.
- A patch conflict gets a 24-hour grace period, counted from the first upstream commit missing
  from the newest release: inside it the run is cancelled quietly with a warning; after it the
  run fails so GitHub emails Saad.
- `auto-rebase-patches.yml`: switched off in GitHub (Dec 2026) to cut Mac builds after GitHub
  disabled Actions on the forks for heavy use. Its job is done by Saad's VPS script
  (`/home/ubuntu/nuvio-fork-patches/auto_patch_agent.py`, cron :10 and :40), which rebases the
  patches, pushes them with `[skip ci]` so the scheduled release build picks them up, and repairs
  failed builds. Keep build triggers few.
- `runner-retry.yml`: re-runs a build when GitHub never assigned a runner. Leave it alone.

## Rules

- Saad edits the workflows himself; don't undo his changes to them.
- Never force-push, and never delete releases, tags or branches.
- Fork code goes in `Fork/` files where possible, so patches touch busy upstream files as
  little as possible. Comments on fork changes start with `Fork:`.
- The fork splits some long SwiftUI bodies (ContentView in NuvioTVApp.swift, DetailsScreen)
  into helpers so the Swift compiler finishes in time; keep that structure.
- The TMDB key comes from the `TMDB_API_KEY` secret via `Fork/ForkSecrets.swift`. Never put keys
  or secrets in commits or messages.
- iOS/tvOS code can't be compiled outside macOS; the CI build is the compiler.
