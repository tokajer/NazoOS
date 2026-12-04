# SPDX-FileCopyrightText: 2026 The NazoOS Contributors
# SPDX-License-Identifier: GPL-3.0-or-later
"""Where packages come from and where other tools keep their files (no Qt).
The texts shown to the user are in catalog.py (po/update-pot.sh reads it).
"""

import os
from pathlib import Path

from nazoos_common import repos, rpmkeys

# Waydroid renders with Mesa on the first render node that is not NVIDIA
# (gralloc gbm, egl mesa). In a VM that node has no 3D driver (virtio-gpu
# without virgl, vmwgfx, ...): surfaceflinger crashes in a loop and
# Android never finishes booting (VM 2026-10-15). There the helper sets
# these properties in Waydroid's config: software rendering. Pure NVIDIA
# systems need nothing, Waydroid skips the nvidia node and falls back to
# the same values itself (tools/helpers/lxc.py, make_base_props)
WAYDROID_CONFIG = "/var/lib/waydroid/waydroid.cfg"
# firewalld zone of nazoos-tweaks for Waydroid's bridge (DHCP/DNS from the
# host, internet, no other host service)
WAYDROID_ZONE = "nazoos-waydroid"
WAYDROID_ROOTFS = "/var/lib/waydroid/rootfs"
WAYDROID_SOFTWARE = {"ro.hardware.gralloc": "default",
                     "ro.hardware.egl": "swiftshader"}

# Packman: multimedia codecs (DISCLAIMER.md, "Third-party repositories").
# Same mirror and priority as `opi codecs`. Only names Packman really
# ships: the libav* libraries are switched by packman_switch(), not named
# here (versioned names like libavcodec62 change with every FFmpeg major).
# The ffmpeg command line tools are not named either: packman_switch() moves
# the installed ffmpeg-N to Packman; "ffmpeg" would pull the next major
# (conflicts with ffmpeg-8, 2026-10) and the capability ffmpeg-tools has
# providers from ffmpeg-3 on.
# No pipewire-aptx: openSUSE's pipewire-spa-plugins has aptX itself
# since 2026-10 (libfreeaptx) and obsoletes the Packman package.
PACKMAN_ALIAS = "packman"
PACKMAN_PRIORITY = "70"
# Signing keys of the opt-in repos, shipped in repo-keys/ and pinned by
# .github/workflows/rpm-key.yml (ADR 0031). Not in /usr/lib/rpm/gnupg/keys:
# the image imports every key there, these only count once the user
# adds the repo. The path lives in nazoos-common: nazoos-update refreshes
# extended keys from there (rpmkeys.refresh_shipped)
REPO_KEYS = rpmkeys.REPO_KEYS
PACKMAN_KEY = REPO_KEYS / "packman.asc"
# No vlc-codecs: it would pull VLC back in (no RPM VLC since ADR 0036)
PACKMAN_CODECS = [
    "gstreamer-plugins-bad-codecs",
    "gstreamer-plugins-ugly-codecs", "libfdk-aac2",
]
OSS_CODECS = [
    "gstreamer-plugins-good", "gstreamer-plugins-good-extra",
    "gstreamer-plugins-bad", "gstreamer-plugins-ugly",
    "gstreamer-plugins-libav", "dav1d",
]

# NVIDIA: userspace from NVIDIA's repo (added directly; the package
# openSUSE-repos-<Base>-NVIDIA would switch all repos to zypp services).
# NVIDIA has no Slowroll repo: Slowroll takes the Tumbleweed one too.
# "open": SUSE-signed open kernel module (Secure Boot works), Turing
# (GTX 16, RTX 20) and newer. "legacy": closed G06 module for Maxwell,
# Pascal and Volta (GTX 750 to GTX 10), not signed for Secure Boot.
# The kmp-meta packages pick the module for every installed kernel flavor.
NVIDIA_REPO_ALIAS = "NVIDIA"
NVIDIA_REPO_URL = "https://download.nvidia.com/opensuse/tumbleweed"
NVIDIA_KEY = REPO_KEYS / "nvidia.asc"
# The variants the user picks. "module": the kernel module base (the meta
# package is "<module>-kmp-meta"); "video": the package that marks the
# variant as installed
NVIDIA_DRIVERS = {
    "open": {"module": "nvidia-open-driver-G07-signed",
             "video": "nvidia-video-G07",
             "packages": ["nvidia-open-driver-G07-signed-kmp-meta",
                          "nvidia-video-G07", "nvidia-video-G07-32bit",
                          "nvidia-gl-G07", "nvidia-gl-G07-32bit",
                          "nvidia-compute-utils-G07"]},
    "legacy": {"module": "nvidia-driver-G06",
               "video": "nvidia-video-G06",
               "packages": ["nvidia-driver-G06-kmp-meta",
                            "nvidia-video-G06", "nvidia-video-G06-32bit",
                            "nvidia-gl-G06", "nvidia-gl-G06-32bit",
                            "nvidia-compute-utils-G06"]},
}

