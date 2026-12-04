# SPDX-FileCopyrightText: 2026 The NazoOS Contributors
# SPDX-License-Identifier: GPL-3.0-or-later
"""rpmkeys: replacing a trusted key with its extended version."""

import pytest

from nazoos_common import rpmkeys
from nazoos_update.root import check, update

FPR = "F8875B880D518B6B8C530D1345A1D0671ABD1AFB"
NVR = "gpg-pubkey-1abd1afb-6a8ca4b7"
# gpg --show-keys --with-colons of a test key (2026-12-04, gpg 2.5)
COLONS = """\
pub:u:2048:1:D651B407F8B387DC:1796367037:1861959600::u:::scSC::::::23::0:
fpr:::::::::E9AF23A075944C572178A29BD651B407F8B387DC:
uid:u::::1796367039::531F78EF29C64193253D34BEFB1E2049F5A4A492::Test <t@example.invalid>::::::::::0:
"""


def test_parse_colons_reads_fingerprint_and_expiry():
    assert rpmkeys.parse_colons(COLONS) == (
        "E9AF23A075944C572178A29BD651B407F8B387DC", 1861959600)


def test_parse_colons_key_without_expiry():
    no_expiry = COLONS.replace(":1861959600:", "::")
    assert rpmkeys.parse_colons(no_expiry)[1] is None


def test_parse_colons_skips_subkey_fingerprints():
    sub = COLONS + "sub:u:2048:1:AAAA:1796367037::::::e::::::23:\n" \
        "fpr:::::::::0000000000000000000000000000000000000000:\n"
    assert rpmkeys.parse_colons(sub)[0].startswith("E9AF")


@pytest.mark.parametrize("text", ["", COLONS + COLONS])
def test_parse_colons_wants_exactly_one_key(text):
    assert rpmkeys.parse_colons(text) is None


@pytest.mark.parametrize("new, old, expected", [
    (200, 100, True), (100, 100, False), (50, 100, False),
    (None, 100, True), (100, None, False), (None, None, False)])
def test_later(new, old, expected):
    assert rpmkeys.later(new, old) is expected


@pytest.fixture
def keys(monkeypatch, fake_root, tmp_path):
    """Key files hold "fingerprint expiry" instead of armored keys;
    fake_root.out answers rpm's queries from STORED (the key in rpm)."""
    stored = {"text": f"{FPR} 100"}

    def key_info(path):
        fpr, expiry = open(path).read().split()
        return fpr, None if expiry == "never" else int(expiry)

    def out(cmd):
        if "%{NVR}\n" in cmd:
            return f"{NVR}\n" if stored["text"] else \
                f"package {cmd[-1]} is not installed\n"
        return stored["text"]

    monkeypatch.setattr(rpmkeys, "key_info", key_info)
    fake_root.out = out
    shipped = tmp_path / "packman.asc"
    shipped.write_text(f"{FPR} 200")
    return fake_root, shipped, stored


def test_extended_key_replaces_the_old_one(keys):
    fake, shipped, _ = keys
    assert rpmkeys.refresh_one(shipped) is True
    assert fake.calls == [["rpm", "-e", NVR],
                          ["rpm", "--import", str(shipped)]]


def test_same_expiry_changes_nothing(keys):
    fake, shipped, _ = keys
    shipped.write_text(f"{FPR} 100")
    assert rpmkeys.refresh_one(shipped) is False
    assert fake.calls == []


def test_key_not_trusted_yet_stays_out(keys):
    # opt-in (ADR 0031): rpm's "is not installed" line is no NVR
    fake, shipped, stored = keys
    stored["text"] = ""
    assert rpmkeys.refresh_one(shipped) is False
    assert fake.calls == []


def test_other_fingerprint_with_the_same_short_id_is_left_alone(keys):
    fake, shipped, stored = keys
    stored["text"] = "0000000000000000000000000000000000001ABD1AFB 100"
    assert rpmkeys.refresh_one(shipped) is False
    assert fake.calls == []


def test_failed_import_puts_the_old_key_back(keys):
    fake, shipped, _ = keys
    fake.rc = lambda cmd: 1 if str(shipped) in cmd else 0
    lines = []
    assert rpmkeys.refresh_one(shipped, lines.append) is False
    assert fake.calls[0] == ["rpm", "-e", NVR]
    assert fake.calls[-1][:2] == ["rpm", "--import"]
    assert fake.calls[-1][2] != str(shipped)
    assert "could not be refreshed" in lines[-1]


def test_broken_key_file_is_skipped(keys, monkeypatch):
    fake, shipped, _ = keys
    monkeypatch.setattr(rpmkeys, "key_info", lambda path: None)
    lines = []
    assert rpmkeys.refresh_one(shipped, lines.append) is False
    assert fake.calls == [] and "skipped" in lines[0]


def test_refresh_shipped_walks_every_shipped_file(monkeypatch, tmp_path):
    (tmp_path / "a.asc").write_text("")
    (tmp_path / "b.asc").write_text("")
    (tmp_path / "gpg-pubkey-a686e7d6-6ac40415.asc").write_text("")
    monkeypatch.setattr(rpmkeys, "SHIPPED", (
        (tmp_path, "[ab].asc"), (tmp_path, "gpg-pubkey-a686e7d6-*.asc")))
    seen = []
    monkeypatch.setattr(rpmkeys, "refresh_one",
                        lambda path, say: seen.append(path.name))
    rpmkeys.refresh_shipped()
    assert seen == ["a.asc", "b.asc", "gpg-pubkey-a686e7d6-6ac40415.asc"]


class Stop(Exception):
    pass


def _record(monkeypatch, module, order):
    monkeypatch.setattr(rpmkeys, "refresh_shipped",
                        lambda: order.append("keys"))

    def refresh(cmd, *args, **kw):
        order.append(cmd[-1])
        raise Stop

    monkeypatch.setattr(module, "capture" if module is check else "run",
                        refresh)


def test_check_refreshes_keys_before_zypper(monkeypatch):
    order = []
    _record(monkeypatch, check, order)
    with pytest.raises(Stop):
        check.check()
    assert order == ["keys", "refresh"]


def test_update_refreshes_keys_before_zypper(monkeypatch):
    order = []
    _record(monkeypatch, update, order)
    with pytest.raises(Stop):
        update.update([])
    assert order == ["keys", "refresh"]
