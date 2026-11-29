# Review: seed the locked FreeBSD source before the Ath12kWifi fetch

- **Verdict: APPROVED**
- Date: 2026-11-29
- Reviewer: independent review agent, started without context from the author's session
- Repository: `UniXNU-alioth-K40`
- Branch: `codex/k40-wifi-status`
- Base: `a4fd1472b3051712225543d458224a15c4b59f89` (the previous kernel-only run)
- Change under review: uncommitted working tree, `git diff --stat` = `.github/workflows/package.yml` +16, `porting.toml` +2. No staged changes.
- Not part of the change: `.gitattributes` is a pre-existing untracked file in the working tree. It is not staged, and this review did not touch it. This review page is a new documentation file.

## What the change does

The `fetch locked alioth Wi-Fi sources` step in `.github/workflows/package.yml`
(added block at lines 249-264) now seeds `$wifi/deps/freebsd` before it runs the
Ath12kWifi component's `tools/fetch-sources.sh`:

1. reads `freebsd.commit` from the component's `tools/source-lock.json` with a
   Python one-liner;
2. removes `$wifi/deps/freebsd` and creates a fresh repository with
   `git init -q`;
3. fetches that exact commit with `--depth 1 --filter=blob:none --no-tags` from
   `https://git.freebsd.org/src.git`;
4. initializes a non-cone sparse checkout and checks out `FETCH_HEAD` detached.

The component's `fetch-sources.py` then finds the directory, skips its own
`git clone`, verifies `HEAD` against the lock, imports the lock's sparse paths
and computes the required-file hashes. The step-level
`GIT_CONFIG_COUNT/KEY_0/VALUE_0 = core.sparseCheckoutCone=false` from the
earlier fix is unchanged.

`porting.toml` adds one `configuration` finding (line 35) and one `network`
finding (line 471) describing the failure and the seed.

## Verification performed

- `git diff --check`: clean. `bash -n` on the extracted step script: exit 0.
- `.github/workflows/package.yml` parses as YAML; the step keeps its
  `GIT_CONFIG_*` environment and the new block is inside the expected `run: |`
  scalar.
- `porting.toml` parses with `tomllib`. Both changed areas parse and both have
  the new finding.
- The component used for this check is the exact catalog revision:
  `components.toml` at the workflow's `UniXNU` pin `e0ee2ad9` names
  `Ath12kWifi` revision `28de7b91d7a880682b777e0e3564245a99dbc3f5`, and the
  cached feed checkout reports that same revision. Its
  `tools/fetch-sources.py` is the file the workflow runs.
- Independent end-to-end exercise of the new seed sequence, using WSL Git
  2.43.0:
  - `git init -q`, then
    `git fetch --depth 1 --filter=blob:none --no-tags https://git.freebsd.org/src.git 95719d8a895bf8170851e9844d9b4092b1d2b6fe`
    succeeded, and `FETCH_HEAD` was `95719d8a...`;
  - `git sparse-checkout init --no-cone` wrote the expected default patterns
    `/*` and `!/*/`;
  - `git checkout --detach FETCH_HEAD` produced `HEAD = 95719d8a...` and
    materialized only the root files;
  - before `sparse-checkout add`, the component-equivalent
    `git diff --name-only HEAD -- sys/compat/linuxkpi sys/net80211 sys/sys`
    printed nothing;
  - `git sparse-checkout add /sys/compat/linuxkpi/ /sys/net80211/ /sys/sys/`
    with the step's `GIT_CONFIG_*` variables set succeeded, and
    `sys/compat/linuxkpi/common/include/linux/types.h` was present with SHA-256
    `a1c4344a7a4909b0258b5a5db3f7d489544dedd5f2cf626072f3d6e39027ec14`;
    `sys/sys/param.h` was present;
  - after the add, `git diff --name-only HEAD -- ...` printed nothing and
    `git status --porcelain` printed nothing, so the seeded worktree is clean
    and the component's `git diff`/skip-worktree check cannot fail on it.
- `git fetch --depth 1 --filter=blob:none` of the same SHA from the lock URL
  `https://github.com/freebsd/freebsd-src.git` also succeeded (about 5 seconds
  from this host). `git ls-remote` on both hosts showed the same
  `releng/15.1` tip, `bb03631fe3b7a8bfa8071e8063f554528d4e4618`, which is the
  tip that made the component reject its own clone.
- The component's `resolve()` does `if not directory.exists(): clone ...`; the
  seed leaves `deps/freebsd/.git` in place, so no second clone occurs. The
  component's own `.gitignore` contains `deps/` and `out/`, so the seed does
  not dirty the component checkout identity.
- Record check: the `Porting record` checker's `validate()` and
  `check_changes()` were run against the working tree (with the changed paths
  `.github/workflows/package.yml` and `porting.toml`). It passes. This emulates
  `scripts/porting-record.py check --base a4fd147` without committing.

## Findings