# VA-API on NVIDIA for Firefox and Chromium browsers (ADR 0037):
# nvidia-vaapi-driver, built in our OBS as a link to
# X11:XOrg/libva-nvidia-driver (not in Slowroll). Its NVDEC libraries come
# with nvidia-video-G0x. Firefox needs two environment
# variables (upstream README): the RDD sandbox off (the decoder runs in that
# process) and libva pinned to this driver; and three preferences, set as a
# system policy with Status "default" so about:config can still override
# them. Only offered on NVIDIA-only systems: LIBVA_DRIVER_NAME=nvidia is
# global and would break VA-API on an Intel/AMD iGPU next to the card.
NVIDIA_VAAPI_PACKAGE = "libva-nvidia-driver"
NVIDIA_VAAPI_ENV = Path("/etc/environment.d/80-nazoos-nvidia-vaapi.conf")
NVIDIA_VAAPI_ENV_TEXT = """\
# Written by NazoOS Welcome (Drivers page, "Video acceleration in Firefox").
# Removed again by the same page. Firefox decodes web video on the NVIDIA
# card through nvidia-vaapi-driver; its decoder process runs without the
# RDD sandbox, which that driver needs.
MOZ_DISABLE_RDD_SANDBOX=1
LIBVA_DRIVER_NAME=nvidia
"""
FIREFOX_POLICIES = Path("/etc/firefox/policies/policies.json")
NVIDIA_VAAPI_PREFS = {
    "media.hardware-video-decoding.force-enabled": True,
    "media.rdd-ffmpeg.enabled": True,
    "gfx.x11-egl.force-enabled": True,
}

# The same for Chromium browsers (ADR 0037). Their vendor RPMs read no
# flags file (/etc/default/<browser> only feeds the repo cron job), so we
# write patched copies of their .desktop files to /usr/local/share/
# applications, which comes before /usr/share in XDG_DATA_DIRS: menu, task
# bar and links opened by other programs start the browser with the flags.
# Both files of each browser: the menu entry and the hidden one named after
# the Wayland app id. VaapiOnNvidiaGPUs lifts Chromium's NVIDIA block;
# tested on an RTX 4080 with Chrome and Brave.
SYSTEM_APPS = Path("/usr/share/applications")
LOCAL_APPS = Path("/usr/local/share/applications")
CHROMIUM_BROWSERS = {
    "/usr/bin/google-chrome-stable": ("google-chrome.desktop",
                                      "com.google.Chrome.desktop"),
    "/usr/bin/brave-browser-stable": ("brave-browser.desktop",
                                      "com.brave.Browser.desktop"),
}
CHROMIUM_VAAPI_FLAGS = ("--enable-features=AcceleratedVideoDecodeLinuxGL,"
                        "VaapiOnNvidiaGPUs --ignore-gpu-blocklist "
                        "--use-gl=angle --use-angle=gl "
                        "--ozone-platform=wayland")
DESKTOP_MARKER = ("# Written by NazoOS Welcome (Drivers page, video "
                  "acceleration); removed by the same page.")


def chromium_desktop(text, binary):
    """A browser's .desktop TEXT with our marker on top and the VA-API
    flags after BINARY in every Exec line."""
    lines = [DESKTOP_MARKER]
    for line in text.splitlines():
        if line.startswith("Exec=" + binary):
            line = line.replace(binary, binary + " " + CHROMIUM_VAAPI_FLAGS, 1)
        lines.append(line)
    return "\n".join(lines) + "\n"


def chromium_entries():
    """(source, target, wanted text) for every installed Chromium browser
    .desktop file we patch."""
    for binary, names in CHROMIUM_BROWSERS.items():
        for name in names:
            source = SYSTEM_APPS / name
            if source.exists():
                yield (source, LOCAL_APPS / name,
                       chromium_desktop(source.read_text(), binary))


def desktop_is_ours(path):
    try:
        return path.read_text().startswith(DESKTOP_MARKER)
    except OSError:
        return False

# ROCm: AMD GPU compute (HIP, OpenCL) for Blender, DaVinci Resolve and local
# AI tools, not needed for games. All from openSUSE oss (ADR 0012).
# /dev/kfd gets systemd's uaccess tag: no "render" group for the user.
ROCM_PACKAGES = ["rocm-hip", "rocm-opencl", "rocminfo", "amdsmi"]

