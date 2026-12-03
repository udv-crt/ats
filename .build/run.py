"""Собирает все ноутбуки курса."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import part1
import part1b
import part2

BUILDERS = [
    part1.nb00,
    part1.nb01,
    part1.nb02,
    part1b.nb03,
    part1b.nb04,
    part2.nb05,
    part2.nb06,
    part2.nb07,
]


def main():
    only = sys.argv[1:] or None
    print("Собираю ноутбуки:")
    for builder in BUILDERS:
        if only and builder.__name__ not in only:
            continue
        builder()


if __name__ == "__main__":
    main()
