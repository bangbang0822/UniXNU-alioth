# Review — Mesa Darwin SDK endian/dladdr patch, workflow splice and record

Date: 2026-11-29
Branch: `codex/k40-wifi-status`
Head: `6e6b72d8a7a99578f27824ec8fb00b2349f2c3e6` (`build(ci): upload the hidden Mesa logs on failure`)
Change under review: uncommitted working-tree edits — new untracked
`patches/mesa/darwin-sdk-endian-and-dladdr.patch`, `.github/workflows/package.yml`
(`build kernel` step), `porting.toml` (three findings)
Reviewer: independent reviewer agent, no context from the author's session

## Verdict

**CHANGES REQUESTED**

The patch itself is correct and applies to the pinned Mesa revision, and the record
checker passes. The workflow plumbing that is supposed to get the patch into the
payload build is broken in two independent ways: it references an undefined shell
variable before doing anything else, and it edits a file that the very next command
reassembles from the tools checkout, discarding the edit. As written, no dispatch —
`payload=true` or `payload=false` — reaches the payload build with the patch applied,
so the failure this change exists to fix would recur unchanged. The record then
describes the discarded mechanism as if it were effective.

Two blocking findings (1, 2), one process blocker under the high-risk rule (3), and
one blocking record-accuracy finding (4).

## What was reviewed

```
git status --short --branch
## codex/k40-wifi-status...origin/codex/k40-wifi-status
 M .github/workflows/package.yml
 M porting.toml
?? .gitattributes
?? patches/mesa/darwin-sdk-endian-and-dladdr.patch
```

`git diff --check` is clean. The diff is exactly the three described parts: one new
file (1342 bytes), 23 added lines in `package.yml` (one comment block, the tree
lookup, and the Python heredoc), and three added `porting.toml` findings — one in
`configuration` (`paths` include `.github/**`), one in `network` (`paths` include
`.github/workflows/package.yml`), one in `packaging` (`paths` include `patches/**`).
`.gitattributes` (`*.patch text eol=lf`) is untracked and must stay untracked; see
finding 12.

Tools checkout read (pinned mirror): `//wsl.localhost/Ubuntu-24.04/root/k40-build/UniXNU`.
Mesa source read over HTTPS at the pin `85fda3b36405bcaea8bffc64aa4f2651dc90770d`.

## Findings

### 1. [BLOCKER] `$out` is undefined in the `build kernel` step — the step fails at the first new line