# Handheld / Steam Deck pattern (separate package, may not exist yet)
DECK_PATTERN = "nazoos-deck"

# sched_ext: the scx package reads its scheduler from here
SCX_DEFAULT = Path("/etc/default/scx")

# Steam gaming mode (nazoos-session): tools
SESSION_CTL = "/usr/libexec/nazoos-session/nazoos-session-ctl"
SESSION_DETECT = "/usr/libexec/nazoos-session/nazoos-detect-handheld"

# The repos of openSUSE-repos-Slowroll (zypp service "openSUSE", aliases
# openSUSE:repo-oss ...) for the Repair page. Matched by URL path, so
# cdn./download. hosts and the old plain repo files both count; the aliases
# name the finding and are only added by hand when no service provides them
STANDARD_REPOS = [
    {"alias": "repo-oss",
     "url": "https://download.opensuse.org/slowroll/repo/oss/"},
    {"alias": "repo-non-oss",
     "url": "https://download.opensuse.org/slowroll/repo/non-oss/"},
    {"alias": "repo-update",
     "url": "https://download.opensuse.org/update/slowroll/repo/oss/"},
]
PACKMAN_URL = "https://ftp.fau.de/packman/suse/openSUSE_Slowroll/"


def standard_repos():
    return STANDARD_REPOS


def oss_url():
    return STANDARD_REPOS[0]["url"]


def packman_url():
    return PACKMAN_URL


# Update channel (ADR 0025/0028) and its OBS project. The symlink
# CHANNEL_LINK of nazoos-repos points the service "nazoos" at :release
# (stable) or :devel (beta)
CHANNEL_PROJECTS = {"beta": "devel", "stable": "release"}
CHANNEL_LINK = "/usr/share/zypp/local/service/nazoos/repo/repoindex.xml"


def current_channel():
    """"stable", "beta" or "" (nazoos-repos missing or link unknown)."""
    try:
        target = os.readlink(CHANNEL_LINK)
    except OSError:
        return ""
    for name in CHANNEL_PROJECTS:
        if target == f"nazoos-{name}-repoindex.xml":
            return name
    return ""


def channel_repo_paths():
    """{channel: URL path of its NazoOS repo} (service "nazoos", ADR 0028)."""
    return {channel: (f"/repositories/home:/Tokajer:/nazoos:/{project}/"
                      f"{repos.OBS_REPO}/")
            for channel, project in CHANNEL_PROJECTS.items()}


def nazoos_repo_paths():
    """The NazoOS repo of either channel."""
    return list(channel_repo_paths().values())


def repo_services():
    """zypp services (ADR 0028) that own the repos: a plain addrepo would
    be moved away or duplicated by the next package update. "seed" is a
    repo the package can be installed from when the service and its repos
    are gone."""
    return [
        {"name": "openSUSE", "package": repos.BASE_PACKAGE,
         "dir": "/usr/share/zypp/local/service/openSUSE",
         "seed": oss_url()},
        {"name": "nazoos", "package": "nazoos-repos",
         "dir": "/usr/share/zypp/local/service/nazoos",
         "seed": ("https://download.opensuse.org"
                  + channel_repo_paths()["beta"])},
    ]


# Packages Packman rebuilds with full codecs. A mix of Packman and openSUSE
# builds of these breaks video playback after an update. Mesa: Packman
# "Extra" builds openSUSE's Mesa.spec with video codecs (H.264/H.265
# VA-API); packman_switch() moves it too, and a mixed Mesa breaks graphics.
# No gstreamer: Packman only ships gstreamer-plugins-{bad,ugly}-codecs
# (no openSUSE twin), the plain bad/ugly/libav plugins come from oss on
# purpose (OSS_CODECS) and would be a false "mixed" finding.
# Matches ffmpeg-7, libavcodec62-32bit, Mesa-dri, libvulkan_radeon; not
# ffmpeg-7-devel or gstreamer-plugins-bad.
PACKMAN_FAMILY = (r"(ffmpeg-\d+|lib(avcodec|avdevice|avfilter|avformat|avutil"
                  r"|postproc|swresample|swscale)\d+"
                  r"|Mesa(-dri(-nouveau)?|-libEGL1|-libGL1|-libva"
                  r"|-libRusticlOpenCL|-vulkan-(anti-lag|device-select"
                  r"|overlay))?"
                  r"|libgbm1|libvulkan_[a-z]+)"
                  r"(-32bit)?")
