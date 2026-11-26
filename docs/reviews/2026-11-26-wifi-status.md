# Wi-Fi status documentation review

- Date: 2026-11-26
- Scope: uncommitted changes to `drivers/AliothWifi/README.md`, `porting.toml`, and the docstring in `scripts/build-alioth-wifi.py`.
- Verdict: **CHANGES REQUESTED**

## Findings

1. **[BLOCKER] The SMMU diagnosis overstates what the device evidence established.** The existing `in28` finding in `porting.toml` says the device claimed the SID “with S2CR bypass.” The original source at `7bb0f4d` actually wrote `S2CR = 0` and printed “S2CR bypass” without reading S2CR back; the correction in `141604b` identifies zero as TRANSLATE and adds the S2CR readback. Therefore, `in28` is not evidence that the hardware had BYPASS. Also, neither `in32`’s BHI hang nor the source inspection alone proves that this SMMU defect caused the stall. The new README says source inspection “traced this failure” to it, and the updated record says it “was what stopped MHI.” Correct the `in28` finding to distinguish the misleading software log from a hardware readback, and qualify the causal wording as a source defect consistent with the observed stall, pending a device capture showing S2CR/SMR/GFSR after the fix and whether MHI advances.

2. **[MINOR] State both build inputs at the README entry point.** The README currently says the ath11k build path is available when the Linux source input is supplied. `build-alioth-wifi.py` also requires `ALIOTH_WIFI_SHARED/include/nw_abi.h` before it can take either branch; `ALIOTH_LINUX` is the additional input that enables ath11k/MHI compilation. The later README and build-script docstring make this clearer, but the opening status can mislead a maintainer setting up a build. State that the platform layer requires `ALIOTH_WIFI_SHARED`, and ath11k/MHI compilation additionally requires `ALIOTH_LINUX`.

## Checks and impact

- `board.toml` schedules the recipe after `component:Adreno650`; the recipe adds its objects to the force-loaded `build/adreno740/libAdreno740.a` when that archive exists. The package call site is after `alioth_pcie_init()` and is gated by `alioth-wifi=1`. The descriptions of selection, ordering, and opt-in behavior match the source.
- `.github/workflows/package.yml` sets `ALIOTH_WIFI_SHARED` after fetch and contains no `ALIOTH_LINUX` setting. The builder therefore takes its documented platform-only branch in CI. The public [package run #70](https://github.com/bangbang0822/UniXNU-alioth/actions/runs/44436718460) is for `24b2762`, completed successfully, and its summary says the payload and boot-image steps were skipped because `UNIXNU_DATA_SEED_URL` was absent. It does not establish ath11k compilation or a device result. The new README and host evidence record this accurately.
- The network area’s findings, next action, and structured evidence were updated, and the README keeps scan, association, addressing, and traffic explicitly unverified. The changes are documentation and a docstring only, so they do not alter another board’s build or runtime behavior; reverting the three edits is straightforward.
- At the initial review, no build or repository checker had been run.

## Re-review (2026-11-26)

- The `in28` entry now says the console labeled S2CR as BYPASS while source revision `7bb0f4d` wrote zero (TRANSLATE) and did not read S2CR back. The revised finding and README describe this as a likely cause consistent with the stall and explicitly say `in32` does not prove it was the device-side cause. Both original blockers are resolved.
- The README now states that `ALIOTH_WIFI_SHARED/include/nw_abi.h` is required for the board layer and that `ALIOTH_LINUX` additionally enables ath11k/MHI/QMI/QRTR compilation. This matches the builder's checks and optional Linux-source branch.
- Record check: `porting-record.py check --device .` using the cached tools checkout and Python UTF-8 mode exited 0 with `alioth: 15 structured areas checked`. The regular Windows default encoding first failed to decode the record; rerunning with `-X utf8` completed the check.
- Final verdict: **APPROVED**. No source behavior changed in the re-review.