`package.yml:627` is `tree=$(ls -d "$out"/*/alioth/tree | head -1)`, and the step has
already run `set -euo pipefail` (line 616). `out` is a shell variable assigned once,
at `package.yml:475`, inside the *previous* step's shell (`bootstrap kernel and
prelinked candidate`); nothing exports it:

- `grep` for `GITHUB_ENV` writes in the workflow finds `UNIXNU_PATCH_MESA` (216),
  `ALIOTH_WIFI_SHARED`/`ALIOTH_LINUX` (277-278) and `ADRENO_ABI_DIR` (446) only — no
  `out`.
- The job-level `env:` block (package.yml:62-79) has five keys, none `out`.
- The step has keys `name`, `working-directory`, `run` only (parsed with PyYAML); each
  `run:` is a fresh shell, so a previous step's local variable cannot leak in.

Under `set -u`, bash terminates with `out: unbound variable` and exit 1 before the
heredoc runs. Every dispatch fails there in seconds, including the kernel-only path.
The workflow already carries the correct spelling of the same lookup at
`package.yml:607`: `"$GITHUB_WORKSPACE"/UniXNU/out/alioth/*/alioth/tree`.

Fix: define `out="$GITHUB_WORKSPACE/UniXNU/out/alioth"` in this step (or write it to
`$GITHUB_ENV` where it is first computed), or repeat the line 607 form.

### 2. [BLOCKER] The splice edits the assembled tree; `./unixnu build kernel` overwrites that file before the payload builder reads it

The payload builder is executed from the tree, so the tree file really is the one
read — but it is rebuilt from the tools checkout on every `build` invocation:

- `scripts/unixnu/runtime.py:101` runs `[sys.executable, ctx.tree / spec['tool'], ...]`
  with `cwd=ctx.tree`; `board.toml:1078` names `tool = "scripts/build-boot-runtime.py"`;
  `scripts/build-boot-runtime.py:22,75` set `ROOT = parents[1]` and read
  `ROOT/scripts/data/adreno-compiler-inputs.json`, i.e. the tree copy. Good: the
  tree is the execution side.
- But `scripts/unixnu/cli.py:168` (`cmd_build`) calls `prepare()` unconditionally, and
  `prepare` (`cli.py:101-108`) calls `tree.assemble(ctx, modules)` at line 107.
  `scripts/unixnu/tree.py:85-92` copies every file from `ctx.root/scripts` into
  `tree/scripts`, and `_copy_scripts` (`tree.py:30-43`) compares bytes per file and
  copies when they differ. `runtime.prepare` is only called *after* that
  (`cli.py:169-170`).

So the sequence in the `build kernel` step is: splice the tree JSON (line 628-640) →
`./unixnu build kernel` → `prepare()` → `tree.assemble()` → the modified
`tree/scripts/data/adreno-compiler-inputs.json` is replaced by the unmodified
`UniXNU/scripts/data/adreno-compiler-inputs.json` → `runtime.prepare()` →
`tree/scripts/build-boot-runtime.py` reads the pristine list, applies the 23 recorded
patches only, passes `validate_recorded_patches` (nothing unrecorded changed) and the
Mesa compile fails at `u_endian.h` with the same `#error` as in run 46272778565.
On the seed path, `build kernel` (line 646) and the later `build payload` (line 672)
are separate commands, so there are two clobbers.

The correct side is the tools checkout's source file, which is what the two splices
this comment claims to imitate actually do: the HID edit (`package.yml:484-511`) edits
`scripts/build-sheng-hid-input.py`, and the Adreno ABI edit (`package.yml:447-470`)
edits `scripts/build-turnip-darwin.py`; the subsequent `unixnu tree`/`build` copies
those edits into the tree, which is why they survive. Neither edits the tree.
Therefore:

- `package.yml:622` ("The same idiom already splices the HID recipe") is wrong as
  implemented — the HID idiom splices the source, not the tree.
- The `configuration` finding's rationale ("It is inserted into the tree, not into
  UniXNU/scripts, because the tree is assembled from copies and a later tree run would
  overwrite an earlier edit") is exactly inverted: the tree edit is what gets
  overwritten; a source edit is propagated by assembly.

Fix (one of): splice `UniXNU/scripts/data/adreno-compiler-inputs.json` in the
`build kernel` step (or earlier, beside the other two splices), letting assembly carry
it into the tree; or splice the tree *after* the assembly but *before*
`runtime.prepare` runs — which here means inside the same `./unixnu build kernel`
invocation, so the practical fix is the source file. Note the source edit is ephemeral
on the runner and does not change the tools repository.

### 3. [BLOCKING under the high-risk rule] The required kernel-only validation has not run

`AGENTS.md` lists `.github/workflows/**` as high-risk and requires such a change to be
validated on the kernel-only path (`payload=false`, ~20 min) before the full packaging
run. This diff changes `package.yml`, and the record says of the patch "No device
result, and this has not yet run on GitHub" — no `payload=false` dispatch exists.

The kernel-only path does not exercise the payload runtime at all (`cli.py:169` calls
`runtime.prepare` only when `payload` or `runtime` is among the steps), so it cannot
prove the Mesa fix; what it proves is that the workflow step itself does not break,
which is what the rule asks. It would also have caught finding 1 in minutes. The rule
does not name `patches/**` (it names "any kernel patch", and this is a Mesa patch), so
the workflow file is the trigger.

### 4. [BLOCKER for the record] The new findings describe a mechanism the code does not implement

Independently of findings 1-2, the record must be committed in the same batch as the
code and must describe what it does. The `configuration` finding asserts the append is
"inserted into the tree ... for this run only" and that the splice is effective; it is
not (finding 2), and the stated reason for choosing the tree is inverted. Its "the
list is tools-owned, hence the append" is also not an argument for the tree: the
tools-owned fact is precisely why the established idiom edits the tools checkout at run
time (the HID and Adreno precedents). The sentence "a patch outside the list is both
unapplied and fatal" is correct and verified (`build-boot-runtime.py:79-81`).

The `network` finding's causal chain is plausible but its evidence is unverified here
(finding 5).

### 5. [MAJOR] Evidence claims in the record that this review could not corroborate

- The run/artifact claims (run 46272778565 failed at `build kernel` at 11m44s; the
  artifact carried `tree/.cache/mesa-tu-ios-configure.log` and `-build.log`; the
  configure log names Apple clang 21.0.0 / Xcode 26.6 / iPhoneOS 26.5 and reports
  `endian.h` usable; the `ir3_lexer.c.o` compile line carries `-DHAVE_ENDIAN_H`) could
  not be checked from this environment: there is no GitHub access here and no
  downloaded log in the workspace (searched `*mesa-tu-ios*` and every `*.log` under the
  repository; absent). These are data claims, not code claims; if they stay in the
  record they should carry the log lines.
- The `PIPE_FORMAT_RG88_UNORM` cascade is not corroborated. What is verified: at
  `85fda3b` `src/util/u_endian.h` defines `UTIL_ARCH_LITTLE_ENDIAN`/`UTIL_ARCH_BIG_ENDIAN`
  in each platform branch and ends with:
  `#if !defined(UTIL_ARCH_LITTLE_ENDIAN) || !defined(UTIL_ARCH_BIG_ENDIAN) → #error`.
  What is *not* as described in the change's own account: there is no checked-in
  `src/util/format/u_format_gen.h` at that commit (the raw path is a 404;
  `src/util/format/meson.build` builds it as a `custom_target` whose output is
  `capture`d from `u_format_table.py --enums`). So "`u_format_gen.h`, which also
  contains the inline helper that references those aliases" is not a property of that
  file — the file is wholly generated. Whether `u_format_table.py` writes the
  byte-order aliases under `#if UTIL_ARCH_LITTLE_ENDIAN` was not read here.
- Whether the iPhoneOS 26.5 SDK's `endian.h` lacks both the `__BYTE_ORDER`/
  `__LITTLE_ENDIAN` pair and the `BYTE_ORDER`/`LITTLE_ENDIAN` pair (which is what makes
  the branch fall through to the `#error`) could not be checked: no SDK or Xcode in
  this environment. Note that if that SDK's `endian.h` defined the second pair, the
  `HAVE_ENDIAN_H` branch would have set `UTIL_ARCH_*` correctly and there would be no
  `#error`; the mechanism therefore depends on a fact the record should pin (the two
  macro names in the SDK's `endian.h`).

None of these makes the patch wrong; they are the difference between "consistent with
the logs" and "verified", and the record states them as verified.

### 6. [MINOR] The workflow's "mesa patch set" comment is now stale

`package.yml:196-201` says "this repository's `patches/mesa` holds two board patches"
and "the seventeen Mesa patches pinned by `scripts/data/adreno-compiler-inputs.json`".
The recorded list has **23** entries (verified in the tools checkout) and, with this
change, the board set is **three** files. The counts predate this diff, but the change
makes the "two" wrong; correct the comment when the file lands.

### 7. [MINOR] The patch's `index` lines are not reproducible here — regenerate if possible

`git hash-object` of the pristine files reconstructed for the apply test gives
`5c050a4...` (`u_endian.h`) and `e784ba3...` (`disk_cache.h`) against the patch's
pre-image `fd78642...`/`94681b7...`, and the patched results (`8c5bd6c...`,
`dd912607...`) do not match the patch's post-image `81b9c4e...`/`e315271...` either.
Both hunks still apply at their exact offsets with no offset warning, so the hunk
text matches the pinned source; the mismatch must be outside the hunks (license
header). The likely cause is my reconstruction: `gitlab.freedesktop.org`'s raw
endpoint is behind a bot challenge for direct downloads here, so the pristine files
were rebuilt from the fetched text, and byte-identity could not be established.
`git apply` ignores `index` lines (no `--index`/`--3way` here), and
`mesa_patch_identity` only uses `diff --git` paths, so this is cosmetic for the build —
but a patch regenerated with `git diff` inside the pinned checkout would let anyone
confirm the blob identity, which is worth doing since the record calls the two hunks
"taken from the pinned source".

### 8. [MINOR] "Applies exactly the list" is true only for a fresh checkout

`build-boot-runtime.py:78-80` applies the patch list only `if fresh` (the checkout did
not exist), while `validate_recorded_patches` runs unconditionally (line 81). If a run
reuses `.cache/mesa-work` that was fetched but not patched, validation passes with
nothing applied and the compile fails with the old signature. In CI the tree (and so
`.cache`) is fresh every job, so this is not a live risk; the record sentence should
say "on a fresh checkout", or the builder should make the apply idempotent
(`git apply --reverse --check` guard). Not introduced by this diff.

### 9. [NOTE] Verified about the patch and the splice

- The patch is 1342 bytes, LF only (0 CR bytes), no BOM, ends with a newline.
- In a scratch `git init` repository holding the pristine upstream `u_endian.h` and
  `disk_cache.h`, `git apply --check` and `git apply` both succeed with no offset, and
  the result is exactly the two claimed edits: `#ifdef HAVE_ENDIAN_H` →
  `#if defined(HAVE_ENDIAN_H) && !defined(__APPLE__)` with the four-line comment in
  `u_endian.h`, and the `_DARWIN_C_SOURCE` block before `#include <dlfcn.h>` in
  `disk_cache.h` (7 insertions / 6 insertions + 1 deletion, matching the patch).
- `git apply --reverse` restores the pristine file cleanly, which is what
  `mesa_patch_identity.validate_recorded_patches` does for the last-recorded patch
  (`mesa_patch_identity.py:29-33`), so the reconstruction step accepts it.
- Appending at the end cannot conflict: no recorded patch (all 23 in
  `UniXNU/patches/mesa`) and no other board patch (`patches/mesa/alioth-boundary-probe.patch`,
  `patches/mesa/takeover-source-baseline.patch`) names `src/util/u_endian.h` or
  `src/util/disk_cache.h`; only the new file does. Order is therefore irrelevant to
  this patch, but last is consistent with "after the recorded series".
- The splice is idempotent in isolation (`if patch not in data['patches']`), preserves
  JSON key order, and exits 1 with `missing board Mesa patch: <path>` when the file is
  absent; `json.dumps(..., indent=2)` re-indents three existing entries but does not
  change the parsed data.
- `mesa_patch_identity.py:14-17` computes the changed set as `git diff HEAD` plus
  untracked files, extracts recorded paths with `^diff --git a/(\S+) b/\1$` (our two
  header lines match), and fails with `Unrecorded Mesa source changes` for anything
  else. So appending the patch is necessary *if* the source is patched, and sufficient
  *provided the append is actually in the file the builder reads* — which is
  finding 2.
- The YAML still parses (PyYAML `safe_load`: one job, 22 steps; the `build kernel` step
  has no `env:`; `on:` loads as the YAML 1.1 boolean, unchanged by this diff).

### 10. [NOTE] If findings 1-2 are fixed: correctness and blast radius of the two hunks

- `u_endian.h`: verified that `#ifdef HAVE_ENDIAN_H` precedes `#elif defined(__APPLE__)`,
  so a defined `HAVE_ENDIAN_H` hides the Apple branch. The endian.h branch sets
  `UTIL_ARCH_*` only from `__BYTE_ORDER` + `__LITTLE_ENDIAN`/`__BIG_ENDIAN` or
  `BYTE_ORDER` + `LITTLE_ENDIAN`/`BIG_ENDIAN`; the `#error` guard follows both. The
  change only flips branch selection for `__APPLE__`; every non-Apple target takes the
  same branch it took before, and both Apple branches define the same `UTIL_ARCH_*`
  pair, so no consumer of `UTIL_ARCH_*` can see a different value. `machine/endian.h`
  is the Apple branch Mesa has always used. The one behaviour change for Apple is that
  `<endian.h>` is no longer included there; I found no Mesa dependency on that include
  in the file (it only provided the `__BYTE_ORDER` macros the Apple branch does not
  use). Blast radius is therefore Apple-only and file-local.
- `disk_cache.h`: `Dl_info`/`dladdr` are inside `#ifdef HAVE_DLADDR`, and `<dlfcn.h>` is
  included under `#ifdef HAVE_DLFCN_H` before any other system header *in that header*
  — but `__DARWIN_C_LEVEL` is fixed the first time `<sys/cdefs.h>` is reached in the
  translation unit. Defining `_DARWIN_C_SOURCE` inside `disk_cache.h` therefore only
  works for a TU whose first system header is this one's `<dlfcn.h>`; a TU that
  includes any SDK header before `disk_cache.h` and then instantiates the inline
  `disk_cache_get_function_identifier` still sees the ANSI-level `dlfcn.h` and the same
  error. Mesa's own `disk_cache.c` convention is to include its module header first
  (I did not open that file here), so the fix probably works for the failing TU — but
  the durable lever is a Mesa build argument (`-D_DARWIN_C_SOURCE`), which is
  tools-owned and out of this repository's scope. If the next run still reports
  `Dl_info`/`dladdr` in another object, this is the reason; the log line to read is the
  compile line of that object.
- Beyond the payload build: the kernel-only path never runs `build-boot-runtime.py`
  (`cli.py:169`), so the Mesa patch cannot affect it; other boards are unaffected (the
  change lives in this board's repository, the JSON is not committed, and the patch is
  board-owned); the board's other Mesa patches are consumed by the tools-side
  `build-turnip-darwin.py` options `--patch-list`/`--extra-patch`
  (`build-turnip-darwin.py:21-22,35-40`), which run the same identity check — a Mesa
  source patched with the new file will be rejected by those diagnostic flows unless
  their device-owned list also names it. No such list is tracked in this repository,
  so a reviewer cannot confirm it was updated; the diff does not update anything of the
  sort.

### 11. [NOTE] Reversibility

The change is one new untracked patch file, one workflow block and three record
strings; removing them returns the tree to `6e6b72d`. Nothing is written outside the
repository: the tree edit lives under `out/`, which the next `unixnu build` (or a
runner teardown) discards. `.gitattributes` (`*.patch text eol=lf`) is untracked and
must stay so — `git add -A` would sweep it in and would then apply `eol=lf` to every
tracked `*.patch`, including `patches/xnu/*`.

### 12. [NOTE] Smuggling

None found. The working-tree diff contains exactly the three described parts plus the
untracked `.gitattributes`; `git diff --check` is clean; no debug code, no leftover
print, no unrelated file. The author's local leftovers (`.cache/add-record-findings.py`,
`.cache/fix-line457.py`, `.cache/wsl-build/`) are ignored by `.gitignore:6`
(`/.cache/`) and are outside the diff. Do not add them, and do not add
`.gitattributes`.

## Skipped / claimed as skipped (optional)

`findings` in `porting.toml` carry the run identifiers (46272778565, 46247122544,
43529232103) and the log contents; without GitHub access this review could not open
them. If the batch is re-reviewed, the cheapest corroboration is to attach the two
Mesa log lines (`HAVE_ENDIAN_H` compile line, the `#error` text, and the
`PIPE_FORMAT_RG88_UNORM` error) to the review or the evidence directory rather than
paraphrasing them.

## What was not verified

- The GitHub run and artifact contents cited by the `network` finding (no GitHub
  access, no downloaded log in the workspace).
- The iPhoneOS 26.5 SDK's `endian.h` and `dlfcn.h` (no SDK here); `disk_cache.c`'s
  include order.
- `u_format_table.py --enums` alias emission (not read); the `u_format_gen.h`
  description in the change's account is wrong regardless (generated file).
- Byte identity of the pristine Mesa files: the two hunks apply cleanly and at exact
  offsets, but the reconstructed blobs' hashes do not match the patch's `index` lines
  (finding 7).

## Final message from the reviewer

Verdict: **CHANGES REQUESTED**. Blocking: findings 1-4. The Mesa patch is fit to
keep; the workflow must define its tree path, splice the tools checkout's JSON (the
same side the HID and Adreno edits use), and the record must describe that, after a
kernel-only dispatch proves the step runs.

## Addendum — re-review after CHANGES REQUESTED

Date: 2026-11-29
Scope: only the four blocking findings of the first review. Everything approved there
(the patch text and its application test, the tools-side mechanisms, the checkers) was
not re-reviewed; the new patch file, the `porting.toml` areas and the YAML as a whole
are unchanged apart from the delta described below.

### Verdict

**CHANGES REQUESTED** — one remaining defect. Findings 1, 2 (substance), 3
(acknowledged as owed, not satisfied) and 4 (record text) are addressed; the new guard
line introduced with finding 2's fix tests a path that does not exist in CI, so the
step still aborts before the build.

### A1. [BLOCKER] `test -f "$patch"` checks the tools checkout, which never receives the board patch

Current lines: `package.yml:632-633`

```sh
patch=patches/mesa/darwin-sdk-endian-and-dladdr.patch
test -f "$patch" || { echo "::error::missing board Mesa patch: $patch"; exit 1; }
```

The step is `working-directory: UniXNU` (line 615). The two checkouts are
`actions/checkout path: device` (line 88) and `path: UniXNU` pinned to
`FFT-infra/UniXNU@e0ee2ad9` (lines 104-106), so from this shell `patches/mesa/…` is
`UniXNU/patches/mesa/…` — the **tools** repository's patch directory. Verified in the
pinned tools checkout: it holds exactly the 23 recorded patches and no
`darwin-sdk-endian-and-dladdr.patch` (`Test-Path` false; 23 files). Nothing copies the
board patch there: the union step copies `UniXNU/patches/mesa` **and**
`device/patches/mesa` into `$GITHUB_WORKSPACE/runtime/patches-mesa`
(lines 213-216), and that union is only handed to `unixnu` as
`--local-module "patch:mesa=$UNIXNU_PATCH_MESA"` (line 618), which re-links
`tree/patches/mesa`; the tools checkout is never modified to hold it. The only mention
of the file name in the whole workflow is line 632 (`grep darwin-sdk`).

Consequence: in CI the guard fires on every dispatch, `payload=true` and `false` alike,
with `::error::missing board Mesa patch: patches/mesa/darwin-sdk-endian-and-dladdr.patch`
and exit 1 — before the heredoc, before `./unixnu build kernel`, before the kernel-only
validation can even run. The code that matters (finding 2's substance) is now right;
this one line still prevents it from ever executing.

Exact fix — keep the JSON value as it is (it must stay tree-relative; see A2) and give
the guard its own path:

```sh
patch=patches/mesa/darwin-sdk-endian-and-dladdr.patch
test -f "../device/$patch" || { echo "::error::missing board Mesa patch: ../device/$patch"; exit 1; }
```

or, equivalently, guard on the union that the builder actually resolves through:
`test -f "$UNIXNU_PATCH_MESA/${patch##*/}"`. Either way the append must keep `patch`,
not the guard path.

