"""Rebuild checked MP4s using fixed fixtures in an isolated output directory."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import json
from evaluate import HERE, read_checked

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", type=Path, default=HERE.parent)
    parser.add_argument("--out", type=Path, default=HERE.parent/"Replayed")
    args = parser.parse_args()
    root, out = args.assets.resolve(), args.out.resolve()
    if out == HERE or HERE in out.parents or out == root:
        parser.error("Choose an output directory outside the source and asset roots")
    read_checked(root)
    work = out/"Runtime"
    work.mkdir(parents=True, exist_ok=True)
    for name in json.loads((HERE / "assets.json").read_text()):
        if not name.startswith("Runtime/"):
            continue
        dest = out / name
        if not dest.exists():
            dest.symlink_to(root/name)
        elif dest.resolve() != (root/name).resolve():
            raise ValueError(f"Will not overwrite unrelated file {dest}")
    for source in (HERE/"video").iterdir():
        if source.is_file():
            shutil.copyfile(source, work/source.name)
    for helper in ("backend.py", "review_fonts.py"):
        shutil.copyfile(HERE / helper, work / helper)
    for program in ["review.py","checked-verify.py"]:
        subprocess.run([sys.executable,"-B",str(work/program)],check=True)
    if (root/"SOURCES.txt").is_file():
        shutil.copyfile(root/"SOURCES.txt",out/"SOURCES.txt")

if __name__ == "__main__":
    main()
