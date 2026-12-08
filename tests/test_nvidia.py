# SPDX-FileCopyrightText: 2026 The NazoOS Contributors
# SPDX-License-Identifier: GPL-3.0-or-later
"""nazoos_common.nvidia: module vs. user space, KMS, alignment (ADR 0039)."""

import os

import pytest

from nazoos_common import helper, kernelstate, nvidia, proc

# conftest.no_nvidia replaces it for every test; the real one, from import
USERSPACE_VERSION = nvidia.userspace_version

# The 2026-12-08 case: kmp-nazoos 620.70.06, user space 620.73.04
RPM_QA = """\
nvidia-common-G07 620.73.04
nvidia-gl-G07 620.73.04
nvidia-gl-G07-32bit 620.73.04
nvidia-video-G07 620.73.04
nvidia-compute-utils-G07 620.73.04
nvidia-modprobe 620.73.04
nvidia-userspace-meta-G07 620.73.04
nvidia-open-driver-G07-signed-kmp-meta 620.85.02
nvidia-open-driver-G07-signed-kmp-longterm 620.73.04_k6.18.66_1
libnvidia-egl-wayland1 1.1.20
kernel-nazoos 7.3.7
"""


def fake_out(monkeypatch, answers):
    """proc.out answers by the first command word that contains a key
    (modinfo comes with its path)."""
    def out(cmd, timeout=30):
        for key, text in answers.items():
            if any(key in word for word in cmd):
                return text
        return ""
    monkeypatch.setattr(proc, "out", out)


def test_userspace_version_reads_the_installed_common_package(monkeypatch):
    fake_out(monkeypatch, {"rpm": "nvidia-common-G07 620.73.04\n"
                                  "package nvidia-common-G06 is not "
                                  "installed\n"})
    assert USERSPACE_VERSION() == "620.73.04"


def test_userspace_version_none_without_driver(monkeypatch):
    fake_out(monkeypatch, {"rpm": "package nvidia-common-G07 is not "
                                  "installed\npackage nvidia-common-G06 "
                                  "is not installed\n"})
    assert USERSPACE_VERSION() is None


def test_modinfo_outside_the_user_path(monkeypatch):
    monkeypatch.setattr(nvidia.shutil, "which", lambda name: None)
    assert nvidia.modinfo() == "/usr/sbin/modinfo"


def test_module_version(monkeypatch):
    fake_out(monkeypatch, {"modinfo": "620.70.06\n"})
    assert nvidia.module_version("7.3.7-1-nazoos") == "620.70.06"
    fake_out(monkeypatch, {})
    assert nvidia.module_version("7.3.5-1-nazoos") is None


@pytest.mark.parametrize("module, expected", [
    ("620.70.06", {"kernel": "7.3.7-1-nazoos", "module": "620.70.06",
                   "userspace": "620.73.04"}),
    ("620.73.04", None),   # same version
    (None, None),          # no module for the kernel: another finding
])
def test_mismatch(monkeypatch, module, expected):
    monkeypatch.setattr(nvidia, "userspace_version", lambda: "620.73.04")
    monkeypatch.setattr(nvidia, "module_version", lambda kver: module)
    monkeypatch.setattr(nvidia, "boot_kernel", lambda: "7.3.7-1-nazoos")
    assert nvidia.mismatch() == expected


def test_no_mismatch_without_user_space(monkeypatch):
    monkeypatch.setattr(nvidia, "module_version", lambda kver: "620.70.06")
    assert nvidia.mismatch("7.3.7-1-nazoos") is None


def test_boot_kernel_follows_the_preferred_flavor(monkeypatch, tmp_path):
    for name in ("vmlinuz-7.3.5-1-nazoos", "vmlinuz-7.3.7-1-nazoos",
                 "vmlinuz-7.3.6-1-default"):
        (tmp_path / name).touch()
    prefer = tmp_path / "kernel-prefer"
    monkeypatch.setattr(kernelstate, "PREFER", prefer)
    assert nvidia.boot_kernel(tmp_path) == "7.3.6-1-default"
    prefer.touch()
    assert nvidia.boot_kernel(tmp_path) == "7.3.7-1-nazoos"


