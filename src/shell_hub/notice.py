"""A notification of the desktop, with what the system already has."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

# Windows shows a notification only for a program it knows: Windows PowerShell, which every Windows has, is one.
# The words come through the environment, so that nothing in them can be taken for code.
TOAST = r"""
$ErrorActionPreference = 'Stop'
$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$null = [Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime]
$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent('ToastText02')
$lines = $xml.GetElementsByTagName('text')
$null = $lines.Item(0).AppendChild($xml.CreateTextNode($env:HUB_NOTICE_TITLE))
$null = $lines.Item(1).AppendChild($xml.CreateTextNode($env:HUB_NOTICE_TEXT))
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show($toast)
"""


def notify(title: str, text: str) -> subprocess.Popen[bytes] | None:
    """Show it, without waiting. None when this system has nothing for it: the caller still has the bell."""
    if sys.platform == "win32":
        command = [shutil.which("powershell") or "powershell", "-NoProfile", "-NonInteractive", "-Command", TOAST]
        flags = subprocess.CREATE_NO_WINDOW
    elif found := shutil.which("notify-send"):
        command, flags = [found, "--app-name=hub", "--", title, text], 0
    else:
        return None
    try:
        return subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={**os.environ, "HUB_NOTICE_TITLE": title, "HUB_NOTICE_TEXT": text}, creationflags=flags)
    except OSError:
        return None
