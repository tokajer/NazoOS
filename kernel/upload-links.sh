#!/bin/bash
# SPDX-FileCopyrightText: 2026 The NazoOS Contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Commits kernel/obs-links/<package>/ (the _link and the link patches of
# the openSUSE packages we rebuild) to home:Tokajer:nazoos:kernel. Only
# packages whose files differ from OBS are committed; OBS then rebuilds
# them. Used by hand and by the GitHub workflow obs-links.yml (ADR 0039).
#
# Usage: ./upload-links.sh [WORKDIR]   (default ~/nazoos-kernel)
# Needs: osc (logged in, maintainer of the packages), rsync
set -euo pipefail

PROJECT=home:Tokajer:nazoos:kernel

here=$(cd "$(dirname "$0")" && pwd)
WORK=$(realpath -m "${1:-$HOME/nazoos-kernel}")/obs-links
mkdir -p "$WORK"

for src in "$here"/obs-links/*/; do
  package=$(basename "$src")
  co=$WORK/$PROJECT/$package
  # --unexpand-link: only _link and our patches, not the expanded
  # sources of the link target
  if [ -d "$co/.osc" ]; then
    (cd "$co" && osc up --unexpand-link)
  else
    (cd "$WORK" && osc co --unexpand-link "$PROJECT" "$package")
  fi
  rsync -a --delete --exclude .osc "$src" "$co/"
  (
    cd "$co"
    osc addremove
    if [ -z "$(osc status)" ]; then
      echo "$package: OBS already has these files"
      exit 0
    fi
    osc status
    osc ci --noservice -m "Update link files from NazoOS kernel/obs-links/$package"
    echo "$package: committed, OBS rebuilds it"
  )
done
