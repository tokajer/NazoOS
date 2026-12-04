# SPDX-FileCopyrightText: 2026 The NazoOS Contributors
# SPDX-License-Identifier: GPL-3.0-or-later
"""Extended signing keys: replace a trusted key in rpm when NazoOS ships a
version of it that expires later (ADR 0031 addendum).

rpm 4.20 ignores "rpm --import" of a key it already has (same id, rc 0,
old expiry stays), so an extension only reaches rpm by removing the old
key first. Only keys that are already trusted are touched: an opt-in
repo's key still counts only once the user adds the repo."""

import os
import re
import tempfile
from pathlib import Path

from . import helper

# Shipped by nazoos-welcome: keys of the opt-in repos (Packman, NVIDIA),
# pinned by .github/workflows/rpm-key.yml
REPO_KEYS = Path("/usr/share/nazoos-welcome/repo-keys")
# Shipped by nazoos-tweaks: our OBS key (ADR 0017); the file name keeps
# its release when the key is extended
OWN_KEYS = Path("/usr/lib/rpm/gnupg/keys")
SHIPPED = ((REPO_KEYS, "*.asc"), (OWN_KEYS, "gpg-pubkey-a686e7d6-*.asc"))


def shipped_keys():
    return [f for directory, pattern in SHIPPED
            for f in sorted(directory.glob(pattern))]


def parse_colons(colons):
    """(fingerprint, expiry) of the only primary key in gpg --with-colons
    output; expiry is a Unix time or None (never expires). None if there
    is not exactly one primary key."""
    keys, expiry, want_fpr = [], None, False
    for line in colons.splitlines():
        fields = line.split(":")
        if fields[0] == "pub":
            expiry = int(fields[6]) if len(fields) > 6 and fields[6] else None
            want_fpr = True
        elif fields[0] == "fpr" and want_fpr and len(fields) > 9:
            keys.append((fields[9], expiry))
            want_fpr = False
    return keys[0] if len(keys) == 1 else None


def key_info(path):
    """parse_colons() of the key file PATH, read by gpg in a throwaway
    homedir (gpg would create /root/.gnupg otherwise)."""
    with tempfile.TemporaryDirectory() as home:
        return parse_colons(helper.output(
            ["gpg", "--batch", "--homedir", home, "--show-keys",
             "--with-colons", str(path)]))


def installed(fingerprint):
    """(NVR, armored key) of the rpm keys with this fingerprint's id."""
    short = fingerprint[-8:].lower()
    # Not installed: rpm prints "package gpg-pubkey-<id> is not
    # installed" on stdout, so only whole NVR lines count
    nvr_line = re.compile(rf"gpg-pubkey-{short}-[0-9a-f]+")
    nvrs = [line for line in helper.output(
        ["rpm", "-q", "--qf", "%{NVR}\n", f"gpg-pubkey-{short}"]
    ).splitlines() if nvr_line.fullmatch(line)]
    return [(nvr, helper.output(["rpm", "-q", "--qf", "%{DESCRIPTION}",
                                 nvr]))
            for nvr in nvrs]


def later(new, old):
    """Expiry NEW is later than OLD (None = never expires)."""
    return old is not None and (new is None or new > old)


def _replace(nvr, old_text, path, tmp):
    helper.run(["rpm", "-e", nvr])
    try:
        helper.run(["rpm", "--import", str(path)])
    except helper.Fail:
        # Never leave the repo without its key: put the old one back
        old = os.path.join(tmp, "old.asc")
        with open(old, "w") as f:
            f.write(old_text)
        helper.run(["rpm", "--import", old], check=False)
        raise


def refresh_one(path, say=helper.say):
    """Replace the trusted key of the file PATH if PATH expires later.
    True if replaced. Errors are only logged: a broken key file must not
    stop an update."""
    try:
        shipped = key_info(path)
        if shipped is None:
            say(f"Note: {path} is not exactly one key, skipped")
            return False
        fpr, expiry = shipped
        with tempfile.TemporaryDirectory() as tmp:
            for nvr, text in installed(fpr):
                old_file = os.path.join(tmp, "installed.asc")
                with open(old_file, "w") as f:
                    f.write(text)
                current = key_info(old_file)
                if current is None or current[0] != fpr:
                    continue
                if not later(expiry, current[1]):
                    return False
                _replace(nvr, text, path, tmp)
                say(f"Replaced the signing key {fpr[-16:]} with the "
                    f"extended version from {path}")
                return True
    except (helper.Fail, OSError, ValueError) as e:
        say(f"Note: the key {path} could not be refreshed: {e}")
    return False


def refresh_shipped(say=helper.say):
    """refresh_one() for every key NazoOS ships. Runs before a zypper
    refresh: libzypp then sees the extended key as trusted."""
    for path in shipped_keys():
        refresh_one(path, say)
