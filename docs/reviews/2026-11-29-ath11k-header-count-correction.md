# Correct the header count in the deleted ath11k fallback

**Verdict: APPROVED**

- Date: 2026-11-29
- Reviewer: independent reviewer agent, starting with no context from the author's session
- Repository: `UniXNU-alioth-K40`, branch `codex/k40-wifi-status`
- Base: `931895155557ca89abd8ada06aa7819d9ed3a233`
- Scope: the uncommitted working tree against that commit, `git diff --stat` = 2 files, 3 insertions, 3 deletions: the docstring of `pinned_headers()` in `scripts/build-alioth-ath11k.py` and one network `findings` string in `porting.toml`. No staged changes; `git diff --check` is clean.
- Not part of the change: `.gitattributes` is a pre-existing untracked file (`*.patch text eol=lf`), absent from the diff and must not be staged. This review page is a new documentation file.

## What the change does

Commit `2918f00` deleted the fallback in `patch_shared` that built its own
`out/pinned` when the feed had none, and the comment it added described that
block as "fourteen headers". The author says that figure was never counted. This
change replaces it with a counted description in both places that carried it:

1. `scripts/build-alioth-ath11k.py:195-196` — the docstring now says "thirteen
   names plus the nine `ieee80211-*.h` siblings -- twenty-two links in all";
2. `porting.toml:472` — the same sentence in the third-dispatch finding now says
   "thirteen names plus the nine `ieee80211-*.h` siblings", with the total
   omitted.

No code, path, signature or control flow changes; both edits are prose.

## Findings

1. **Correctness — the counts in both strings reproduce.** The removed literal
   (`git show 2918f00^:scripts/build-alioth-ath11k.py`, old lines 234-241) has 13
   distinct keys, confirmed by `ast`: `linux/mhi.h`, `linux/ieee80211.h`,
   `linux/soc/qcom/qmi.h`, `net/cfg80211.h`, `net/regulatory.h`, `net/codel.h`,
   `net/ieee80211_radiotap.h`, `linux/nl80211.h`, `linux/rfkill.h`,
   `uapi/linux/rfkill.h`, `net/mac80211.real.h`, `linux/kconfig.h`,
   `linux/sizes.h`. The `include/linux/ieee80211-*.h` glob matches 9 files in
   the locked tree at `.../Ath12kWifi-1dac77fa/deps/linux`, whose `HEAD` is
   `458c6079fc1d41d564c37679c8ace02cd83ee817`, the commit in the component's
   `tools/source-lock.json` (`v7.0.14`): `-eht`, `-he`, `-ht`, `-mesh`, `-nan`,
   `-p2p`, `-s1g`, `-uhr`, `-vht`. The glob keys cannot collide with the literal
   key `linux/ieee80211.h`, so the dict held 22 entries and the loop made 22
   symlinks. Thirteen and nine are right, and so is twenty-two. The wording is
   also the precise one: thirteen are link names, and two of them
   (`linux/rfkill.h`, `uapi/linux/rfkill.h`) point at the same source file, so
   "thirteen headers" would have been the looser claim.

2. **Correctness — the block really created no `netdevice_enums.h`.** Removed
   lines 233-251 do only `mkdir`, `dest.unlink(missing_ok=True)` and
   `dest.symlink_to(src)`; there is no `write_text`, no generator, no exception
   for the synthesised header. The only `netdevice_enums.h` in the block is the
   early-return test on the feed's copy. So the substantive claim the count
   illustrates holds: the fallback linked existing files and could not supply the
   one generated header every object needed. The 40-object failure the sentence
   cites is the one recorded in `porting.toml:472` and established in
   `docs/reviews/2026-11-29-ath11k-pinned-headers.md:45-59`; I did not re-read
   the CI logs for this review (see limits).

3. **Correctness — no new figure is wrong, and nothing else still says
   fourteen.** `git grep -n fourteen` over tracked files returns one hit,
   `package/BootLog.c:119`, about the display's counters, unrelated to this area.
   `git grep -nE "thirteen|twenty-two"` returns only the two edited strings and
   the earlier review page, which already said "thirteen header names plus an
   `ieee80211-*.h` glob" — consistent, so the record and its review now agree
   instead of disagreeing. The TOML string carries one figure (13 + 9 named
   implicitly) and no total; the docstring carries 13, 9 and 22. None of the three
   contradicts the deleted code.

