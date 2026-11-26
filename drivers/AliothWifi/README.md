# AliothWifi

QCA6390 (PCI `17cb:1101`) Wi-Fi for alioth. The board layer requires `ALIOTH_WIFI_SHARED` with
`include/nw_abi.h`. `ALIOTH_LINUX` is the additional Linux source input that enables ath11k/MHI,
QMI and QRTR compilation. The radio has not completed firmware startup.

## Current state

`package/LegacyDisplayProbe.cpp` calls `alioth_wifi_start()` after PCIe initialization when
`alioth-wifi=1` is set. `board.toml` selects `scripts/build-alioth-wifi.py`; after the Adreno740
archive is created, that recipe adds the board layer and ath11k objects to the force-loaded
`libAdreno740.a`.

Device captures from 2026-11-09 reached the QCA6390 MHI SBL transfer. Rounds `in30` and `in31`
stopped after the AMSS firmware was read; `in32` rang the BHI doorbell and then stopped while
waiting on `BHI_STATUS`. Source review found a likely SMMU cause consistent with that stall:
`S2CR = 0` selects translation through an unconfigured context bank, not bypass. This has not been
confirmed as the device-side cause. The source now programs BYPASS, reads the S2CR and SMR values
back, and records SMMU fault state; the correction has not yet been measured on the tablet.

`scripts/build-alioth-ath11k.py` now adds trace calls around the MHI firmware load, DMA buffer,
BHI/BHIE doorbells and load result. No saved image or device log confirms that this instrumentation
has been built and run. The checked-in GitHub workflow sets `ALIOTH_WIFI_SHARED` but not
`ALIOTH_LINUX`, so its build script takes the platform-only path and does not compile the ath11k/MHI
objects. Package run [#70](https://github.com/bangbang0822/UniXNU-alioth/actions/runs/44436718460)
completed at `24b2762`, but its annotation also says payload and boot-image steps were skipped
because `UNIXNU_DATA_SEED_URL` was not set.

| File | Role |
| --- | --- |
| `AliothWifiPlatform.cpp` | BAR/config access, MSI target, firmware reader, WLAN rail requests, SMMU SID `0x1c01` bypass claim and a 32 MiB physically contiguous DMA arena. These operations are implemented in source; the current SMMU and MHI results still need a device capture. |
| `ath11k/AliothAth11k.c` | QCA6390 ath11k glue to the shared `nw_wifi` runtime. |
| `scripts/build-alioth-wifi.py` | Builds the platform and, when its Linux and shared-runtime inputs are set, adds the ath11k/MHI/QMI/QRTR objects to the force-loaded kernel archive. |
| `scripts/build-alioth-ath11k.py` | Adapts and compiles Linux v7.0.14 ath11k, MHI, QRTR, QMI and the shared runtime; injects the MHI diagnostic calls. |
| `package/LegacyDisplayProbe.cpp` | Opt-in startup after `alioth_pcie_init()`, gated by `alioth-wifi=1`. |

Wi-Fi scan, association, IP configuration and traffic remain unverified. Firmware startup, QRTR/QMI,
`WMI_INIT`, scanning and network traffic are separate checkpoints; PCIe link-up and MHI power-on do
not establish Wi-Fi operation.

## Firmware

`proprietary-files.txt` pins the mainline `ath11k/QCA6390/hw2.0` firmware set and its hashes.
`scripts/extract-files.py` fills `.cache/firmware` and `--check` verifies it. The board driver reads
the files from `/private/var/ngpu/firmware/qca6390/`. The generic board file is the first boot set;
the phone's vendor BDF remains a later substitution so a scan result is attributed to the data
actually used.

## License

Files keep their `SPDX-License-Identifier: BSD-2-Clause-Patent` headers. The Linux ath11k sources
are GPL-2.0 and stay in the build cache, not in this repository.