### A2. Finding 1 (undefined `$out`) — fixed, verified

The `tree=$(ls -d "$out"/…)` line is gone. Parsed the current workflow with PyYAML:
the `build kernel` step's keys are `name`, `working-directory`, `run`; its `run` text
contains neither `"$out"` nor `GITHUB_WORKSPACE`; `working-directory` is `UniXNU`; the
only absolute-path lookups left in this step are none. The step can no longer die on an
unbound variable.

### A3. Finding 2 (edit the tools checkout, not the tree) — substance fixed, verified

`path = pathlib.Path('scripts/data/adreno-compiler-inputs.json')` with `cwd=UniXNU` is
the tools checkout's source file; `ctx.root` is that checkout and `cli.py:168` →
`prepare()` → `cli.py:107` `tree.assemble()` → `tree.py:85-92` `_copy_scripts` copies
it into `tree/scripts`, with `_copy_scripts` (`tree.py:40-43`) copying whenever the
bytes differ. `runtime.prepare` runs after that (`cli.py:169-170`) and invokes
`ctx.tree / 'scripts/build-boot-runtime.py'` with `cwd=tree` (`runtime.py:101`,
`board.toml:1078`), so `ROOT` is the tree (`build-boot-runtime.py:22,75`) and the
appended list is read by the builder. The appended value stays
`patches/mesa/darwin-sdk-endian-and-dladdr.patch`, which is what `ROOT / patch` needs
(`build-boot-runtime.py:79-80`), and `tree/patches/mesa` is the union symlink that
contains the device patch (`package.yml:213-216,618`). The comment at
`package.yml:619-627` now states the correct mechanism, and its "same idiom" sentence
names the HID and Adreno splices, both of which do edit the tools checkout
(`package.yml:447-470`, `484-511`). So the edit now lands where `_copy_scripts` will
carry it into the tree. The heredoc itself is correct: `python3 - "$patch"` with
`sys.argv[1]` as the path, guarded by `if patch not in data['patches']`, so a second
run in the same checkout is a no-op.

