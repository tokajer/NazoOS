#!/bin/bash
# SPDX-FileCopyrightText: 2026 The NazoOS Contributors
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Is there a new kernel for kernel-nazoos? Compares the kernel-source of
# openSUSE:Slowroll (kernel-nazoos is built from exactly that commit, see
# make-obs-package.sh) with the package in OBS. Reads one spec from the
# anonymous OBS API, no clone. Needs curl and a logged-in osc.
#
# Output (key=value, for humans and for $GITHUB_OUTPUT):
#   series=7.3     Linux series of Slowroll's kernel-source
#   pinned=7.3     KERNEL_SERIES in make-obs-package.sh (patches.list)
#   upstream=7.3.1 kernel version of Slowroll's kernel-source
#   commit=8815…   SUSE/kernel-source commit it was made from
#   obs=7.3.1      version of kernel-nazoos in OBS
#   obs_commit=8815…  Slowroll commit kernel-nazoos in OBS was made from
#                  (empty for packages from before this line existed)
#   nvidia_kmp=620.73.04     G07 module version (our KMP links Factory's, as
#                  Slowroll's update repo does)
#   nvidia_newest=620.85.02  newest nvidia-common-G07 in NVIDIA's repo
#   nvidia_match=yes  NVIDIA's repo still has the user space of
#                  nvidia_kmp (no: the KMP's hard Requires, ADR 0038, has
#                  nothing to install – new NVIDIA installs fail)
#   nvidia_ours=620.73.04    kmp-nazoos published in our kernel repo
#   nvidia_update=620.73.04  kmp-default in Slowroll's update repo (what
#                  openSUSE kernel users have, copied from Factory)
#   nvidia_drift=no  yes: the two differ (ADR 0039)
#   kernel_update=7.3.7      kernel-default in Slowroll's update repo
#                  (info: kernel-nazoos follows the snapshot, TODO)
# Needs curl, gzip and zstd.
set -euo pipefail

PROJECT=home:Tokajer:nazoos:kernel
SLOWROLL_SPEC='https://api.opensuse.org/public/source/openSUSE:Slowroll/kernel-source/kernel-default.spec?expand=1'
NVIDIA_SPEC='https://api.opensuse.org/public/source/openSUSE:Factory/nvidia-open-driver-G07-signed/nvidia-open-driver-G07-signed.spec?expand=1'
NVIDIA_REPO=https://download.nvidia.com/opensuse/tumbleweed
OUR_REPO=https://download.opensuse.org/repositories/home:/Tokajer:/nazoos:/kernel/openSUSE_Slowroll
UPDATE_REPO=https://download.opensuse.org/update/slowroll/repo/oss

here=$(cd "$(dirname "$0")" && pwd)

# Versions of package $2 in the rpm-md repo $1, oldest first
repo_versions() {
  local primary
  primary=$(curl -fsSL --retry 3 "$1/repodata/repomd.xml" |
    sed -nE 's/.*href="(repodata\/[^"]*primary\.xml\.(gz|zst))".*/\1/p')
  case $primary in
    *.zst) curl -fsSL --retry 3 "$1/$primary" | zstd -dc ;;
    *) curl -fsSL --retry 3 "$1/$primary" | gzip -dc ;;
  esac | sed -n "/<name>$2<\/name>/,/<version /s/.*<version [^>]*ver=\"\([^\"]*\)\".*/\1/p" |
    sort -uV
}

# Plain module version of the newest KMP build (620.73.04_k7.3.7_1 → 620.73.04)
newest_module() { tail -n1 | sed 's/_k.*//'; }

spec=$(curl -fsSL --retry 3 "$SLOWROLL_SPEC")
series=$(sed -nE 's/^%define srcversion ([0-9.]+)$/\1/p' <<<"$spec")
upstream=$(sed -nE 's/^%define patchversion ([0-9.]+)$/\1/p' <<<"$spec")
commit=$(sed -nE 's/^%define git_commit ([0-9a-f]{40})$/\1/p' <<<"$spec")
pinned=$(sed -nE 's/^KERNEL_SERIES=([0-9.]+).*/\1/p' "$here/make-obs-package.sh")
obs_spec=$(osc cat "$PROJECT" kernel-source kernel-nazoos.spec)
obs=$(sed -nE 's/^%define patchversion ([0-9.]+)$/\1/p' <<<"$obs_spec")
obs_commit=$(sed -nE 's/^# NazoOS base: kernel-source ([0-9a-f]{40}) .*/\1/p' <<<"$obs_spec")

[ -n "$series" ] && [ -n "$upstream" ] && [ -n "$commit" ] && [ -n "$pinned" ] && [ -n "$obs" ] ||
  { echo "error: could not read a version (series=$series upstream=$upstream commit=$commit pinned=$pinned obs=$obs)" >&2; exit 1; }

echo "series=$series"
echo "pinned=$pinned"
echo "upstream=$upstream"
echo "commit=$commit"
echo "obs=$obs"
echo "obs_commit=$obs_commit"

# NVIDIA: module version (x86_64 = gfx_version) vs. NVIDIA's user space
nvidia_kmp=$(curl -fsSL --retry 3 "$NVIDIA_SPEC" | sed -nE 's/^%define gfx_version ([0-9.]+)$/\1/p')
nvidia_common=$(repo_versions "$NVIDIA_REPO" nvidia-common-G07)
nvidia_newest=$(tail -n1 <<<"$nvidia_common")
[ -n "$nvidia_kmp" ] && [ -n "$nvidia_newest" ] ||
  { echo "error: could not read the NVIDIA versions (kmp=$nvidia_kmp newest=$nvidia_newest)" >&2; exit 1; }
nvidia_match=no
grep -qxF "$nvidia_kmp" <<<"$nvidia_common" && nvidia_match=yes

echo "nvidia_kmp=$nvidia_kmp"
echo "nvidia_newest=$nvidia_newest"
echo "nvidia_match=$nvidia_match"

# What users really get (ADR 0039): our published module vs. the one of
# Slowroll's update repo, and the update repo's kernel
nvidia_ours=$(repo_versions "$OUR_REPO" nvidia-open-driver-G07-signed-kmp-nazoos | newest_module)
nvidia_update=$(repo_versions "$UPDATE_REPO" nvidia-open-driver-G07-signed-kmp-default | newest_module)
kernel_update=$(repo_versions "$UPDATE_REPO" kernel-default | tail -n1)
[ -n "$nvidia_ours" ] && [ -n "$nvidia_update" ] && [ -n "$kernel_update" ] ||
  { echo "error: could not read the published versions (ours=$nvidia_ours update=$nvidia_update kernel=$kernel_update)" >&2; exit 1; }
nvidia_drift=no
[ "$nvidia_ours" = "$nvidia_update" ] || nvidia_drift=yes

echo "nvidia_ours=$nvidia_ours"
echo "nvidia_update=$nvidia_update"
echo "nvidia_drift=$nvidia_drift"
echo "kernel_update=$kernel_update"