4. **Correctness — nothing behavioural changed.** `python -m py_compile
   scripts/build-alioth-ath11k.py` passes (bytecode removed afterwards, tree left
   as found). `porting.toml` parses with `tomllib` into 15 areas; a leaf-by-leaf
   comparison against `9318951:porting.toml` shows one differing area, `network`,
   and inside it one differing list element, `findings[18]`, whose only change is
   "fourteen header" → "thirteen names plus the nine `ieee80211-*.h` sibling".
   `python scripts/porting-record.py check --device <repo> --base 9318951`, run
   from `//wsl.localhost/Ubuntu-24.04/root/k40-build/UniXNU`, prints
   `alioth: 15 structured areas checked` and exits 0.

5. **Record coverage — the owning area is updated in the same working tree.**
   `scripts/build-alioth-ath11k.py` is listed in `network.paths`
   (`porting.toml`, network area), and the network `findings` changed with it, so
   the rule in `AGENTS.md:102-104` is satisfied. One caveat about how that was
   checked: `check --base` computes changed paths as `git diff --name-only base
   HEAD`, and this change is uncommitted, so that diff is empty and the ownership
   assertion was not actually exercised by the run — it passed vacuously on that
   point and meaningfully on the schema. I re-applied the same `check_changes`
   logic to `git diff --name-only 9318951` (working tree): the script path has
   exactly one owner, `network`, and `network.findings` differs from the base, so
   the rule passes for real and will pass on commit. `porting.toml` itself has no
   owner, which is normal; the file is only ever edited through its areas.

6. **Non-blocking — the new sentence breaks the file's own wrapping.**
   `scripts/build-alioth-ath11k.py:196` is 157 characters; the docstring around
   it wraps at about 95, and the "The shim's `lx_skb.h` includes ..." clause was
   pulled onto the same line. There is no repository line-length configuration, so
   nothing enforces this, and it does not affect the verdict. Re-wrapping the
   paragraph would read better:
   `... -- twenty-two links in all -- that` / `never created netdevice_enums.h.`

7. **Judgement — the record string should carry the correction, and in place is
   the right way to carry it.** A count of code that has since been deleted is a
   description, not an observation: no log ever showed fourteen, so nothing is
   lost by fixing it where it stands, and the finding's job is to describe run
   `46213931884` accurately to the next reader. Appending a dated correction
   finding would instead leave two counts in the record for one deleted block and
   make every future reader reconcile them. The asymmetry worth keeping: a wrong
   *measurement* (a log line count, an object count, a hash) should be corrected
   by an appended dated finding so the audit trail survives, while a wrong
   description of code that no longer exists should be edited in place. This is
   the second case, and the finding keeps its original date because the event it
   describes has not changed.

## Reversibility

The change is uncommitted: `git restore scripts/build-alioth-ath11k.py
porting.toml` returns to `9318951`, a named commit. Once committed, reverting that
commit restores the "fourteen headers" wording exactly. Nothing outside the two
files is touched — no build output, no cache, no feed.

## Validation performed and limits

Verified here:

- Read the full working-tree diff, the whole `pinned_headers()` docstring, and
  the complete deleted block from `git show 2918f00^:scripts/build-alioth-ath11k.py`;
  `git diff --check` clean.
- Counted the removed dict keys with `ast` (13, and listed them) and the
  `ieee80211-*.h` files in the locked feed's `deps/linux/include/linux` (9, and
  listed them), after confirming that tree's `HEAD` is the locked commit and that
  all 12 distinct source paths the block would link exist. Read the feed's
  `tools/pin-headers.sh` for comparison.
- Parsed `porting.toml` with `tomllib`, diffed it area by area against
  `9318951:porting.toml`, and simulated the checker's ownership rule against the
  working-tree diff.
- Ran `python scripts/porting-record.py check --base 9318951` from the tools
  checkout over the UNC path, read-only; ran `py_compile` and deleted the
  bytecode it produced; ran no `git add`, `commit`, `push`, `checkout`, `restore`
  or `stash`; did not start WSL or touch `C:\Users\BangBang\Documents\CodexZone`.

Not verified, and why it matters:

- I did not re-open the run's per-object logs or `logs.zip`; finding 2's failure
  claim rests on the record and the earlier review, not on a fresh read. The
  count itself is a fact about the repository, which I did check directly.
- The 9-file glob is counted on this host's copy of the locked feed. It is the
  same commit the build fetches (`458c6079`), but I could not run the recipe's
  glob expression against a sparse checkout made by CI to confirm the sparse set
  yields the same 9; `/include/` is in the lock's sparse paths, so it should.
- No CI run and no boot. Nothing here needs one: both edits are prose, and the
  behaviour they describe was settled by `2918f00`.
