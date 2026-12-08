# SPDX-FileCopyrightText: 2026 The NazoOS Contributors
# SPDX-License-Identifier: GPL-3.0-or-later
"""Notifications of nazoos-update --notify: which ones, and sending."""

import os
import subprocess
import time

import pytest

from nazoos_update import notify, status

NOW = 1_000_000_000


def state(**kw):
    st = {"snapshot": "", "packages": [], "flatpaks": [], "count": 0,
          "needs_reboot": False, "error": "", "checked": NOW, "updated": 5,
          "last_ok": NOW}
    st.update(kw)
    return st


def keys(st, stable=False, welcome=False):
    return [i["key"] for i in notify.pending(st, NOW, stable, welcome)]


def test_snapshot_suppresses_everything_else():
    st = state(snapshot="42", count=3, needs_reboot=True, error="x")
    assert keys(st, True, True) == ["snapshot-42"]
    item = notify.pending(st, NOW, True, True)[0]
    assert item["urgency"] == "critical" and item["page"] == "rollback"


def test_reboot_key_uses_updated():
    assert keys(state(needs_reboot=True, updated=77)) == ["reboot-77"]


def test_stage2_ready_needs_both_flags():
    assert keys(state(), True, False) == []
    assert keys(state(), False, True) == []
    item = notify.pending(state(), NOW, True, True)[0]
    assert item["key"] == "kernel-stable"
    assert item["command"] == ["nazoos-welcome", "--page", "kernel"]
    assert item["remind"] == 7 * 24 * 3600


def test_conflict_suppresses_updates():
    st = state(count=2, error=status.ERROR_CONFLICT)
    assert keys(st) == [f"conflict-{NOW // notify.REMIND}"]


def test_updates_item():
    items = notify.pending(state(count=2), NOW, False, False)
    assert [i["key"] for i in items] == [
        f"updates-{notify._fingerprint(state())}"]


def test_error_only_after_grace():
    inside = state(error="offline", last_ok=NOW - notify.CHECK_GRACE)
    assert keys(inside) == []
    after = state(error="offline", last_ok=NOW - notify.CHECK_GRACE - 1)
    assert keys(after) == [f"error-{NOW // notify.REMIND}"]


@pytest.fixture
def sent(monkeypatch, tmp_path):
    monkeypatch.setattr(notify, "STATE", tmp_path)
    found = {"notify-send": True}
    monkeypatch.setattr(notify.shutil, "which",
                        lambda name: "/usr/bin/" + name
                        if found.get(name) else None)
    calls = []
    rc = {"systemd-run": 0}

    def run(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(
            cmd, rc.get(cmd[0], 0), stdout="", stderr="")

    monkeypatch.setattr(notify.subprocess, "run", run)
    return found, rc, calls


ITEM = notify._item("updates-abc", "t", "b", "a", "update")


def test_send_without_notify_send_saves_nothing(sent):
    found, _rc, calls = sent
    found["notify-send"] = False
    notify._send(ITEM)
    assert calls == [] and notify._load() == {}


def test_send_starts_own_unit_and_marks_seen(sent):
    _found, _rc, calls = sent
    notify._send(ITEM)
    assert "--unit=nazoos-update-notice-updates-abc.service" in calls[0]
    assert "--notify-one" in calls[0] and "updates-abc" in calls[0]
    assert "PartOf=graphical-session.target" in calls[0]
    assert "Requisite=graphical-session.target" in calls[0]
    assert "updates-abc" in notify._load()
    # Seen within its remind time: not started again
    notify._send(ITEM)
    assert len(calls) == 1


def test_send_failed_start_is_not_marked(sent):
    _found, rc, _calls = sent
    rc["systemd-run"] = 1
    notify._send(ITEM)
    assert notify._load() == {}


def test_save_drops_old_entries(monkeypatch, tmp_path):
    monkeypatch.setattr(notify, "STATE", tmp_path)
    now = int(time.time())
    notify._save({"old": now - 9 * 24 * 3600, "new": now - 3600})
    assert list(notify._load()) == ["new"]


def test_show_launches_on_open(monkeypatch):
    launched = []
    monkeypatch.setattr(notify, "_launch",
                        lambda cmd, token="": launched.append((cmd, token)))
    monkeypatch.setattr(
        notify.subprocess, "run",
        lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "open\n", ""))
    notify._show(ITEM)
    assert launched == [(["nazoos-update", "--page", "update"], "")]


