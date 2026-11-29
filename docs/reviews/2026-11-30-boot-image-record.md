# Review - the first boot image carrying the ath11k stack

Date: 2026-11-30
Branch: `codex/k40-wifi-status`
Base: `6984c2d06bd225f40861d517b4d0ef33bd20da97` (`build(payload): carry the board Mesa SDK fix into the payload`)
Change under review: the uncommitted working-tree edit to `porting.toml` (one new
`network` finding and one appended `network` evidence entry of kind `host`)
Reviewer: independent reviewer agent, no context from the author's session

## Verdict

**APPROVED** - no blocking findings.

The four artifact hashes and sizes in the record were recomputed from the extracted
`images-17` artifact and every one matches byte for byte. The run shape matches the
public API step by step, the skipped `build payload` step is the documented shape of
the `--init-data` path in `.github/workflows/package.yml`, `images-17` is the only
artifact, the area stays `planned`, the record checker exits 0, `porting.toml` is
LF-only, and the diff contains nothing besides the one finding and the one evidence
entry. Three precision corrections are listed below (findings 4-6); none of them
changes a verified technical claim, so they do not block the commit, but they should
be folded into the record while it is still uncommitted.

## What was reviewed

```
git status --short --branch
## codex/k40-wifi-status...origin/codex/k40-wifi-status
 M porting.toml
?? .gitattributes
```

```
git diff --numstat
2	1	porting.toml
```

The diff is exactly two things inside the `network` area: one finding inserted at the
head of `findings` (23 -> 24), and one evidence entry appended to the single
`evidence` array (8 -> 9). All fifteen areas were parsed from `HEAD:porting.toml` and
from the working tree and compared key by key: only `network.findings` and
`network.evidence` differ. No top-level key changed. `git diff --check` is clean.

## Findings

### 1. The run is success, and the step shape is exactly as recorded - verified

`GET https://api.github.com/repos/bangbang0822/UniXNU-alioth/actions/runs/46282974155`
returns `workflow: package`, `event: workflow_dispatch`, `status: completed`,
`conclusion: success`, `head_branch: codex/k40-wifi-status`,
`head_sha: 6984c2d06bd225f40861d517b4d0ef33bd20da97`, `run_attempt: 1`.

Its single job (`id: 141409104181`, `name: package`, labels `macos-26`,
`runner_name: GitHub Actions 1000000559`) ran 2026-11-29T16:15:30Z ->
2026-11-29T17:10:36Z. The steps the record names:

| Step | Conclusion | Window (Z) |
| --- | --- | --- |
| `bootstrap kernel and prelinked candidate` | success | 16:23:37 -> 16:30:18 |
| `build kernel` | success | 16:30:18 -> 17:07:33 |
| `build firmware` | success | 17:07:33 -> 17:09:48 |
| `build payload` | **skipped** | 17:09:48 -> 17:09:48 |
| `bootimg` | success | 17:09:48 -> 17:09:49 |
| `images` | success | 17:09:49 -> 17:10:05 |

`GET .../actions/runs/46282974155/artifacts` returns `total_count: 1` and exactly one
artifact: `images-17`, `size_in_bytes: 278971836`, created 17:10:06Z. `os=17` is
corroborated by that artifact name (the workflow names it `images-${{ inputs.os }}`)
and by the extracted output paths under `ipados-17.7.11-21H461`.

`payload=true` is not a field the run API exposes for `workflow_dispatch`, but it is
corroborated by behaviour: `bootimg` runs only under `if: inputs.payload != 'false'`
(`package.yml:680-687`) and it succeeded, and the artifact carries a `boot.img` and a
`payload.img`. `macos-26` is the job's `labels` entry.

### 2. The four hashes and sizes in the record are exact - verified by recomputation

Recomputed with `Get-FileHash -Algorithm SHA256` over
`C:\Users\BangBang\AppData\Local\Temp\k40-images-17`:

