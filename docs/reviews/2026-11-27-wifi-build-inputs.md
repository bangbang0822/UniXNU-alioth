# Wi-Fi build inputs review

- Date: 2026-11-27
- Scope: `.github/workflows/package.yml`, the network-area change in `porting.toml`, and the surrounding working-tree changes.
- Verdict: **CHANGES REQUESTED**

## Findings

1. **[BLOCKER] The feed lookup uses a GNU-only `find` option on macOS.** `.github/workflows/package.yml:227` runs `find ... -maxdepth 1`; the workflow offers `macos-14`, `macos-15`, and `macos-26` runners at lines 22–27, whose system `find` is BSD `find` and does not accept `-maxdepth`. With `set -euo pipefail` at line 222, the command substitution fails the step before the empty-path guard or `fetch-sources.sh` runs. Neither `ALIOTH_LINUX` nor `ALIOTH_WIFI_SHARED` is exported, so the later bootstrap and shipping kernel builds cannot compile the ath11k objects. Use a macOS-portable shell glob/path check, then rerun the workflow with `payload=false` as the record's next action requires.

## Coverage and impact

- The network finding at `porting.toml:466` accurately says the workflow has not run and that it proves neither MHI boot nor Wi-Fi operation. Its next action at `porting.toml:472` asks for the kernel-only workflow run and the expected object count. That is appropriate record coverage for this change.
- `unixnu.lock:3–4` pins the selected `Ath12kWifi` feed commit. The workflow then invokes the component's `tools/fetch-sources.sh`, checks for the locked Linux ath11k PCI source, and exports both build inputs. `scripts/build-alioth-wifi.py:53–64` confirms that omitting `ALIOTH_LINUX` silently builds only the platform layer. The intended effect is limited to this board's manual packaging workflow, and the changes are reversible through Git.
- **Additional prerequisite:** at the pinned component revision, `tools/fetch-sources.sh` resolves Linux, FreeBSD, and the supplicant archive, although this recipe needs the Linux tree. The step therefore depends on access to the component's locked source hosts (including `git.kernel.org` and `w1.fi`) and adds their download time. This is documented by the component's `tools/fetch-sources.py` and `tools/source-lock.json`; it is not an observed failure.
- Scope review found an untracked `.gitattributes` setting `*.patch text eol=lf`, plus ten patch paths marked modified by `git status`; `git diff HEAD -- patches` was empty. Those are outside the Wi-Fi workflow/record change and should be resolved or kept out of its commit unless the repository-wide line-ending policy is separately intended. The `unixnu.lock` addition is directly related to the selected feed pin.

No GitHub Actions rerun or device test was performed in this review. The blocker is based on the selected macOS runner environment and the command's unsupported option.

## Author response

- Replaced the GNU-only `find -maxdepth` lookup with a Bash glob loop, which works with the macOS runner's Bash and rejects both a missing feed checkout and multiple matches.
- Recorded that the component's shared fetch script also downloads its pinned FreeBSD and WPA Supplicant sources; this board recipe currently consumes only the Linux tree.
- Re-review requested after this revision. The earlier CHANGES REQUESTED verdict remains in force until that review completes.

## Re-review — 2026-11-27

- Reviewer: independent re-review of the revised working tree.
- Verdict: **APPROVED** for the Wi-Fi workflow and network-record change. The macOS `find -maxdepth` blocker is fixed; no remaining blocking correctness or prerequisite issue was found in the reviewed change.

### Findings

1. The replacement in `.github/workflows/package.yml` uses a Bash pathname glob and `[ -d ]` checks. On an unmatched glob Bash leaves the literal pattern, which the directory check skips; the explicit empty and multiple-match branches fail with useful errors. This uses no `find` option, so BSD `find` on the macOS runners is no longer involved. The `fetch-sources.sh` helper is explicitly invoked with `bash`.
2. The pinned `Ath12kWifi` component revision (`28de7b91d7a880682b777e0e3564245a99dbc3f5`) confirms that `tools/fetch-sources.sh` runs `tools/fetch-sources.py`, clones the locked Linux revision into `deps/linux`, and adds the sparse paths including `drivers/net/wireless/ath/`. Thus the `git rev-parse HEAD` log and the `ath11k/pci.c` presence check match the helper's actual output. The helper also resolves its pinned FreeBSD and WPA Supplicant inputs; the added record already calls out their network and download-time prerequisite.
3. Values written to `GITHUB_ENV` are available to later steps, including both bootstrap and shipping kernel builds. This supplies `ALIOTH_WIFI_SHARED` and `ALIOTH_LINUX`, avoiding the platform-only fallback in `build-alioth-wifi.py`. `porting.toml` records the workflow as unrun and asks for the kernel-only run and its 40-object result; this review does not claim a GitHub build, device boot, or Wi-Fi operation.
4. Scope note: the Wi-Fi change itself is limited to `.github/workflows/package.yml`, `porting.toml`, and the `Ath12kWifi` pin in `unixnu.lock`. The worktree still lists `.gitattributes` as untracked and ten patch files as modified, while `git diff HEAD -- patches` is empty. Keep those unrelated entries out of the Wi-Fi commit or review them separately; they are not a blocker when excluded.

No source code was modified during this re-review. No GitHub Actions run or device test was performed.
