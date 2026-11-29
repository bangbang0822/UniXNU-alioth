# Review — build-logs hidden-file upload and the macos-15 runner measurement

Date: 2026-11-29
Branch: `codex/k40-wifi-status`
Base: `ce1333e10accafc5e8c271cbbd019b4c287b6bac` (`docs(wifi): correct the deleted fallback's header count`)
Change under review: uncommitted working-tree edits to `.github/workflows/package.yml` and `porting.toml`
Reviewer: independent reviewer agent, no context from the author's session

## Verdict

**APPROVED** — no blocking findings. The workflow change is a single, valid artifact
input in a failure-only step, the record updates both areas that claim the path, and
the record checker passes. The findings below are precision and
corroboration limits that should be folded into the record or the next dispatch;
none of them makes the change wrong or unsafe to commit.

## What was reviewed

```
git status --short --branch
## codex/k40-wifi-status...origin/codex/k40-wifi-status
 M .github/workflows/package.yml
 M porting.toml
?? .gitattributes

git diff --stat
 .github/workflows/package.yml | 18 ++++++++++++++++--
 porting.toml                  |  8 ++++++--
```

The diff is exactly the three described parts: the runner-input comment rewrite
(workflow 27-39), six added comment lines plus `include-hidden-files: true` in the
`build logs` step (workflow 658-680), and in `porting.toml` two `configuration`
findings (`porting.toml:36-37`), two `network` findings (`porting.toml:474-475`), a
rewritten `network.next_action`, and one new `network` evidence entry of kind `host`
for run 46247122544. `git diff --check` is clean.

## Findings

### 1. `include-hidden-files` is a real, correctly placed `upload-artifact@v4` input — verified

`actions/upload-artifact` declares `include-hidden-files` in its v4 metadata
(`action.yml` on the `v4` branch, default `'false'`), and the v4.4.0 release notes say
hidden files are no longer included by default and `include-hidden-files` is the
opt-in. The workflow uses the floating `@v4` tag (v4 branch is currently v4.6.2), so
the input is honored; nothing here depends on a pinned action commit. The input is a
string in the action metadata and the workflow supplies YAML `true`, which GitHub
coerces to `"true"` for `with:` inputs. Placement beside `name`, `retention-days` and
`if-no-files-found` is correct; `path` still carries the same three globs.

