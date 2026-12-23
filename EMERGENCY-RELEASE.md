# Emergency release

How a security fix ships from this repository without waiting for the normal release cadence. Response targets and
how to report a vulnerability are in the organisation's [SECURITY.md](https://github.com/arkwarden-io/.github/blob/main/SECURITY.md).

1. **Keep it private.** Open a draft security advisory for the report in this repository (**Security → Advisories →
   New draft security advisory**), and request a CVE from it if one applies. Prepare the fix in the advisory's
   temporary private fork. Actions don't run there, so run the tests locally.
2. **Fix PR.** When the fix is ready, open it against `main` as a `fix:` commit (never `fix!:`, which the
   title check refuses; if it changes behaviour users rely on, say in the pull request what they must change). release-please makes the next release a patch release. Every required check runs, as on any pull request; none is skipped. Merge it as soon as
   they pass, to keep the window between the public fix and the release short.
3. **Dependency cooldowns don't hold a fix back.** This repository has no automated update cooldown to wait
   out: the fix PR bumps the dependency by hand.
4. **An upstream fix less than 24 hours old.** Go modules have no install-time age gate here. Take the upstream
   fix as an exact version in `go.mod`, check its `go.sum` hashes come from the module proxy, and say in
   the fix PR that the version is newer than the usual cooldown.
5. **Release.** Merge the release pull request release-please opens; that creates the `vX.Y.Z` tag and the
   GitHub release. `release.yml` then runs the tests, builds the archives with GoReleaser, signs them with cosign,
   attests their build provenance and attaches the files to the release.
6. **Check what shipped.** `gh attestation verify <archive> --repo arkwarden-io/arkwarden` passes for the
   archives, and the signed checksums verify with cosign.
7. **Publish the advisory.** Publish the draft advisory, naming the fixed version and its commit SHA. Published advisories reach
   the GitHub Advisory Database, which drives Dependabot alerts for everyone who depends on this repository.
8. **Tell users who pin.** Anyone who installed a pinned version keeps it until they upgrade: the advisory gives the new version and checksums.
