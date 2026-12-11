# KhanFliX TV

Saad's Apple TV build of Nuvio: [bobsupra/NuvioTVOS](https://github.com/bobsupra/NuvioTVOS) (branch `main`)
plus the fork's patches, renamed to **KhanFliX** at build time. The app's source is not stored here;
each build checks out the upstream commit, applies the patches and rebrands it.

## Getting the app

Every new upstream commit or patch change publishes an unsigned IPA to
[Releases](https://github.com/skhan85/NuvioTV/releases/latest) as
`tvos-bob-v<version>-fork.<upstream sha7>.<fork hash>`. atvloadly installs new releases on the Apple TV
between 3 and 6 AM. To sideload by hand, see [INSTALL.md](INSTALL.md).

## What's in this repo

| Path | What it is |
| --- | --- |
| `bob-patches/` | The fork's changes, one patch per group of upstream files; [`bob-patches/README.md`](bob-patches/README.md) maps features to patches. `BASE` is the upstream commit they were made against. |
| `scripts/rebase_patches.py` | Applies the patches on `BASE` and rebases them onto the commit being built, settling simple clashes on its own (`python3 scripts/test_rebase_patches.py`). |
| `branding/` | `rebrand.py tvos <source>` renames the app to KhanFliX and installs the artwork (`python3 branding/test_rebrand.py`). |
| `.github/workflows/bob-fork-release.yml` | Twice-daily build: a Linux job checks the patches and the rebrand, then a macOS job builds and publishes the IPA. |
| `.github/workflows/auto-rebase-patches.yml` | Switched off in GitHub; the VPS patch agent does this job now. |
| `.github/workflows/runner-retry.yml` | Re-runs a build when GitHub never assigned a runner. |
| `CLAUDE.md` | Working rules for Claude sessions in this repo. |

## License

The upstream app's license applies; see [LICENSE](LICENSE).
