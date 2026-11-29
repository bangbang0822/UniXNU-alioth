# Record the first kernel-only pass that links the Wi-Fi stack

**Verdict: APPROVED**

- Date: 2026-11-29
- Reviewer: independent reviewer agent, starting with no context from the author's session
- Repository: `UniXNU-alioth-K40`, branch `codex/k40-wifi-status`
- Base: `2918f00a4eeffedacaed1766eb663dd274e5ff1d` (the commit the recorded run built)
- Scope: the uncommitted working tree against that commit, `git diff --stat` = 1 file, 3 insertions, 2 deletions: `porting.toml` only. No staged changes; `git diff --check` is clean.
- Not part of the change: `.gitattributes` is a pre-existing untracked file, absent from the diff, still untracked and unstaged. This review page is a new documentation file.
- This page has been through two rounds of revision. The reconciliation section records what was asked for at each round and what the text now says.

## What the change does

The diff records one GitHub Actions result and changes no code:

1. one new `network` finding (`porting.toml:473`) describing run `46216936061`;
2. one new `host` entry appended to the network `evidence` array (`porting.toml:485`), which stays a single physical line and grows from six entries to seven;
3. the opening clause of the network `next_action` (`porting.toml:484`), rewritten from "rerun package.yml with payload=false ... confirm the kernel log reports 40 objects" to "the compile side is closed ... what remains is the payload path and the device round", with a clause saying where the object-count line survives.

The run it documents built `2918f00`, whose only code change was the pinned-header fix already reviewed in `docs/reviews/2026-11-29-ath11k-pinned-headers.md`.

## Reconciliation with the earlier reviews

**First pass — CHANGES REQUESTED on two findings**, both in the sentence explaining why the run cannot show a literal 40-object line.

- *Blocking then: the three skipped steps were given one cause, and the log roles were inverted.* The text attributed `build payload`, `bootimg` and the `build-logs` upload alike to the missing `UNIXNU_DATA_SEED_URL`, and said "the step log carries only the command banners" while the clause after it correctly said the upload runs only on failure. Three steps with one wrong cause, and the one sentence that mattered pointing at the wrong file.
  *Resolved in the first revision.* The finding now gives three causes — `build payload` because no seed was supplied, `bootimg` because the dispatch carried `payload=false`, the upload because it runs only on failure — which match `steps.seed.outputs.have` (`.github/workflows/package.yml:633`, set at `:187` from the secret read at `:167`), `inputs.payload != 'false'` (`:646`) and `if: failure()` (`:657`). It now says the recipe prints its count and that the run helper sends it to `out/alioth/<profile>/<config>/logs/archive-22-build-alioth-wifi.log` while the job log keeps only the banner. Verified against the tools checkout: `run()` writes the child's stdout to `log_file` and prints nothing but `+ command` (`scripts/unixnu/util.py:51`, `:57-60`), `build_archives()` passes `ctx.logs / f'{label}.log'` (`scripts/unixnu/kernel.py:169`), and `ctx.logs` is `work/logs` after `work` is subdivided into `<device>/<os_name>/<config>` (`scripts/unixnu/config.py:146`, `:163-166`). The two printed strings are real: `PASS: %d ath11k/shared objects compiled` (`scripts/build-alioth-ath11k.py:424`) and `BUILT`, archive, count, `objects` (`scripts/build-alioth-wifi.py:79`). The conclusion that no passing run publishes the line now follows from the failure-only upload instead of contradicting the same sentence.
- *Blocking then: the counting rule was absent, so the six symbol counts could not be reproduced.* A reader grepping `mhi` got 138 against a record that said 133, with no rule to appeal to.
  *Resolved in the first revision for the six counts, by stating the rule; the aside added to explain the gap then introduced the second round's defect.*

**Second pass — CHANGES REQUESTED on one finding**: the added aside "`mhi` alone gives 138" contradicted the basis the same sentence declared, because bare `mhi` over the 288,838 `nlist_64` entries is 142 and 138 is the count over the 72,350 distinct names.

*Resolved in this revision.* The clause now reads "`133 contain _mhi_ (both underscores; the bare string mhi gives 142 over the same entries)`". Re-measured against the shipped kernel: 288,838 entries, bare `mhi` = 142 over those entries and 138 over distinct names, so the figure and the basis now agree. That was the only remaining blocker, and the change to it is confined to the parenthetical: the six headline counts, the surrounding sentences, the `evidence` entry and the `next_action` clause are the text the previous round reviewed.

## Findings