| File | Record bytes | Recomputed bytes | Record sha256 | Recomputed sha256 | Match |
| --- | ---: | ---: | --- | --- | --- |
| `device/boot.img` | 191,293,440 | 191,293,440 | `6d832efa205f5890a7ae2fd492a68c9428ea76fbbfe4a9f7761f2ab652aa55de` | same | yes |
| `.../alioth/payload/payload.img` | 188,743,680 | 188,743,680 | `7468d5edd6fc5d80c31bdd243df1e8dc141a11311e744af486cac5419fa6cc0c` | same | yes |
| `.../alioth/kernel/kernel.macho` (shipping) | 127,217,664 | 127,217,664 | `995bf70919dd91b8330a3f3970cf2fd0fb672f6f6e8ac55d3e40d2a7c19bcb99` | same | yes |
| `.../alioth_bootstrap/kernel/kernel.macho` | 52,035,584 | 52,035,584 | `8cdb1c31e0906cd4be45bae13dda5c19ee2c1e417eacfec017511859f7cec3d8` | same | yes |

The extracted set is the four files above; the two `kernel.macho` files are distinct
files at distinct paths, as the record says. No hash or size disagreement.

### 3. The image really carries the kernel and the ath11k objects - verified by inspection

Parsing `boot.img` as an Android boot image gives `ANDROID!`, `header_version 1`,
`page_size 2048`, `kernel_size 2,546,548`, `ramdisk_size 188,743,680`. The ramdisk
region's SHA-256 is `7468d5ed...`, byte-identical to `payload.img`, so the payload the
record hashes is the one embedded in the boot image. The payload volume contains one
directory entry named `kernel.macho` and the shipping `kernel.macho`'s first 4 KiB at
offset 15,595,520 (the file is fragmented in the FAT, so a single contiguous match is
not expected). The string `ath11k` occurs 822 times in `boot.img`, 822 times in
`payload.img` and 822 times in the shipping `kernel.macho`; `boot.img` carries no
ath11k strings of its own (its kernel region is the gzipped UEFI firmware), so all of
them come from the embedded kernel. The claim that this boot image carries the
ath11k stack therefore holds.

### 4. `54m55s` does not match the job's own timestamps - non-blocking, correct it

The record states "completed successfully in 54m55s" in both the finding and the
evidence entry. The primary timestamps give:

| Measure | Window (Z) | Duration |
| --- | --- | ---: |
| job `started_at` -> `completed_at` | 16:15:30 -> 17:10:36 | 55m06s (3306 s) |
| run `created_at` -> `updated_at` | 16:15:26 -> 17:10:36 | 55m10s (3310 s) |
| sum of the job's step durations | steps API | 55m04s (3304 s) |
| record | - | 54m55s (3295 s) |

`54m55s` matches none of the three; it is 11 s short of the job delta and 15 s short
of the run delta. This is a decorative figure and does not affect the technical
content, but the record should say `55m06s` (job) or `55m10s` (run) so it agrees with
the source it cites. Non-blocking.

### 5. "Every payload=true run builds its own installation state" is too broad - non-blocking

`--init-data` is only the default path when no seed is supplied. In
`.github/workflows/package.yml`:

- the `data seed` step downloads `runtime/data.dbr` only when the
  `UNIXNU_DATA_SEED_URL` secret exists and sets `have=1` (`:163-194`);
- `build kernel` then takes three branches (`:652-660`): with `have=1` it runs
  `./unixnu build kernel` only; with `payload=false` it runs the kernel-only path;
  otherwise it runs `./unixnu build kernel payload ... --init-data`;
- `build payload` runs only when `have=1` and passes
  `--data-ramdisk ../device/runtime/data.dbr` (`:666-679`), i.e. it reuses the
  supplied installation seed.

`runtime.py:prepare()` agrees: `--init-data` cannot be combined with `--data-ramdisk`,
requires a kernel build, and a build that wants to keep an installation must pass
`--data-ramdisk`; the module docstring says an existing seed is immutable and
"generating a replacement is an explicit first-install operation, never a cache-miss
fallback." So a `payload=true` run that is given a seed does **not** build its own
installation state - it continues the supplied one. The record's next clause ("a run
that wants to keep an installation has to bring its own seed instead") says this
correctly, which makes "Every payload=true run" self-contradictory. The specific
claim about this run is right: no seed was supplied, `build payload` was skipped, and
`build kernel` must have taken the `--init-data` branch. Suggested wording: "A
payload=true run with no supplied seed builds its own installation state". The
evidence entry's "The Data seed was produced by this run" is already the accurate
scoped statement. Non-blocking.

