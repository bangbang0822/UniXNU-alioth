#!/usr/bin/env python3
"""Build the QCA6390 board layer and ath11k objects into the kernel archive.

board.toml lists this recipe after the Adreno740 archive is created. The platform source is
compiled with the kernel's C++ recipe. ALIOTH_WIFI_SHARED supplies Ath12kWifi's include/nw_abi.h;
ALIOTH_LINUX supplies the Linux v7.0.14 source tree used by build-alioth-ath11k.py. With both
inputs present, that script compiles the ath11k/MHI/QMI/QRTR objects and this recipe adds them and
the board layer to the force-loaded build/adreno740/libAdreno740.a. The opt-in call site is in
package/LegacyDisplayProbe.cpp and runs after alioth_pcie_init() when alioth-wifi=1 is set.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
recipe = json.loads((ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json')
                    .read_text().strip().rstrip(','))
driver = Path(os.environ.get('ALIOTH_WIFI_DIR', str(ROOT / 'drivers/AliothWifi')))
shared = Path(os.environ.get('ALIOTH_WIFI_SHARED', ''))
source = driver / 'AliothWifiPlatform.cpp'
if not source.is_file():
    sys.exit('AliothWifiPlatform.cpp not found at ' + str(source))
if not (shared / 'include/nw_abi.h').is_file():
    sys.exit('set ALIOTH_WIFI_SHARED to the Ath12kWifi checkout (include/nw_abi.h missing)')
out = ROOT / 'build/alioth-wifi'
out.mkdir(parents=True, exist_ok=True)
obj = out / 'AliothWifiPlatform.o'
cmd, i = [], 0
while i < len(recipe['arguments']):
    v = recipe['arguments'][i]
    if v == recipe['file']:
        cmd.append(str(source))
    elif v == '-o':
        cmd += ['-o', str(obj)]
        i += 1
    elif v in ('-MF', '-MJ'):
        i += 1
    elif v == '-Xclang' and recipe['arguments'][i + 1].startswith('-W'):
        i += 1
    elif not v.startswith('-W') and v not in ('-MD', '-MP'):
        cmd.append(v)
    i += 1
cmd += ['-I', str(shared / 'include'), '-I', str(driver), '-Wall', '-Wno-unused-parameter']
result = subprocess.run(cmd, cwd=recipe['directory'], capture_output=True, text=True)
if result.returncode:
    sys.exit(str(source) + ':\n' + result.stderr[-3000:])
objects = [obj]
# The ath11k half (Linux v7.0.14 ath11k, MHI host, QRTR, QMI, the shared runtime and the glue)
# is compiled by scripts/build-alioth-ath11k.py with the same clang; its objects join the same
# archive. Both trees are inputs: ALIOTH_LINUX (fetch-sources.py) and ALIOTH_WIFI_SHARED above.
linux = Path(os.environ['ALIOTH_LINUX']) if os.environ.get('ALIOTH_LINUX') else None
if linux:
    ath = subprocess.run([sys.executable, str(ROOT / 'scripts/build-alioth-ath11k.py'),
                          '--linux', str(linux), '--shared', str(shared),
                          '--clang', recipe['arguments'][0], '--output-dir', str(out / 'ath11k-build')],
                         capture_output=True, text=True)
    if ath.returncode:
        sys.exit('ath11k objects failed:\n' + ath.stdout[-1500:] + ath.stderr[-2500:])
    print(ath.stdout.strip().splitlines()[-1])
    objects += sorted((out / 'ath11k-build').glob('*.o'))
else:
    print('NOTE: ALIOTH_LINUX unset; packing the platform only')
# The kernel links exactly one force-loaded archive, libAdreno740.a (build-adreno650.py). The
# wifi objects join it there; a tree without it gets a standalone archive for host checks.
force = ROOT / 'build/adreno740/libAdreno740.a'
archive = force if force.is_file() else out / 'libAliothWifi.a'
subprocess.run(['xcrun', 'ar', 'rcs', archive, *[str(o) for o in objects]], check=True)
print('BUILT', archive, len(objects), 'objects')