1. **The counting clause is now self-consistent and reproduces exactly.** Parsing `LC_SYMTAB` (cmd `0x2`, `symoff 87149808`, `nsyms 288838`, `stroff 91771264`, `strsize 2585184`) and applying case-sensitive substring matching to the `nlist_64` names: `ath11k` 776, `_mhi_` 133, `qmi` 80, `qrtr` 7, `_nw_` 58, `_lx_` 101 — all six the same over entries and over distinct names, which is why only the aside was ever sensitive to the basis. `288,838` is the true `nsyms`, bare `mhi` is 142 over those entries, and the parenthetical says exactly that. A later reader can now reach every number in the sentence from the artefact without guessing which population to use.

2. **The run identity and step list are exact.** Unauthenticated API: run `46216936061`, workflow `package`, run number 75, `workflow_dispatch`, head `2918f00a4eeffedacaed1766eb663dd274e5ff1d` on `codex/k40-wifi-status`, `completed` / `success`, `2026-11-29T02:41:00Z` to `03:09:07Z` — 28 minutes 7 seconds, so "28 minutes" is right. One job, labels `macos-26`, steps `success` at 10 `fetch locked alioth Wi-Fi sources`, 14 `verified root inputs`, 15 `adreno ABI include dir`, 16 `bootstrap kernel and prelinked candidate`, 18 `build kernel`, 19 `build firmware`; `skipped` at 20 `build payload`, 21 `bootimg`, 22 `build logs`. Every step name the record uses is the step's own name. The job log shows the kernel-only branch actually taken ("Kernel only: the payload runtime ... is not prepared", 02:59:19), so `payload=false` is confirmed independently of the input declaration. Exactly one artefact was published, `images-17` (89,275,106 bytes) — no `build-logs-17`, no `boot.img`.

3. **The kernel identity is exact.** `sha256sum` on the extracted artefact gives `39c9371c5631197ba293f008d62e9156ce06c78b07ee302043078480c39f3964` at 127,217,664 bytes, matching the log line at 03:06:58 and both record strings. The bootstrap kernel in the same artefact is a different file (`b4ff7ce9...`, 52,035,584 bytes, sha printed at 02:59:18), so the 127 MB figure cannot have come from the wrong pass.

4. **The archive claim holds, and the causal attribution is sound.** `== kernel: archive-22-build-alioth-wifi` appears twice, at 02:58:23.609 in the bootstrap pass and 03:03:58.767 in the shipping pass, each followed within four seconds by an unrelated step banner and no object name — which the finding now explains instead of asserting. Attribution to the pinned-header fix is testable and passes: `git diff 74be59d 2918f00 --stat` is three files — `scripts/build-alioth-ath11k.py`, `porting.toml` and the review page — so that script is the only executable difference between the run that failed on 40 objects and the run that did not.

5. **The bootstrap baseline-link sentence is phrased as a carried-over observation, which is the honest form.** "on the same two families run 46213931884 recorded, undefined `_mockfs_*` and `_native_legacy_*`" states where the comparison comes from instead of implying it was re-derived here. What this run does show is exact: the 02:57:09 link lists six undefined symbols, three `_mockfs_*` and three `_native_legacy_*`, then `ld: symbol(s) not found`, then the archive recipes, then `build-xnu-4k-baseline.sh` again at 02:58:33 and `== kernel: prelink` at 02:59:11 — so "before its own final link succeeds and the prelink candidate is emitted" is right. The shipping pass's own baseline failure at 03:02:56 names a wider set (`_native_ram_block_*`, `_native_verified_block_*`, `_sheng_pmgr_run`), and the record does not claim otherwise.

6. **The symbol evidence is stronger than the record says, and the record does not over-claim the 40.** Every one of the 776 + 133 + 80 + 7 + 58 + 101 entries has a section number (`N_SECT`), none is `N_UNDF`, and the five named examples exist as `_alioth_ath11k_pci_init`, `_alioth_ath11k_wmi_submitted`, `_alioth_ath11k_mhi_failed`, `_alioth_wifi_start`, `_mhi_fw_load_handler`. "Compiled and bound rather than skipped" is the right description. The symtab proves the stack is present, not that all forty objects were pulled in, and the finding does not ask it to: the count stays with the recipe's exit status, which fails if any of the forty does (`scripts/build-alioth-ath11k.py:423`).