def test_show_passes_the_activation_token(monkeypatch):
    launched = []
    monkeypatch.setattr(notify, "_launch",
                        lambda cmd, token="": launched.append(token))

    def run(cmd, **kw):
        fd = next(int(a.split("=")[1]) for a in cmd
                  if a.startswith("--activation-token-fd="))
        assert fd in kw["pass_fds"]
        os.write(fd, b"tok123\n")
        return subprocess.CompletedProcess(cmd, 0, "open\n", "")

    monkeypatch.setattr(notify, "_token_fd", lambda: True)
    monkeypatch.setattr(notify.subprocess, "run", run)
    notify._show(ITEM)
    assert launched == ["tok123"]


def test_show_without_token_option(monkeypatch):
    """libnotify 0.8.8 (Slowroll's base): no unknown option, no token."""
    launched, sent = [], []
    monkeypatch.setattr(notify, "_launch",
                        lambda cmd, token="": launched.append(token))

    def run(cmd, **kw):
        if cmd == ["notify-send", "--help"]:
            return subprocess.CompletedProcess(cmd, 0, "  --action=...\n", "")
        sent.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "open\n", "")

    monkeypatch.setattr(notify.subprocess, "run", run)
    notify._show(ITEM)
    assert not any(a.startswith("--activation-token-fd") for a in sent[0])
    assert launched == [""]


def test_token_fd_reads_the_help(monkeypatch):
    def run(cmd, **kw):
        return subprocess.CompletedProcess(
            cmd, 0, "  --activation-token-fd   File descriptor ...\n", "")
    monkeypatch.setattr(notify.subprocess, "run", run)
    assert notify._token_fd()


def test_launch_sets_the_token_in_the_unit(monkeypatch):
    calls = []
    monkeypatch.setattr(notify.shutil, "which", lambda name: "/bin/" + name)
    monkeypatch.setattr(notify.subprocess, "run",
                        lambda cmd, **kw: calls.append(cmd))
    notify._launch(["nazoos-update"], "tok123")
    notify._launch(["nazoos-update"])
    assert "--setenv=XDG_ACTIVATION_TOKEN=tok123" in calls[0]
    assert not any(a.startswith("--setenv") for a in calls[1])


def test_notify_one_ignores_a_gone_notification(monkeypatch):
    shown = []
    monkeypatch.setattr(notify, "_show", shown.append)
    monkeypatch.setattr(notify, "_pending_now", lambda: [ITEM])
    assert notify.notify_one("other") == 0 and shown == []
    assert notify.notify_one("updates-abc") == 0 and shown == [ITEM]


def test_key_error_notifies_at_once_and_opens_repair():
    # Last good check just now: inside the grace time
    st = state(error=status.ERROR_KEY,
               keys=[{"repo": "r", "fingerprint": "ABCDEF0123456789AB"}])
    assert keys(st) == ["key-abcdef0123456789"]
    assert keys(st, welcome=True) == keys(st)
    item = notify.pending(st, NOW, False, True)[0]
    assert item["command"] == ["nazoos-welcome", "--page", "repair"]
    assert notify.pending(st, NOW, False, False)[0]["page"] == "update"


def test_failed_source_gets_its_own_error_text():
    late = NOW - notify.CHECK_GRACE - 1
    plain = notify.pending(state(error="refresh", last_ok=late),
                           NOW, False, False)[0]
    named = notify.pending(state(error="refresh", last_ok=late,
                                 refresh_skipped=["Packman"]),
                           NOW, False, False)[0]
    assert plain["title"] == "Update check does not work"
    assert named["title"] == "A package source does not respond"
    assert "Packman" in named["body"]
    assert named["key"] == plain["key"]


def test_nvidia_kms_missing_opens_the_repair_page():
    items = notify.pending(state(count=2), NOW, False, True,
                           nvidia_kms=True, boot=123)
    item = items[0]
    assert item["key"] == "nvidia-kms-123"
    assert item["command"] == ["nazoos-welcome", "--page", "repair"]
    assert item["urgency"] == "critical"
    # The updates notification still comes, after it
    assert [i["key"].split("-")[0] for i in items[1:]] == ["updates"]


def test_nvidia_kms_needs_welcome():
    assert notify.pending(state(), NOW, False, False, nvidia_kms=True) == []
