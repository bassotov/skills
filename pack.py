#!/usr/bin/env python3
"""A skill as a zip, to upload to Claude or to attach to a chat that cannot reach GitHub.

    python3 pack.py wrapped      dist/wrapped.zip

The folder of the skill is at the top of the zip, named like the skill, as Claude wants it
(claude.com/docs/skills/how-to). README pictures and whatever the scripts made stay out.
"""

import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LEFT_OUT = re.compile(r"(^|/)(\.[^/]+|__pycache__|[^/]+\.pyc)(/|$)|^docs/|^examples/[^/]+/(site|share|check)/|^examples/[^/]+/looks\.")
# What Claude refuses: 1,024 characters of description.
LONGEST = 1024


def main():
    if len(sys.argv) != 2 or not (ROOT / sys.argv[1] / "SKILL.md").exists():
        sys.exit(__doc__)
    skill = ROOT / sys.argv[1]
    head = (skill / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    name = re.search(r"^name: *(\S+)", head, re.M)[1]
    about = " ".join(re.search(r"^description: *(?:>-?)?(.*?)(?=^\w+:|\Z)", head, re.M | re.S)[1].split())
    if name != skill.name:
        sys.exit(f"SKILL.md says its name is {name}, the folder is {skill.name}. They have to match")
    if len(about) > LONGEST:
        sys.exit(f"The description has {len(about)} characters, {LONGEST} is the most")
    files = [file for file in sorted(skill.rglob("*")) if file.is_file() and not LEFT_OUT.search(file.relative_to(skill).as_posix())]
    out = ROOT / "dist" / f"{name}.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as packed:
        for file in files:
            packed.write(file, file.relative_to(ROOT).as_posix())
        packed.write(ROOT / "LICENSE", f"{name}/LICENSE")
    print(f"{out} ({out.stat().st_size // 1024} KB, {len(files) + 1} files)")


if __name__ == "__main__":
    main()