### 6. "the hash differs because the kernel inside it does" is narrower than the evidence - non-blocking

The 2026-11-14 run's own record (`docs/evidence/2026-11-14-full-image-built-from-a-clean-tree.md`)
gives that image as `191,293,440` bytes, sha256 `f201012d...`, shipping kernel
`126,689,280` bytes sha256 `724da020...`, and a measured boot-image kernel region of
`2,546,907` bytes. This image's kernel region is `2,546,548` bytes (359 bytes
smaller), so the gzipped UEFI firmware region also differs between the two images,
and the payload also carries more than the kernel (Mesa, Turnip, the Rust bridge, the
trust bundle). The kernel difference is sufficient and consistent with the changed
hash - which is what the task requires - but the sentence reads as if the kernel were
the sole cause. Either say "the payload and the kernel inside it differ" or add that
the firmware region changed too. The size-equality explanation is otherwise correct:
both images use the same page size and the same `188,743,680`-byte payload volume, and
both kernel regions pad to 1,244 pages (`2,547,712` bytes), which is why
`2,048 + 2,547,712 + 188,743,680 = 191,293,440` in both. Non-blocking.

### 7. Every device item stays unverified, and no phone write or boot is claimed - verified

The finding says what the image establishes ("a boot image with the Wi-Fi objects
links and packs") and what it does not ("it does not establish that the image boots on
the phone, and nothing about MHI, SMMU, QRTR/QMI, WMI, scan, association or traffic is
measured here"). The evidence entry is stricter still: "the image was not written to
or booted on the phone, and no MHI BHI/SBL, SMMU, QRTR/QMI, WMI_INIT, scan,
association, address configuration, traffic or Bluetooth result exists." Every device
checkpoint named in the task is therefore left unverified: MHI BHI/SBL, SMMU
(S2CR/SMR), QRTR/QMI, WMI_INIT, scan, association, address configuration, traffic and
Bluetooth. The finding's own list is a subset (it omits address configuration and
Bluetooth) but it claims nothing about them either way, so this is not a false
statement; the evidence entry covers them. No boot, fastboot, console capture or
device log is claimed anywhere in the new text. The image is packaging evidence only.

### 8. The area stays `planned`, as the record guide requires - verified

`porting.toml:440` still reads `status = "planned"` in both `HEAD` and the working
tree. The record guide (`docs/porting/records.md` at the pinned tools checkout)
requires `planned` for unfinished work and `device-verified` only with a device
command, result and accessible log identifying device, firmware and image; AGENTS.md
says to keep this area planned until device results exist, and `network.next_action`
still says so. There is no device result in this change, so `planned` is the correct
level.

### 9. Record mechanics: TOML parses, nine evidence entries, new entry last, LF only - verified

- `tomllib` parses the working file: 15 areas; `network.findings` 23 -> 24;
  `network.evidence` 8 -> 9. The `evidence` value is still one array (one inline TOML
  array on one line) with nine entries; the new run 46282974155 entry is the last
  element. All eight previous entries are preserved in order and unchanged. The new
  finding is the first element of `findings`; the previous 23 are unchanged.
- The new evidence entry has `kind = "host"`, an HTTPS `reference`, a `command` and a
  `result`, and a full 40-character `revision`
  (`6984c2d06bd225f40861d517b4d0ef33bd20da97`, equal to `HEAD`), which is what the
  record guide requires for host entries.
- `porting.toml` is LF-only: 0 CR bytes, 673 LF bytes, final byte `0a`;
  `git ls-files --eol porting.toml` reports `i/lf w/lf attr/`.
- The checker passes:

```
PYTHONUTF8=1 python "//wsl.localhost/Ubuntu-24.04/root/k40-build/UniXNU/scripts/porting-record.py" \
  check --device "C:/Users/BangBang/Documents/DSHZone/UniXNU-alioth-K40" \
  --base origin/codex/k40-wifi-status
alioth: 15 structured areas checked
[exit=0]
```

The change touches no code path, so coverage is only the record itself; the review
page is documentation and needs no finding of its own, as AGENTS.md says.

### 10. Reversibility: clean, single-file rollback