Remaining defect: A1, the guard path. Fix A1 and this finding is fully satisfied.

### A4. Finding 3 (kernel-only validation) — acknowledged as owed, not satisfied

The addendum records this as not satisfied: no `payload=false` dispatch exists yet and
the author states the dispatch will follow this verdict. This review does not treat the
change as validated by the rule; the `payload=false` run has to pass before the full
packaging run, as `AGENTS.md` requires for `.github/workflows/**`. Note that the run
will stop on A1 in minutes until A1 is fixed, which is itself useful evidence that the
dispatch is being exercised end to end.

### A5. Finding 4 (record) — rewritten correctly, checker passes; one grammar nit and one sentence that only becomes literally true after A1

Re-read both rewritten strings against the code:

- `configuration` finding: "appends one path to the tools checkouts
  scripts/data/adreno-compiler-inputs.json before it runs" — the path is the tools
  checkout's source file (A3), and the append happens before `./unixnu build kernel`
  (lines 634-643 before 648-656). "The edit goes to the tools checkout rather than to
  the assembled tree because cli.py calls tree.assemble() before runtime.prepare():
  tree.assemble copies scripts/ from the tools checkout into the tree with
  _copy_scripts, which overwrites a differing file, so an edit made in the tree is
  replaced before the payload builder reads it" — matches `cli.py:107,168-170`,
  `tree.py:40-43,85-92` exactly. "The append is idempotent" — matches
  `package.yml:639-641`. "the step refuses to run when the patch file is absent" is the
  intent; it becomes literally true only once A1 is fixed, because today the step
  refuses even when the file is present.
