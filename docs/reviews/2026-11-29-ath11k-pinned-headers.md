# Pin the Ath12kWifi headers before compiling the ath11k objects

**Verdict: APPROVED**

- Date: 2026-11-29
- Reviewer: independent reviewer agent, starting with no context from the author's session
- Repository: `UniXNU-alioth-K40`, branch `codex/k40-wifi-status`
- Base: `74be59d0efbc194ce3236f79ebded33b84d84fa8` (the run this change answers)
- Scope: the uncommitted working tree against that commit, `git diff --stat` = 2 files, 35 insertions, 30 deletions: `scripts/build-alioth-ath11k.py` and `porting.toml`. No staged changes; `git diff --check` is clean.
- Not part of the change: `.gitattributes` is a pre-existing untracked file (`*.patch text eol=lf`, mtime 2026-11-26, no history). It is not in the diff and must not be staged with this commit. This review page is a new documentation file.

## What the change does

`scripts/build-alioth-ath11k.py` compiles 40 objects (21 ath11k, 4 MHI, 11 shared
runtime, 2 QMI, `rbtree`, and the board object `AliothAth11k`) against the
Ath12kWifi shim. Its include path list has always contained a `pinned`
directory, whose purpose is to hold the Linux headers the shim includes but does
not keep copies of.

Before this change the recipe took the feed's `out/pinned` when that directory
already held `linux/netdevice_enums.h`, and otherwise built its own `out/pinned`
from a hand-written list of thirteen header names plus an `ieee80211-*.h` glob
(`patch_shared`, deleted at old lines 232-251). That list never created
`linux/netdevice_enums.h`, and no other include path can supply it because the
header is generated, not shipped by Linux.

The change:

1. adds `pinned_headers(shared)` (`scripts/build-alioth-ath11k.py:187-213`),
   which returns the feed's `out/pinned` when it already carries the header
   (`:201`), otherwise runs the component's own `tools/pin-headers.sh` through
   `bash` (`:206`), and raises with a specific message when that script is
   missing (`:204`), exits non-zero (`:207-209`), or leaves the header absent
   (`:210-212`);
2. calls it from `main()` in place of the fallback (`:354`);
3. drops the now-unused `linux` parameter from `patch_shared` (`:216`), whose
   only caller was `main()`;
4. in `porting.toml`, adds one network finding (`porting.toml:472`), rewrites the
   first sentence of the network `next_action` (`porting.toml:483`), and adds
   `scripts/build-alioth-ath11k.py` to the network area's `paths`
   (`porting.toml:439`).

## Findings

1. **Correctness — the failure the change answers is exactly what the logs
   show.** The per-object logs in
   `.../alioth_bootstrap/tree/build/alioth-wifi/ath11k-build/` are 40 files, and
   across all 40 there are exactly 40 `error:` lines, every one of them
   `'linux/netdevice_enums.h' file not found`. The include chain in each log is
   the repository's `drivers/AliothWifi/ath11k/compat/PongCompat.h:4` →
   `shim/include/lx_pci.h:4` → `shim/include/lx_ath.h:4` →
   `shim/include/lx_skb.h:9`, and the locked checkout's `lx_skb.h` line 9 is
   `#include <linux/netdevice_enums.h>`. The CI log
   (`logs.zip`, `bootstrap kernel and prelinked candidate` → `archive-22-build-alioth-wifi`)
   ends at `ath11k compile failures (logs kept):` followed by 40 object names —
   the same 21 + 4 + 11 + 2 + 1 + 1 the recipe's job list builds — and the job
   stops there, so `build kernel` (a separate step at
   `.github/workflows/package.yml:607`) never ran. The record's description of
   the run is accurate on every point I could check.

2. **Correctness — the deleted list really could not supply the header, and
   nothing else could either.** `deps/linux/include/linux/netdevice_enums.h` does
   not exist and no file under `deps/linux` mentions the name; the header is
   synthesised. The locked component
   (`unixnu.lock:4`, `28de7b91d7a880682b777e0e3564245a99dbc3f5`, confirmed by
   `git rev-parse HEAD` in the feed checkout) creates it in
   `tools/pin-headers.sh` with an inline `python3` heredoc that extracts the
   `netdev_priv_flags`, `netdev_stat_type` and `netdev_cmd` enums from
   `deps/linux/include/linux/netdevice.h`. The component's `tools/prepare.sh`
   runs that script as its second command; the workflow runs only
   `tools/fetch-sources.sh`, and neither that script nor `fetch-sources.py`
   pins. The CI log contains no occurrence of `prepare.sh`, `pin-headers` or
   `out/pinned`, only `out/source-identity.json`, which confirms that a
   freshly fetched feed has `out/` but no pinned set. The record's account is
   correct.