The file parses: PyYAML loads `.github/workflows/package.yml` with 22 job steps, the
`build logs` step's `with` mapping is `{name, retention-days, if-no-files-found,
include-hidden-files, path}` with `include-hidden-files is True`, and the `images`
step's `with` mapping is unchanged (no `include-hidden-files`). The `on:` key still
loads as the YAML 1.1 boolean (normal for `safe_load`); it is not a change in this
diff.

### 2. The dot-directory mechanism is real in the pinned tools checkout — verified

`scripts/build-turnip-darwin.py` at the pinned tools checkout
(`FFT-infra/UniXNU` `e0ee2ad9a2654309480c8b0cc725d0dc09186cd4`, which exists and is
dated 2026-11-13) has `ROOT = Path(__file__).resolve().parents[1]`,
`LOGS = ROOT / '.cache'` (line 27), writes `mesa-tu-<target>-configure.log` (line 111)
and `mesa-tu-<target>-build.log` (line 120), and on a Ninja failure exits with
`Build failed; see <build log path>` (line 124). Recipes run with the assembled tree
as `ROOT` — the kernel and ath11k per-object logs in a real artifact are under
`tree/build/...`, which only happens with `ROOT = tree` — so the two Mesa logs are at
`UniXNU/out/alioth/*/*/tree/.cache/`, exactly the second glob, under a dot-prefixed
segment. The workflow comment and the two `configuration` findings describe this
correctly, including the `Build failed; see <path>` reader experience.

The exclusion itself is documented behavior (`upload-artifact` v4.4+), and the
mechanism is consistent with the only artifact I could inspect: the local copy of run
46213931884's `build-logs-17` has 1,136 entries and **zero** path segments beginning
with a dot, even though its globs are identical.

### 3. The 1,144-file inventory and the absence of `mesa-tu-ios-*` in run 46247122544's artifact cannot be re-checked at review time — non-blocking

The specific claim that artifact `build-logs-17` of run 46247122544 contained 1,144
files and no `mesa-tu-ios-*` log is not corroborated from anything I can reach:

- artifact downloads require GitHub authentication (`GET .../artifacts/15305391297/zip`
  returned 401 anonymously), and the run's job log is likewise auth-gated (403);
- the only downloaded artifact on this machine is run 46213931884's
  `build-logs-17` (byte-identical to the API's 2,527,911-byte artifact), and that run
  failed before `build kernel`, so it never produced a Mesa log and cannot prove the
  exclusion either.

What the API does verify for run 46247122544: run #76, `ce1333e`, `macos-26`,
`workflow_dispatch`, conclusion `failure`, 26m45s; `bootstrap kernel and prelinked
candidate` success 09:31:03→09:37:37; `display ABI provenance marker` success at
09:37:37; `build kernel` failure 09:37:37→09:49:21; `build firmware`, `build payload`
and `bootimg` skipped; `build logs` and `images` ran; artifacts `build-logs-17`
(3,323,716 bytes) and `images-17` (9,850,402 bytes) exist. The record's
`porting.toml:475` account matches all of that except the timestamp in finding 4.

The record text itself does not state the 1,144 count, and its weaker claim — the
artifact carried the XNU and ath11k per-object logs but never the Mesa pair — is
consistent with the code and documented behavior. The evidence entry names the
artifact it read, which is the right practice; treat the count as author-side
measurement rather than a re-verifiable record number.

### 4. "failed in build kernel at 09:49:39" is the job's completion time, not the step's — non-blocking

`porting.toml:475` says the run "passed bootstrap kernel (09:31:03), the display ABI
marker (09:37:37) and then failed in build kernel at 09:49:39". The `build kernel`
step actually ended at 09:49:21Z; 09:49:39Z is when the job (post-steps and
`Complete job`) finished, and it is also the run's `updated_at`. Suggest "failed in
`build kernel`, which ended 09:49:21, and the job closed at 09:49:39" — the same
evidence entry's "failed at 12 minutes" is correct (11m44s).

### 5. Artifact-internal numbers and compiler text are traceable to a 2-day artifact but not independently corroborable — non-blocking

These claims live only in the run's uploaded log/artifact: the `data.dbr` values
(`packed`, `first_install`, `preserve_for_future_builds`, `gib 224`,
`container_bytes 240518168576`, `encoded_sha256 da741aff…0191`), the Turnip compiler
diagnostics (`UTIL_ARCH_LITTLE_ENDIAN … unset` at `src/util/u_endian.h:98`,
`PIPE_FORMAT_RG88_UNORM`/`PIPE_FORMAT_GR88_UNORM`, `Dl_info`/`dladdr`), the object
path `src/freedreno/ir3/libfreedreno_ir3.a.p/meson-generated_.._ir3_lexer.c.o`, and
`device/boot.img` at 191,293,440 bytes for run 43529232103. Nothing contradicts them;
`224 × 2^30 = 240,518,168,576` checks out, Mesa
`85fda3b36405bcaea8bffc64aa4f2651dc90770d` matches `scripts/data/adreno-compiler-inputs.json`
in the pinned tools checkout, `meson==1.9.1` is pinned in
`scripts/requirements-adreno-compiler.txt`, and `bison (GNU Bison) 3.8.2` is printed in
a 2026-11-29 `macos-26` job log. Run 43529232103 has no artifacts left (expired), so
191,293,440 is corroborated only by the pre-existing committed workflow comment from
`200e223` ("2026-11-14's 191,293,440-byte image"), which is the same figure.

### 6. The 43529232103 date is UTC while the repository's own statements use the local date — non-blocking

The run was created 2026-11-13T23:43Z, but commit `a11c098` is
`2026-11-14 07:43:09 +0800` and the pre-existing workflow comment calls it
"2026-11-14's … image". The new finding and evidence (`porting.toml:37`, `:474`) say
2026-11-13. Either state the timezone or use the repository-consistent local date, so
the same run is not dated two ways in one repository.

### 7. The image run's tools revision is left unnamed, and it was not the pinned commit — non-blocking observation

Run 43529232103 ran on device commit `a11c098`, whose workflow has no `ref:` for the
`FFT-infra/UniXNU` checkout, so it floated main. Per the GitHub API, that repository's
main tip at 2026-11-13T23:43Z was `418d7cea94bc7ee282e06f888545631ebd68aaab`, not
`e0ee2ad9` (the pin added later by `200e223`). The two commits agree on the Mesa pin
(85fda3b), so the compiler identity is materially the same, but the new record now
treats this run as the reference image and does not name the tools revision. Naming
it (and noting it was unpinned) would remove the ambiguity and would also make
finding 8 stronger.

### 8. "this is runner-software drift" is stated as a fact but is an inference — non-blocking

`porting.toml:475` concludes "Mesa is pinned at 85fda3b… and meson and bison match the
run that built a boot image, so this is runner-software drift rather than a change in
this board's inputs", while the same finding says the full configure and build logs
were not in the artifact. The comparison is supported: Mesa 85fda3b is the pin at both
runs (I checked `418d7cea`'s and `e0ee2ad9`'s `adreno-compiler-inputs.json`), meson is
pinned at 1.9.1, bison is the brew-supplied binary measured at 3.8.2, and no
`.cache`/`build/mesa-tu-ios` path is restored by `actions/cache` in this workflow. But
"runner software" is a class, not a measurement; the record should read "consistent
with runner-image drift (configure log pending)" until the logs the step now uploads
confirm the mechanism. The rewritten `next_action` already says to start from those
logs, so the fix is a wording change only.

### 9. "Nothing else in the artifact set changes" is an absolute the change cannot establish — non-blocking

`include-hidden-files: true` applies to the whole step, not just the `.cache` glob.
With hidden matching enabled, `*` and `**` in the other two patterns can also match
dot-prefixed segments. Against a real assembled tree (the local WSL tree at
`out/alioth/ipados-17.7.11-21H461/{alioth,alioth_bootstrap}`): `logs/` holds 29 and 30
`*.log` files with no dot-prefixed entries; `tree/build` holds 1,116 and 1,113
`*.log` files with **zero** paths containing a hidden segment; `tree/.cache` exists
but the only `*.log` it can gain from this workflow is the Mesa pair, because
`build-turnip-darwin.py` is the only `.cache/*.log` producer the workflow invokes
(`build-air-nir-host.py` writes `.cache/air-nir-build.log` but `package.yml` never
calls it, and the glob is non-recursive so `.cache/mesa-work`, `.cache/xnu-work`,
`.cache/firmware` etc. are not matched). So the practical delta is the Mesa pair — but
the sentence should say that rather than "nothing else changes", because the second
and third globs can now reach hidden paths if a future recipe creates one.

### 10. Blast radius, size and secret exposure are bounded — no action required, one sentence worth adding

Only the `build logs` invocation changed: `images` is untouched, `porting-record.yml`
has no artifact upload, and no other board or profile consumes this repository's
workflow. Size: the artifact is 3.3 MB on the failing run; the Mesa pair is text
(configure log ~100 KB, Ninja log with the failing translation units; the largest log
in the artifact series is the 41.8 MB `kernel-bootstrap.log` that is already
uploaded), well inside the existing 2-day-retention artifact set and far below the
89 MB `images-17` of a successful run. Secret exposure: the step environment carries
`GITHUB_TOKEN` and `UNNU_UNIQUE_CHIP_ID`, but `meson`/`ninja` write compiler output
and command lines, not the environment, so the added files contain SDK, workspace and
include paths only. `upload-artifact`'s own documentation warns that hidden content
must be validated before enabling this, and that is the one residual obligation: the
next failing payload run should be checked once to confirm only the Mesa pair appears.
Anonymous download is refused (verified 401), but the repository is public, so any
signed-in user can fetch the artifact — the device-bound `images` artifact already has
that exposure, so this change does not widen it.

### 11. Hidden prerequisites: none on the author's machine; the record uses transient measurements — non-blocking

The workflow change is declarative and reproducible from the repository, the pinned
tools checkout and the run's own logs; nothing depends on a local cache or a file that
only the author has. The record's measurements do depend on run artifacts that expire
in two days (the 46247122544 evidence entry names `build-logs-17`, which is correct);
43529232103's numbers now rest only on a committed comment because its artifacts have
expired.

### 12. Record coverage: both claiming areas updated, checker passes

`.github/**` is claimed by `configuration` (`porting.toml:13`) and
`.github/workflows/package.yml` is also named by `network` (`porting.toml:441`). Both
areas are updated in this same working-tree change: two new `configuration` findings,
two new `network` findings, a rewritten `network.next_action` and a new `network`
`host` evidence entry. The machine check passes:

```
PYTHONUTF8=1 python "//wsl.localhost/Ubuntu-24.04/root/k40-build/UniXNU/scripts/porting-record.py" \
  check --device "C:/Users/BangBang/Documents/DSHZone/UniXNU-alioth-K40" \
  --base origin/codex/k40-wifi-status
alioth: 15 structured areas checked
[exit=0]
```

`porting.toml` also parses with `tomllib`: 15 areas, 44 `configuration` findings, 22
`network` findings, 8 `network` evidence entries. One pre-existing sentence becomes
accurate because of this change: the earlier `configuration` finding
(`porting.toml:55`) says "a build logs artifact now uploads the producer logs on
failure"; it now does, so the old text and the new finding do not contradict.

### 13. Rules: the kernel-only rule applies to this path, but that run cannot exercise the change

`AGENTS.md` lists `.github/workflows/**` as high-risk and requires validation on the
kernel-only path (`payload=false`, about twenty minutes) before the full packaging
run, so the rule applies to this diff. It cannot, however, test this step: `build logs`
runs only under `if: failure()`, and a `payload=false` run builds no Mesa payload, so
a green kernel-only run never enters the step and a red one enters it without any
`tree/.cache/mesa-*.log` to upload. Such a dispatch can only prove that GitHub accepts
the workflow and the new input — which the YAML parse and the action metadata already
show. The real test is the next `payload=true` failure (or a deliberately failing
dispatch) whose `build-logs-17` should then contain the Mesa pair. A green
kernel-only run must not be recorded as validation of this change.

### 14. Reversibility: clean rollback point

The rollback point is `ce1333e10accafc5e8c271cbbd019b4c287b6bac` (HEAD, in sync with
`origin/codex/k40-wifi-status`), where both files are unmodified. Before commit,
`git checkout -- .github/workflows/package.yml porting.toml` restores them; after
commit, `git revert <commit>` is enough. The change introduces no generated files,
caches, secrets or state on the runner.

### 15. Smuggling: none detected

The diff contains only the three described parts. There is no debugging output, no
formatting churn, no unrelated edit and no overwritten work by someone else in either
file. `.gitattributes` (20 bytes, `*.patch text eol=lf`) is pre-existing and
untracked, dated 2026-11-26, is not in the diff, and must not be staged.

## What I could not verify

- The exact contents of `build-logs-17` for run 46247122544 (1,144 files, absence of
  `mesa-tu-ios-*`): artifact and job-log downloads are authentication-gated; the only
  local artifact is run 46213931884's, which cannot exercise the Mesa path.
- The compiler diagnostics quoted for run 46247122544 and the error text and
  `component-ArmDTPlatform` attribution for run 46250325675: log-only; the step
  names, labels, conclusions and timings are verified from the API, and
  `build-arm-driver.py` at the pinned checkout does pass `-Wno-unnecessary-virtual-specifier`
  unconditionally in a `-Werror` command (lines 85-87), which is the shape that makes
  an unknown warning option fatal. Run 46250325675 is verified as `macos-15`, run #77,
  `ce1333e`, failing in `bootstrap kernel and prelinked candidate`
  (10:09:42→10:13:26) with every later step skipped.
- The runner image strings `macos-26-arm64/20261102.0473` and
  `macos-26-arm64/20261123.0526`: the second is confirmed from a 2026-11-29
  `macos-26` job log (`Image Release: …/tag/macos-26-arm64%2F20261123.0526`), which
  makes it the image of that day; the first is only in expired logs. The format and
  the drift claim stand, the exact stamp for the earlier run does not.
- Whether `-Wunnecessary-virtual-specifier` was introduced in clang 17 (the record's
  parenthetical): I could not reach a source to confirm the version, and the
  conclusion does not depend on it — Apple clang on the `macos-15` image is older than
  the option either way.

No blocking finding. The change may be committed with the findings above carried
forward; findings 4, 6, 7, 8 and 9 are record wording corrections that can ride in the
same commit or a follow-up, and finding 13 is the dispatch plan to note in the commit
message.

## Addendum — verification of the wording-only follow-up

Scope: only the delta applied after the review above. `.github/workflows/package.yml`
is byte-identical to the reviewed hunks (both hunks, both line counts, and
`git diff --numstat` is unchanged at 16/2; `porting.toml` is unchanged at 6/2). Both
files are LF-only with no BOM, `git diff --check` is clean, and the record checker still
passes: `alioth: 15 structured areas checked`, exit 0; `porting.toml` parses with 15
areas, 44 `configuration` findings, 22 `network` findings and 8 `network` evidence
entries — the same counts as at review time. The five edits are present at
`porting.toml:36`, `:37`, `:474` and `:475`; `next_action` (`porting.toml:488`) and
the evidence list are otherwise unchanged.

Each edit against the facts:

- **F4 — `porting.toml:475`.** "failed in build kernel, which ended 09:49:21 (the job
  closed at 09:49:39)". The API shows `build kernel` 09:37:37→09:49:21 and the job
  completing at 09:49:39. Correct.
- **F6 — `porting.toml:37`, `:474`.** Run 43529232103 now reads
  "2026-11-14 07:43 +0800" (the configuration finding keeps "2026-11-13T23:43Z"). The
  run was created 2026-11-13T23:43:32Z, commit `a11c098` is
  `2026-11-14 07:43:09 +0800`, and the repository's existing workflow comment uses
  2026-11-14. No occurrence of the old date for that run remains; both areas agree.
  Correct.
- **F7 — `porting.toml:474`.** "the checkout floated FFT-infra/UniXNU main, whose tip
  at 2026-11-13T23:43Z was `418d7cea94bc7ee282e06f888545631ebd68aaab`, and that commit
  names the same Mesa pin 85fda3b as the pin this repository now uses." The sha is
  byte-identical to the API's default-branch tip at 2026-11-13T23:43:00Z, and that
  commit's `scripts/data/adreno-compiler-inputs.json` carries
  `"commit": "85fda3b36405bcaea8bffc64aa4f2651dc90770d"`. The pin commit `200e223` is
  dated 2026-11-18, so "predates the tools pin" holds. Correct.
- **F8 — `porting.toml:475`.** The conclusion now reads "which is consistent with
  runner-image drift … and the next payload=true failure is the measurement that
  confirms or rules it out", with the missing-log sentence kept. The claim is now
  labelled as the inference it is. Correct.
- **F9 — `porting.toml:36`.** The whole-step effect is stated, the other two patterns
  are no longer implied to be unaffected, and the delta is scoped to the Mesa pair for
  the right reasons (only `.cache` log producer this workflow invokes; non-recursive
  `.cache` glob; `logs/` and `tree/build` hold 29/30 and 1,116/1,113 `*.log` files with
  zero hidden path segments in a real assembled tree). One wording defect remains:
  "those patterns" has "the other two patterns" as its nearest antecedent, while the
  Mesa pair is matched by the third (`.cache`) pattern. Read literally the clause
  misattributes the pair; read with its reason clause it says the right thing. This is
  an antecedent slip over a correct conclusion, not a false claim about the artifact,
  so it does not block; the two words should be replaced when the file is next touched:
  "… so the other two patterns can reach dot-prefixed segments as well; against a real
  assembled tree the only hidden *.log **any of the three patterns** adds is the Mesa
  pair, because …".

**Verdict: APPROVED retained.** No edit misstates a verified fact: F4, F6, F7 and F8
are exact against the run API and the pinned tools checkout, and F9's only issue is a
loose demonstrative over a correct conclusion. Nothing in the delta blocks the commit.
The original review's limits still stand: the 1,144-file inventory and the compiler
diagnostics of run 46247122544 remain author-measured artifact content that is not
re-derivable from public metadata (findings 3 and 5, and "What I could not verify"),
and none of the edited sentences depends on them for a claim that would otherwise be
unsupported.