def test_boot_kernel_falls_back_to_the_running_one(monkeypatch, tmp_path):
    monkeypatch.setattr(kernelstate, "PREFER", tmp_path / "none")
    assert nvidia.boot_kernel(tmp_path) == os.uname().release


def pci(root, name, vendor, cls):
    d = root / name
    d.mkdir(parents=True)
    (d / "vendor").write_text(vendor + "\n")
    (d / "class").write_text(cls + "\n")


def card(drm, name, driver):
    d = drm / name / "device"
    d.mkdir(parents=True)
    os.symlink(f"../../../bus/platform/drivers/{driver}", d / "driver")


@pytest.fixture
def sysfs(tmp_path, monkeypatch):
    devices, drm = tmp_path / "pci", tmp_path / "drm"
    pci(devices, "0000:00:02.0", "0x8086", "0x030000")
    pci(devices, "0000:01:00.0", "0x10de", "0x030000")
    drm.mkdir()
    monkeypatch.setattr(nvidia, "userspace_version", lambda: "620.73.04")
    return devices, drm


def test_kms_missing_on_the_firmware_framebuffer(sysfs):
    devices, drm = sysfs
    card(drm, "card0", "efi-framebuffer")
    (drm / "card0-Unknown-1").mkdir()
    assert nvidia.kms_drivers(drm) == ["efi-framebuffer"]
    assert nvidia.kms_missing(devices, drm) is True


def test_kms_active_with_nvidia_drm(sysfs):
    devices, drm = sysfs
    card(drm, "card0", "i915")
    card(drm, "card1", "nvidia")
    assert nvidia.kms_missing(devices, drm) is False


def test_kms_not_missing_without_nvidia_gpu(tmp_path, monkeypatch):
    devices, drm = tmp_path / "pci", tmp_path / "drm"
    pci(devices, "0000:03:00.0", "0x1002", "0x030000")
    card(drm, "card0", "amdgpu")
    monkeypatch.setattr(nvidia, "userspace_version", lambda: "620.73.04")
    assert nvidia.kms_missing(devices, drm) is False


def test_kms_not_missing_without_driver(sysfs, monkeypatch):
    # nouveau on purpose: NVIDIA's driver is not installed
    devices, drm = sysfs
    card(drm, "card0", "nouveau")
    monkeypatch.setattr(nvidia, "userspace_version", lambda: None)
    assert nvidia.kms_missing(devices, drm) is False


def test_userspace_packages_leave_modules_and_other_versions(fake_root):
    fake_root.out = lambda cmd: RPM_QA
    assert nvidia.userspace_packages("620.73.04") == [
        "nvidia-common-G07", "nvidia-compute-utils-G07", "nvidia-gl-G07",
        "nvidia-gl-G07-32bit", "nvidia-modprobe",
        "nvidia-userspace-meta-G07", "nvidia-video-G07"]


FOUND = {"kernel": "7.3.7-1-nazoos", "module": "620.70.06",
         "userspace": "620.73.04"}


def test_align_installs_the_module_version(fake_root):
    fake_root.out = lambda cmd: RPM_QA
    nvidia.align(FOUND)
    install, dracut = fake_root.calls
    assert "--oldpackage" in install
    assert "nvidia-gl-G07-32bit=620.70.06" in install
    assert not any("kmp" in a for a in install)
    assert dracut == ["dracut", "--force", "--kver", "7.3.7-1-nazoos"]


def test_align_fails_when_zypper_cannot(fake_root):
    fake_root.out = lambda cmd: RPM_QA
    fake_root.rc = {"zypper": 104}
    with pytest.raises(helper.Fail):
        nvidia.align(FOUND)
    assert len(fake_root.calls) == 1   # no dracut


def test_align_fails_without_packages(fake_root):
    with pytest.raises(helper.Fail):
        nvidia.align(FOUND)
    assert fake_root.calls == []