- `packaging` finding: "the list itself lives in the tools checkout, so
  .github/workflows/package.yml appends the path to the tools checkouts copy, which
  tree.assemble then carries into the tree, the same way it splices the HID recipe" —
  matches the code and the HID precedent. The rest of that finding (the two hunks, the
  23-entry series, `mesa_patch_identity` accepting a change the list names) is
  unchanged and was verified in the first review.
- Grammar nit (non-blocking): "the tools checkouts scripts/…" and "the tools checkouts
  copy" want the possessive "checkout's" in both strings.
- Checker: re-ran
  `PYTHONUTF8=1 python "//wsl.localhost/Ubuntu-24.04/root/k40-build/UniXNU/scripts/porting-record.py" check --device "C:/Users/BangBang/Documents/DSHZone/UniXNU-alioth-K40" --base origin/codex/k40-wifi-status`
  → `alioth: 15 structured areas checked`, exit 0. The three findings still sit in
  `configuration` (`.github/**`), `network` (`.github/workflows/package.yml`) and
  `packaging` (`patches/**`).

### A6. The union-step comment fix — verified

`package.yml:195-204` now says "this repository's patches/mesa holds the board patches"
and "the 23 Mesa patches pinned by scripts/data/adreno-compiler-inputs.json", plus "The
build kernel step appends the board patch it needs to the payload's recorded list."
Both counts are right: the recorded list has 23 entries, and this repository's
`patches/mesa` now holds three files. The shadowing statement it is attached to is
unchanged and still true (the union step exists precisely because the module is
shadowed by the device directory).

