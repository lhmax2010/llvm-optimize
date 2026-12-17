#!/bin/bash
set -eu
task=$(cd "$(dirname "$0")" && pwd)
base=/home/abuild/rpmbuild/BUILD/chromium-efl-1.1.144
exec bwrap --unshare-net --die-with-parent --ro-bind "$task/sysroot" / \
  --bind "$task/chromium" "$base" --bind "$task/inputs" /experiment \
  --proc /proc --dev /dev --tmpfs /tmp --chdir "$base" \
  --setenv PATH "/usr/local/bin:/bin:/usr/bin:/usr/local/sbin:$base/third_party/node/linux/node-linux-x64/bin" \
  --setenv BUILD_ARCH x86_64 --setenv GN_GENERATOR_OUTPUT "$base/out.chrome.tz_v11.0.standard.x86_64" \
  --setenv PYTHON_CPU_COUNT 4 --setenv PYTHONIOENCODING utf-8 --setenv LC_ALL C "$@"