7. **Nothing in the change implies a device or radio result, and the absences are disclosed.** The evidence entry ends "Compile and link evidence only: no MHI BHI/SBL, SMMU, QRTR/QMI, WMI_INIT, scan, association or traffic was exercised, and no boot was made on the phone." The finding names the missing boot image separately ("this commit has no boot image"), and `next_action` makes producing one the first step of what remains. `completion` and `limits` are untouched, so the area still cannot be marked done on this evidence.

8. **The count is now reachable in principle, which it was not before.** "Reading the count needs one of: upload the log on success, print it from the kernel step, or a local build" is correct on all three: the recipe writes the line, the runner's copy dies with the runner, and only a retained or re-printed log survives. This replaces the previous `next_action` instruction to "confirm the kernel log reports 40 objects", which the old text left unsatisfiable without saying so. A future reader is no longer sent looking for a line no passing run can publish.

9. **Record coverage and schema are valid.** `porting.toml` parses with `tomllib` into 15 areas; only `network` differs from `HEAD`; findings 19 → 20, evidence 6 → 7, `status`, `paths`, `completion` and `limits` unchanged. The three earlier run findings (46169929767, 46172549504, 46213931884, at `porting.toml:470-472`) are byte-identical to `HEAD`, the six earlier evidence entries are byte-identical, and the evidence array is still one entry per ` }, { ` with seven entries on one physical line. `python scripts/porting-record.py check --device <repo> --base 2918f00` prints `alioth: 15 structured areas checked` and exits 0. The diff touches no code path, so `check_changes()` raises no ownership requirement; it skips `porting.toml` and `.md` in any case (`scripts/porting-record.py:139`).

10. **Smuggling — the diff is additive and nothing unrelated came in with either revision.** One finding appended, one evidence entry appended, one clause rewritten, one clause added to `next_action`. The `-U0` diff has exactly one added finding line and one replaced `next_action` line and one replaced `evidence` line, so the second revision's edit stayed inside the parenthetical it was meant to change: no whitespace-only hunk, no debug output, no other area touched, no earlier string shortened, and none of the text the first review accepted was traded away to satisfy the second.

## Reversibility

The change is uncommitted and touches one file: `git restore porting.toml` returns to `2918f00`, a named commit. Once committed, reverting that commit restores the previous wording exactly. Nothing outside the repository is affected — no dispatch, no artefact, no cache, no device state — and the review page is a separate new file that can be deleted on its own.

## Validation performed and limits

Verified here:

- Read the full diff and the surrounding network area in every revision; `git diff --check` clean; `git diff --stat` one file, +3/−2; `git diff -U0` shows one added finding line and one replaced `next_action` and `evidence` line each; `git status --short` shows only ` M porting.toml`, the untracked `.gitattributes` and this page.
- Pulled run `46216936061` and its job list unauthenticated from the GitHub API; read status, conclusion, head SHA, branch, event, timings, runner labels and every step's conclusion; listed the run's artefacts (one: `images-17`).
- Read the 3,091-line job log at both `archive-22` occurrences, both baseline-link failures, both prelink sections and the firmware section; confirmed the kernel-only branch line and the absence of any `PASS:`/`BUILT`/object-name line anywhere in it.
- Computed `sha256sum` and the size of both `kernel.macho` files in the extracted `images-17` artefact.
- Re-ran an independent Mach-O parser (25 load commands, `LC_SYMTAB`, `nlist_64`) and counted the six families over entries and over distinct names, plus the bare-`mhi` figure the final parenthetical states; checked `n_type` for all of them.
- Read the tools checkout over its UNC path, unmodified: `scripts/unixnu/util.py`, `scripts/unixnu/kernel.py`, `scripts/unixnu/config.py`, and the two recipes that print the count, to confirm the log path, the banner-only job log and the failure-only upload.
- Parsed both record revisions with `tomllib` and compared every area, finding, evidence entry, `limit`, `path` and `completion`; ran `scripts/porting-record.py check --base 2918f00` read-only over the UNC path.

Not verified, and why it matters:

- No CI dispatch and no device boot, by direction. Nothing on the phone side is touched by this change, and the record makes no device claim.
- The runner's `logs/archive-22-build-alioth-wifi.log` is gone with the runner. I established that the file exists and what it carries from the driver and the recipes, not from the file itself, so the `PASS: 40 ...` line remains unseen — which is the gap the record now describes correctly.
- Run `46213931884`'s logs and `build-logs` artefact need authentication and were not read. The record presents that comparison as carried over from the earlier finding rather than as a measurement made here, which is the accurate form; a reader still cannot re-derive it from this page.
- Only the macOS runner's behaviour at `macos-26` is evidenced; no other OS value was exercised.
