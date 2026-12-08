# SPDX-FileCopyrightText: 2026 The NazoOS Contributors
# SPDX-License-Identifier: GPL-3.0-or-later
"""NVIDIA kernel module vs. NVIDIA's user space (ADR 0039), no Qt here.

The open module only works with NVIDIA's user space of exactly its
version: the GSP firmware (/lib/firmware/nvidia/<version>/) ships with
nvidia-common-G0x. With another version nvidia-drm gets no KMS device and
the desktop runs on the firmware framebuffer (efidrm/simpledrm, 800x600).

The read functions need no root (update check, notifier, repair page,
bug report); align() is root only.
"""

import os
import re
import shutil
from pathlib import Path

from . import grub, helper, kernelstate, proc, zypper

# The package that carries the version of NVIDIA's user space (and the
# GSP firmware); G07 first, G06 for the 580 series
COMMON_PACKAGES = ["nvidia-common-G07", "nvidia-common-G06"]
# Installed packages of NVIDIA's user space: aligned together. The kernel
# module packages (*-kmp-*) and their meta package stay as they are
USERSPACE = re.compile(r"(lib)?nvidia-.*")
NOT_USERSPACE = re.compile(r".*-kmp(-.*)?|nvidia-open-driver-.*|"
                           r"nvidia-driver-G0\d-kmp.*")
PCI_DEVICES = Path("/sys/bus/pci/devices")
DRM = Path("/sys/class/drm")
MODINFO = "/usr/sbin/modinfo"


def userspace_version():
    """Version of the installed NVIDIA user space, or None."""
    text = proc.out(["rpm", "-q", "--qf", "%{NAME} %{VERSION}\n"]
                    + COMMON_PACKAGES)
    for line in text.splitlines():
        parts = line.split()
        # rpm prints "package … is not installed" for the missing ones
        if len(parts) == 2 and parts[0] in COMMON_PACKAGES:
            return parts[1]
    return None


def modinfo():
    """modinfo lives in /usr/sbin, which is not in a normal user's PATH on
    openSUSE (found on hardware 2026-12-08)."""
    return shutil.which("modinfo") or MODINFO


def module_version(kver):
    """Version of the nvidia module built for kernel KVER, or None."""
    version = proc.out([modinfo(), "-k", kver, "-F", "version",
                        "nvidia"]).strip()
    return version or None


def boot_kernel(boot=grub.BOOT):
    """Version (uname -r) of the kernel the next start boots: the newest
    of the flavor nazoos-update keeps as default (kernel.keep_default),
    else the running one."""
    flavor = "nazoos" if kernelstate.PREFER.exists() else "default"
    path = grub.newest_kernel(flavor, boot)
    if path:
        return Path(path).name[len("vmlinuz-"):]
    return os.uname().release


def mismatch(kver=None):
    """{"kernel", "module", "userspace"} if the nvidia module of KVER (the
    boot kernel by default) has another version than NVIDIA's user space,
    else None. No module or no user space: None (another problem)."""
    user = userspace_version()
    if user is None:
        return None
    kver = kver or boot_kernel()
    module = module_version(kver)
    if module is None or module == user:
        return None
    return {"kernel": kver, "module": module, "userspace": user}


def nvidia_gpu(devices=PCI_DEVICES):
    """An NVIDIA display controller is present."""
    try:
        dirs = list(devices.iterdir())
    except OSError:
        return False
    for d in dirs:
        try:
            vendor = int((d / "vendor").read_text().strip(), 16)
            cls = int((d / "class").read_text().strip(), 16)
        except (OSError, ValueError):
            continue
        if vendor == 0x10de and cls >> 16 == 0x03:
            return True
    return False


def kms_drivers(drm=DRM):
    """Drivers of the DRM cards (card0, card1, …), e.g. ["efidrm"]."""
    drivers = []
    try:
        cards = sorted(drm.glob("card[0-9]*"))
    except OSError:
        return drivers
    for card in cards:
        if "-" in card.name:
            continue  # a connector (card0-DP-1)
        driver = card / "device" / "driver"
        try:
            drivers.append(Path(os.readlink(driver)).name)
        except OSError:
            continue
    return drivers


def kms_missing(devices=PCI_DEVICES, drm=DRM):
    """NVIDIA driver installed and an NVIDIA GPU present, but no DRM card
    is driven by nvidia: the desktop has no NVIDIA graphics (efidrm, or
    another GPU only)."""
    if userspace_version() is None or not nvidia_gpu(devices):
        return False
    return "nvidia" not in kms_drivers(drm)


def userspace_packages(version):
    """Installed packages of NVIDIA's user space at VERSION, e.g.
    nvidia-gl-G07, nvidia-gl-G07-32bit, nvidia-modprobe."""
    text = helper.output(["rpm", "-qa", "--qf", "%{NAME} %{VERSION}\n"])
    names = set()
    for line in text.splitlines():
        parts = line.split()
        if (len(parts) == 2 and parts[1] == version
                and USERSPACE.fullmatch(parts[0])
                and not NOT_USERSPACE.fullmatch(parts[0])):
            names.add(parts[0])
    return sorted(names)


def align(found):
    """Root only: NVIDIA's user space to the version of the boot kernel's
    module (FOUND from mismatch()). The module decides whether the next
    start has graphics; NVIDIA's repo keeps older versions."""
    names = userspace_packages(found["userspace"])
    if not names:
        raise helper.Fail("no NVIDIA user space packages found")
    helper.say(f"NVIDIA: module {found['module']} for {found['kernel']}, "
               f"user space {found['userspace']}: installing the user space "
               f"{found['module']}")
    rc = helper.run(zypper.ZYPPER_IN + ["--oldpackage"]
                    + [f"{n}={found['module']}" for n in names], check=False)
    if rc not in zypper.OK:
        raise helper.Fail("NVIDIA's user space {version} could not be "
                          "installed (zypper exit code {rc})",
                          version=found["module"], rc=rc)
    # The firmware of the new version must reach the initrd of the kernel
    helper.run(["dracut", "--force", "--kver", found["kernel"]])