### A7. What is still open but not blocking

The first review's non-blocking items stand as recorded and are not disputed: the
patch's `index` lines could not be reproduced here (finding 7), the `u_format_gen.h`
wording is not how that file exists at the pin (finding 5), the SDK header contents and
the `_DARWIN_C_SOURCE` order dependence were not verified (findings 5 and 10). They do
not change the verdict.

### Addendum final message

**CHANGES REQUESTED.** One defect: `package.yml:633` guards on
`patches/mesa/darwin-sdk-endian-and-dladdr.patch` relative to `UniXNU`, but that file
exists only in `device/patches/mesa` (and in the union directory), so the step aborts
before the build. Fix the guard path (A1) and everything else in this delta is
correct: the tree-side mistake is gone, the edit lands where `_copy_scripts` carries
it, and the record now matches the code.

## Addendum 2 — re-review after A1

Date: 2026-11-29
Scope: only A1 and the two possessive nits. Nothing else was re-reviewed.

### Verdict

**APPROVED** — A1 is fixed and no new defect was introduced. The standing kernel-only
validation is still owed (A10); it is a precondition for the full packaging run, not a
defect in this diff.

### A8. A1 fixed — verified

Current `package.yml:632-638`:

```sh
patch=patches/mesa/darwin-sdk-endian-and-dladdr.patch
# The value stays tree-relative, because build-boot-runtime.py joins it to ROOT. The guard
# has to test the device repository's copy: this step runs in the tools checkout, which
# holds the 23 recorded patches and never this one. The union module is what puts it in
# tree/patches/mesa, so check the file the union step copied from.
test -f "../device/$patch" || { echo "::error::missing board Mesa patch: $patch"; exit 1; }
```