1. **Non-blocking: the seed ignores the lock's `freebsd.url`.** The component's
   `tools/source-lock.json` at revision `28de7b91` names
   `https://github.com/freebsd/freebsd-src.git` as the FreeBSD source, but the
   new block hardcodes `https://git.freebsd.org/src.git`. The commit SHA makes
   the content identical (both hosts serve `95719d8a...`; I verified both
   fetches), so this is not a correctness failure. It does add a second host
   dependency that the lock does not name, ignores a lock field the component
   treats as part of its source definition, and means a future lock URL change
   would not be followed by the seed. Reading both `url` and `commit` from
   `source-lock.json` in the Python one-liner would keep one source of truth;
   using the lock URL (GitHub) also removes the extra host. The porting
   findings should name the host if the hardcoded value is kept.

2. **Non-blocking: the cached local fixture does not evidence the new `git init`
   path.** The feed under `.cache/wsl-build/UniXNU/out/feeds/Ath12kWifi-1dac77fa`
   is at the right component revision and its FreeBSD HEAD is the lock commit,
   but its `deps/freebsd/.git/logs/HEAD` records
   `clone: from https://github.com/freebsd/freebsd-src.git` at `bb03631f`,
   followed by a checkout to `95719d8a`; its `FETCH_HEAD` records a branch fetch
   from `https://git.freebsd.org/src`. That is a manual/older sequence, not the
   `git init` + SHA-fetch + `sparse-checkout init --no-cone` block under review.
   It may be an earlier fixture rather than the temporary feed the author used,
   so this is a test-coverage note, not a defect: the next kernel-only dispatch
   is the first CI execution of the exact block. I covered the exact block with
   the independent run above, but the author's recorded local claim should not
   be read as proof that this exact sequence ran.

3. **Non-blocking: a stale `deps/freebsd/.git` at the wrong revision is not
   repaired.** The guard only tests `[ -d "$freebsd/.git" ]`. On a fresh
   GitHub-hosted runner this is always false, which is the supported case. If a
   reused workspace already has a FreeBSD checkout at an older commit, the seed
   is skipped and the component exits on its revision check. Re-checking
   `git -C "$freebsd" rev-parse HEAD` and reseeding on mismatch would make the
   step self-healing; it is not needed for the current hosted-runner flow.

4. **Residual risk: runner Git version and the new seed host.** The independent
   seed test used Git 2.43.0; the macOS runner's Git was not available here.
   The second CI run already proved that the runner's Git accepts
   `sparse-checkout add` with leading-slash paths in no-cone mode (the Linux
   clone passed that point), so the same command will work for FreeBSD. The
   remaining untested-on-runner pieces are `sparse-checkout init --no-cone` and
   the filtered arbitrary-SHA fetch from `git.freebsd.org`; both succeeded here
   with a Git new enough for the first (2.25+) and the second (2.19+). The next
   `payload=false` dispatch exercises them. Finding 1 is the cheap way to also
   remove the extra host from that risk.

## Required checks

- **Correctness.** The seed produces a clean, locked FreeBSD checkout. `HEAD`
  is the lock SHA; the component's pre-add `git diff` is empty; the sparse add
  materializes the locked paths; the required file hash is readable; the
  post-add diff and status are clean. Shell syntax, YAML, TOML and path quoting
  are sound. `rm -rf "$freebsd"` is safe in this step: `$wifi` was proven
  non-empty by the preceding guard, `$freebsd` is the quoted
  `$wifi/deps/freebsd`, and `set -u` prevents an empty expansion.
- **Blast radius.** The change is confined to one step of the single `package`
  job in this device workflow. It does not touch the Linux clone, the default
  configuration of any other board or workflow, or the component checkout
  (the seeded `deps/` directory is ignored). It adds no new default.
- **Hidden prerequisites.** Network access to `git.freebsd.org` (or, preferably,
  the lock host), a Git with shallow/filter/arbitrary-SHA fetch support
  (verified on 2.43.0; macOS runner version remains a residual risk), and a
  `python3` with `json` are required. All inputs are public and
  repository/component files; no author-only key, cache or local file is used.
- **Record coverage.** `.github/workflows/package.yml` is claimed by both
  `configuration` (`.github/**`) and `network` (`.github/workflows/package.yml`),
  and both areas gained a finding in this change. The record checker's
  change-coverage emulation passes; `porting.toml` and `.md` files are skipped
  by the checker, so this page needs no finding.
- **Reversibility.** HEAD `a4fd1472...` is a named rollback point, and the change
  is uncommitted: `git checkout -- .github/workflows/package.yml porting.toml`
  restores the previous state. Reverting restores the known-failing FreeBSD
  fetch, so the rollback point is a baseline rather than a working run, but the
  change is small and independently reversible.
- **Smuggling.** The diff is limited to the seed block and two record findings.
  No debug leftovers, secrets, unrelated edits or overwritten work. The
  pre-existing untracked `.gitattributes` is not staged; this review page is
  documentation.

## Conclusion

No blocking findings. The new seed is correct under the tested conditions, is
step-scoped, keeps the component's own source-lock checks in charge, and the
two record areas that own the workflow path were both updated. Findings 1-4 are
follow-up/robustness notes; finding 1 is the one worth doing before the change
is relied on for a long-running CI path.