3. **Correctness — the invocation works, including the `cd` the script does.**
   `tools/pin-headers.sh` is a tracked blob at the locked revision with mode
   `100644`, so a checkout gives it no execute bit; invoking it as an argument to
   `bash` is the right form. The script begins with
   `cd "$(dirname "$0")/.."`, and an absolute-path invocation from an unrelated
   working directory resolves `$PWD` to the feed root: I copied the locked
   script into a scratch feed, ran it from a third directory, and it created
   `out/pinned/linux/netdevice_enums.h`. The synthesised file is byte-identical
   (2603 bytes) to the copy the locked feed already carries when written with
   LF; on this Windows host Python's text mode adds CR, so a literal comparison
   here differs by line endings only, and the runner, being POSIX, gets the same
   bytes as the feed copy. The new function is idempotent: a second run sees the
   header and returns without touching the directory.

4. **Correctness — all five branches behave as documented.** An independent
   harness (outside the repository, importing a copy of the changed module)
   passed 8/8 cases: pin-and-return, non-zero exit (message carries the tail of
   the script's stderr), exit 0 with no header ("did not produce"), no script
   ("is absent"), and already-pinned (the script is not run). Three extra cases I
   added also hold: a stale `out/pinned` with unrelated files is repaired
   because the script removes the directory first; a non-executable script still
   runs through `bash`; and a script that writes the header and then exits
   non-zero is reported as a failure rather than accepted. The failure text goes
   to stderr, which `build-alioth-wifi.py:60` propagates into the kernel log, so
   a bad feed fails with one readable message instead of 40 compiler errors.

5. **Non-blocking — the pinned set now comes from `shared/deps/linux`, not from
   `--linux`.** The recipe's interface still advertises
   `ALIOTH_LINUX=<linux tree>` as an independent input, and the compile flags
   take that tree through `-idirafter` (`:388`), but `pinned_headers()` generates
   the shim headers from `shared/deps/linux/include/linux/netdevice.h`
   regardless. If the two trees were different revisions, the netdevice enums
   would silently come from the feed's tree; if the feed has no `deps/linux` at
   all, the error names `tools/pin-headers.sh` and not the missing source tree.
   The only supported invocation passes the same directory for both
   (`.github/workflows/package.yml` sets `ALIOTH_LINUX=$wifi/deps/linux`), so
   this is not a defect today. A one-line check that the two `netdevice.h` files
   are the same file, or a sentence in the docstring saying the pinned set
   follows the feed, would close it.

6. **Non-blocking — a new host prerequisite, and a guard that is narrower than
   its message.** The deleted fallback was pure Python; the new path needs a
   working `bash` with `python3` visible to it. That holds on the macOS runner
   (the same `run:` blocks call `python3` directly and succeeded) and in WSL, but
   not on this Windows host, where a bare `bash` resolves to the blocked WSL
   launcher — I had to name PortableGit's `bash.exe` in the harness, and a
   Windows-path `shared` argument would additionally need conversion before the
   shell could read it. Also, `tools/pin-headers.sh` has no `set -e` and does
   not check its `ln -s` results: on this host it exited 0 while every link
   failed, and the new guard only tests `linux/netdevice_enums.h`, so a pinned
   set that is present but incomplete is accepted. On the runner this cannot
   happen, because `tools/source-lock.json` includes `/include/` in the Linux
   sparse set, so every header the script links exists.

7. **Record coverage — the path now has an owner and the owner changed.**
   `porting.toml` parses with `tomllib` into 15 areas. Before the change nothing
   matched `scripts/build-alioth-ath11k.py`; running the tools checkout's
   `check_changes()` against the HEAD record reproduces
   `scripts/build-alioth-ath11k.py: add its owner area and paths to porting.toml`.
   After it, `fnmatch` matches that path in `network` only (`porting.toml:439`),
   and the network area differs from HEAD in both `findings` (18 → 19) and
   `next_action`. `check_changes()` over the actual working-tree diff passes, and
   `python scripts/porting-record.py check --device <repo>` without `--base`
   prints `alioth: 15 structured areas checked`. This page is `.md` and is
   skipped by the checker, as `AGENTS.md` states.

8. **Record accuracy — the finding does not overstate the run, with one
   sentence worth tightening.** Every checkable claim in `porting.toml:472`
   holds: the three earlier steps passed (a failed step ends the job, and the job
   reached the kernel step), the failing step's name is exact, `archive-22` is
   the step that failed, all 40 objects failed on one header, the archive log is
   three lines and carries no compiler message, and no kernel or object was
   produced. The finding explicitly says the 40-object step remains unproven.
   The sentence I would reword is the bootstrap aside: the run shows the
   baseline link ending with undefined `_mockfs_*` and `_native_legacy_*`
   symbols and the driver continuing to the archives. Calling that "the
   cold-tree shape that pass tolerates" is an inference from the continuation,
   not from a completed pass — no log available to this review shows this
   bootstrap configuration finishing its link. The text does say "the final link
   never ran, so that is not evidence either way", which keeps it honest, but the
   next dispatch will test the header fix and the cold-tree link in the same
   step, and a second failure there must not be read as a regression of this
   change.

9. **Blast radius — one board, one archive step.** The only consumer of
   `scripts/build-alioth-ath11k.py` is `scripts/build-alioth-wifi.py:55`, which
   `board.toml`'s archive list names for this device only. No other board, OS
   profile, workflow or default is touched, and the only behavioural change is
   which directory supplies the shim's Linux headers. The record change is
   additive.

10. **Judgement — deleting the fallback rather than keeping it is right.** All
    40 jobs include `lx_skb.h` (every log says so), so the hand-written set could
    never compile a single object: the old code converted a clear missing-header
    error into 40 identical failures and hid the cause. The one scenario a
    fallback could serve — a component revision predating
    `tools/pin-headers.sh` — cannot arise under `unixnu.lock`, and a named error
    is the correct outcome there. Keeping a hand-maintained list beside a
    generator would also drift at the next Linux bump; there is no scenario in
    which it produced a working build.

11. **Smuggling — the diff is only the fix and the record.** One new function,
    one call site, one signature, one deleted block, plus three record strings.
    No debug output, no whitespace-only hunk, no unrelated edit, nothing
    overwritten. The untracked `.gitattributes` is unrelated to this change and
    must stay out of the commit.

## Reversibility

The change is uncommitted: `git restore scripts/build-alioth-ath11k.py porting.toml`
returns to `74be59d`, which is a named commit. Once committed, reverting that
commit restores the old fallback exactly, and the only side effect of the change
outside the repository is a `out/pinned` directory inside the feed checkout,
which is gitignored by the component (`deps/`, `out/`) and can be removed with
`rm -rf out/pinned`. Nothing is installed, cached or registered, and a runner is
discarded after the job.

## Validation performed and limits

Verified here:

- Read the full working-tree diff and the whole changed recipe; `git diff --check`
  clean; the module compiles (`py_compile`, bytecode then removed so the
  repository is as it was found).
- Counted the per-object logs (40 files, 40 error lines, all the same header) and
  read the include chain and the CI job log at the failing step, the object list,
  and the archive log. Read the workflow steps that precede and follow the
  failure, and confirmed `build kernel` is a later step that was skipped.
- Read the locked component checkout over its UNC path (revision confirmed
  `28de7b91...`): `shim/include/lx_skb.h`, `tools/pin-headers.sh`,
  `tools/prepare.sh`, `tools/fetch-sources.sh`, `tools/source-lock.json`,
  `deps/linux/include/linux/netdevice.h`. Ran the locked `pin-headers.sh` from a
  copied scratch feed and confirmed the generated header is byte-identical (LF)
  to the feed's existing copy. Did not modify the locked checkout.
- Ran an independent 8-case harness against a copy of the changed module and
  fake feeds; the interpreter override for `bash` is noted in finding 6.
- Parsed `porting.toml` with `tomllib`; compared the network area with HEAD;
  ran the tools checkout's `check_changes()` on the real diff (passes) and on the
  HEAD record (the expected ownership error); ran
  `python scripts/porting-record.py check --device <repo>` read-only (passes).

Not verified, and why it matters:

- No CI dispatch and no device boot. The fix's effect on the 40-object step is
  therefore still unproven; that is exactly what the rewritten `next_action`
  commits to, and the finding says so.
- The runner's `bash` and its ability to create symlinks were not exercised;
  only Git Bash on this host, where symlink creation is denied, which is why the
  generation result, not the link set, is what I compared. The workflow's other
  `python3` calls show the interpreter is reachable from the same shell.
- Whether the bootstrap pass produces `kernel.macho` after the archives link
  could not be settled: the uploaded artifact contains only `logs/` and the
  ath11k build directory, so neither `prelink/` nor `kernel/` is available. The
  record's statement that the final link never ran is consistent with the log,
  and its caveat is the right one.
- The author's own local feed already carries `out/pinned` (dated 2026-11-26), so
  a local end-to-end run of the recipe takes the early-return branch and does not
  exercise the new code; the first real execution of the pin branch is the next
  dispatch. My harness covers that branch, and the scratch feeds left in the
  temporary log area are named for the same five cases.
