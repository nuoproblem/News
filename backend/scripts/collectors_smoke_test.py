"""采集器 smoke test，不调用 LLM。"""

import asyncio
import logging
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parents[2]
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.collectors.registry import get_all_collectors


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


async def run() -> int:
    collectors = get_all_collectors()
    total = 0

    print("collectors:", ", ".join(c.name for c in collectors))
    for collector in collectors:
        try:
            items = await collector.collect()
            count = len(items)
            total += count
            print(f"{collector.name}: {count}")
        except Exception as exc:
            print(f"{collector.name}: ERROR {exc}")

    print(f"total: {total}")
    return 0


def main() -> None:
    raise SystemExit(asyncio.run(run()))


if __name__ == "__main__":
    main()
