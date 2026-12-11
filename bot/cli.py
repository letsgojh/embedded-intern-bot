"""python -m bot run [--dry-run] [--seed]"""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path

from bot.config import load_settings
from bot.http import Http
from bot.notify.console import ConsoleNotifier
from bot.notify.discord import DiscordNotifier
from bot.runner import run


def _truthy(v: str | None) -> bool:
    return (v or "").strip().lower() in {"1", "true", "yes", "on"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m bot")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="한 번 수집하고 알림을 보낸다")
    r.add_argument("--dry-run", action="store_true", help="디스코드 대신 콘솔 출력, 상태 저장 안 함")
    r.add_argument("--seed", action="store_true", help="알림 없이 seen만 채움")
    r.add_argument("--config", default="config", type=Path)
    r.add_argument("--state-dir", default="data", type=Path)
    r.add_argument("--only", action="append", default=[], help="이 이름의 출처만 실행 (여러 번 가능)")
    r.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)  # httpx 로그에는 웹후크 URL이 찍히므로 끈다

    dry_run = args.dry_run or _truthy(os.environ.get("DRY_RUN"))
    seed = args.seed or _truthy(os.environ.get("SEED_MODE"))
    settings = load_settings(args.config)
    if args.only:
        settings.sources = [s for s in settings.sources if s.name in args.only]

    async def _main() -> int:
        async with Http(min_interval=settings.min_interval_seconds) as http:
            if dry_run:
                notifier = ConsoleNotifier()
            else:
                hooks = {c: os.environ.get(f"DISCORD_WEBHOOK_{c.upper()}") or None
                         for c in ("intern", "activity", "deadline", "log")}
                notifier = DiscordNotifier(hooks, http)
            summary = await run(
                settings, state_dir=args.state_dir, notifier=notifier, keywords_path=args.config / "keywords.yaml",
                dry_run=dry_run, seed=seed, http=http,
            )
        if summary.disabled:
            print("비활성 출처:", file=sys.stderr)
            for name, reason in summary.disabled:
                print(f"  - {name}: {reason}", file=sys.stderr)
        return 0

    return asyncio.run(_main())
