"""hub lot: the lot in progress in the Brain, read only."""

from __future__ import annotations

import argparse

from .. import brain
from ..messages import t


def _show(name: str, item: brain.Item) -> None:
    print(f"{name:<12} {item.title}  [{item.id}]")


def cmd_lot(args: argparse.Namespace) -> int:
    lot = brain.current()
    if lot is None:
        print(t("no lot in progress: no Brain found from this folder, or nothing open in it"))
        return 1
    print(f"{t('project'):<12} {lot.project}")
    if lot.wave:
        _show(t("wave"), lot.wave)
    if lot.branch:
        _show(t("this branch"), lot.branch)
    for item in lot.doing:
        if not lot.branch or item.id != lot.branch.id:
            _show(t("in progress"), item)
    return 0


def register(sub) -> None:
    p = sub.add_parser("lot", help="show the lot in progress in the Brain; reads its files, writes nothing")
    p.set_defaults(run=cmd_lot)