`porting.toml` is the only modified tracked file. Before commit,
`git checkout -- porting.toml` restores blob `a411c42` from HEAD; after commit,
`git revert <commit>` is enough. The change is additive (one finding, one evidence
entry; numstat `2/1`), so a revert cannot lose other work. There are no generated
files, caches, secrets or runner state involved. The rollback point is
`6984c2d06bd225f40861d517b4d0ef33bd20da97`, which is in sync with
`origin/codex/k40-wifi-status`.

### 11. Smuggling: none detected; `.gitattributes` remains untracked

All fourteen areas other than `network` compare equal between `HEAD:porting.toml` and
the working file; no top-level key changed; no workflow, `board.toml`, `configs/`,
`drivers/`, script or kernel patch is touched. There is no debugging output, no
formatted-churn, no unrelated edit and no overwritten work by someone else in the
diff. `.gitattributes` is still untracked (`?? .gitattributes`), 20 bytes, dated
2026-11-26, content `*.patch text eol=lf`; it is not in the diff and must not be
staged. The review page is the only new file this review adds.

## What I could not verify

- **The run's job log.** `GET .../actions/jobs/141409104181/logs` returns 403
  anonymously, and github.com HTML is not reachable from this machine, so I could not
  read the literal `./unixnu build kernel payload ... --init-data` line or the
  `runtime.log` seed lines. The `--init-data` path is instead established from primary
  sources that are reachable: `build payload` is skipped, which means
  `steps.seed.outputs.have != '1'`, which means no `UNIXNU_DATA_SEED_URL` was
  supplied; `build kernel` succeeded; `bootimg` succeeded, which means
  `inputs.payload != 'false'`; the only remaining branch in `package.yml:652-660` is
  the `--init-data` one. `runtime.py` then creates a fresh seed when none exists. The
  record's "The Data seed was produced by this run" is a sound inference from that
  chain, not a direct log read. It is not contradicted by anything I could reach.
- **Run 43529232103's artifact.** Its artifacts have expired, so the `191,293,440`
  byte boot image, the `f201012d...` boot hash, the `724da020...` kernel and the
  `2,546,907`-byte kernel region come from the committed
  `docs/evidence/2026-11-14-full-image-built-from-a-clean-tree.md` and
  `porting.toml:76`/`:477`, not from a file I can re-hash. The equality claim and the
  "different kernel" explanation are consistent with those records, and nothing
  contradicts them.
- **The word "first" in "first boot image carrying the ath11k stack".** I verified
  that this image carries the stack. The "first" part rests on the branch history I
  can reach: after the ath11k link (`2918f00`, the kernel-only run 46216936061), the
  successful `package` runs I checked (46280474351, 46270352720) have `bootimg`
  skipped, the two later `payload=true` runs (46247122544, 46272778565) failed in
  `build kernel`, and the only boot-image-sized `images-17` artifact in the artifact
  list is this run's (278,971,836 bytes; the kernel-only artifacts are ~89 MB).
  Together with the pre-existing committed finding that 43529232103 was the only
  earlier run to produce a boot image and that it predates the ath11k link, the claim
  holds as far as public metadata can show. Older artifacts have expired, so the
  negative cannot be proven from artifacts alone.
- **`os=17` and `payload=true` as literal inputs.** `workflow_dispatch` inputs are
  not returned by the run API; these are inferred from the artifact name, the
  `ipados-17.7.11-21H461` output paths, `bootimg` having run, and the `build payload`
  skip shape. That is the strongest corroboration public metadata allows.
- **The GitHub UI duration.** github.com is unreachable from this machine, so the
  API timestamps above are the authoritative source; the API does not show `54m55s`
  under any of its measures (finding 4).
- **`package.manifest.json`.** The `images` upload step also globs
  `UniXNU/out/alioth/*/*/kernel/kernel.macho` and
  `UniXNU/out/alioth/*/*/package.manifest.json`, but the extracted artifact has four
  files and no manifest. The record does not claim the manifest, and this is
  pre-existing upload behaviour rather than a defect of this change; noting it so the
  artifact inventory is not mistaken for the full glob set.

No blocking finding. The change may be committed with findings 4, 5 and 6 corrected
in the same edit; findings 1-3 and 7-11 verify the record's substantive claims, and
the limits above are where public verification stops.
