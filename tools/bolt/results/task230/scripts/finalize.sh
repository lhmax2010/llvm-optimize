#!/usr/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
w=../report
e="$w/tools/bolt/results/task230"
if [[ ! -s "$e/package-cleanup.json" ]]; then
    python3 -B cleanup-package-tree.py
fi
if [[ -d packages/logs ]]; then
    tar -cf - -C packages logs | gzip -n -5 > "$e/package-build-logs.tar.gz"
fi
if [[ -d "$e/correctness" ]]; then
    python3 -B summarize-payloads.py
fi
python3 -B render.py
mkdir -p "$e/scripts"
for file in repository.py size-analysis.py freeze-tools.py build-toolchain.py start-toolchain.sh audit-toolchain.py \
    package-survey.py prepare-packages.py overlay.py calibrate.py package-worker.py run-one-package.sh \
    compare-package.py run-packages.py aggregate.py wait-b0.py continue.sh render.py cleanup-package-tree.py summarize-payloads.py finalize.sh; do
    cp -- "$file" "$e/scripts/$file"
done
git -C "$w" add docs/bolt/230_weekend.md tools/bolt/results/task230
git -C "$w" diff --cached --check
if ! git -C "$w" diff --cached --quiet; then
    git -C "$w" -c gc.auto=0 -c user.name='Hao Lin' -c user.email=hao.lin@samsung.com \
        commit -m 'Record the Toolchain compiler controls and package benchmark'
fi
for i in 1 2 3 4; do
    git -C "$w" -c gc.auto=0 fetch --no-tags origin refs/heads/bolt-v4
    git -C "$w" -c gc.auto=0 rebase FETCH_HEAD
    if timeout 900 git -C "$w" -c gc.auto=0 push --no-follow-tags origin HEAD:refs/heads/bolt-v4; then
        local_head=$(git -C "$w" rev-parse HEAD)
        remote_head=$(git -C "$w" ls-remote --heads origin refs/heads/bolt-v4 | cut -f1)
        if [[ "$local_head" == "$remote_head" ]]; then
            printf '%s\n' "$local_head" > "$PWD/published.sha"
            exit 0
        fi
    fi
    sleep 15
done
exit 1