- (a) The path is right. The step's `working-directory` is `UniXNU` (line 615); the
  device repository is checked out at `path: device` (line 88) and the tools checkout at
  `path: UniXNU` (lines 104-106), so `../device/$patch` is
  `$GITHUB_WORKSPACE/device/patches/mesa/darwin-sdk-endian-and-dladdr.patch`. That file
  exists in this workspace's device checkout (`patches/mesa/darwin-sdk-endian-and-dladdr.patch`,
  1342 bytes, sha256 `E70647FE…`). The guard passes when the file is there and fires only
  when it is absent, which is what the message claims. The four-line comment above it is
  accurate: the value is tree-relative for `ROOT / patch` (`build-boot-runtime.py:79-80`),
  the step runs in the tools checkout, and the union module (`package.yml:213-216,618`)
  is what puts the file in `tree/patches/mesa`.
- (b) `patch` is unchanged (`patches/mesa/darwin-sdk-endian-and-dladdr.patch`) and still
  tree-relative for the JSON append; the heredoc appends `sys.argv[1]`, so no guard path
  leaks into the recorded list.
- (c) Both rewritten record strings now carry the possessive — `porting.toml:33`
  ("the tools checkout's scripts/data/…") and `porting.toml:550` ("the tools checkout's
  copy") — and the checker still passes: `alioth: 15 structured areas checked`, exit 0.
- (d) Nothing else moved. `git diff --stat` is the same two files; the `package.yml`
  diff is still the two hunks from addendum 1 (the union-step comment and the build
  kernel block, now 42 changed lines) and the `porting.toml` diff is still the same three
  added findings. The patch file is byte-identical (35 lines, 1342 bytes, sha256
  `E70647FE…`) and still applies cleanly with `git apply --check` to the pristine
  scratch tree. Re-parsed the YAML: the step has no `$out`, no `GITHUB_WORKSPACE`, and
  the guard line is exactly as above.

### A9. Non-blocking polish

The guard's error message prints `$patch` (the tree-relative value) while the path it
actually tested is `../device/$patch`; using the tested path in the message would save a
reader a minute. Not a defect.

### A10. Kernel-only validation remains owed

No `payload=false` dispatch has run yet; the author states it is dispatched after this
verdict. Per `AGENTS.md`, that run has to pass before the full packaging run, and it is
the acceptance test for this workflow change — if it fails, the review reopens (this
page is the place). The approval above is of the reviewed diff, not a substitute for
that run.

### A11. Commit staging

`patches/mesa/darwin-sdk-endian-and-dladdr.patch` is still untracked, and the workflow
now requires it in the device checkout; a `git commit -am` would ship the workflow
without the file and the guard would then fire in CI. The commit must explicitly add
the patch file (and this review page); `.gitattributes` stays untracked.

### Addendum 2 final message

**APPROVED.** The guard now tests `../device/$patch`, which is the device checkout's
real path, while the JSON value stays tree-relative; both record strings are possessive
and the checker passes; nothing else in the delta moved. The `payload=false` dispatch
remains the required validation before `payload=true`.
