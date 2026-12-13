"""Write the post as DEV takes it: every repo-relative image and the cover as an absolute URL.

    py tools/dev_post.py

devpost/post.md keeps repo paths, so the claims check and a local preview read the files
themselves. DEV can only show an image it can fetch, so this writes devpost/dev-post.md with each
path turned into a raw.githubusercontent.com URL pinned to the commit on origin/main, then fetches
every URL and refuses to finish if one does not answer 200. Commit and push first: an image that
is only on this disk has no URL yet.
"""
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "JonathanSolvesProblems/glasscreen"
SRC, OUT = ROOT / "devpost" / "post.md", ROOT / "devpost" / "dev-post.md"


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout.strip()


def main() -> int:
    git("fetch", "-q", "origin", "main")
    sha = git("rev-parse", "origin/main")
    base = f"https://raw.githubusercontent.com/{REPO}/{sha}/"
    text = SRC.read_text(encoding="utf-8")
    paths: list[str] = []

    def absolute(path: str) -> str:
        if re.match(r"https?://", path):
            return path
        if not (ROOT / path).exists():
            raise SystemExit(f"{path} is not in the repo")
        paths.append(path)
        return base + path

    text = re.sub(r"(!\[[^\]]*\]\()([^)\s]+)(\))", lambda m: m.group(1) + absolute(m.group(2)) + m.group(3), text)
    text = re.sub(r"^(cover_image: )(\S+)$", lambda m: m.group(1) + absolute(m.group(2)), text, flags=re.M)

    bad = []
    for p in dict.fromkeys(paths):
        if subprocess.run(["git", "-C", str(ROOT), "diff", "--quiet", "origin/main", "--", p]).returncode:
            bad.append(f"{p}: differs from origin/main (commit and push it)")
            continue
        try:
            with urllib.request.urlopen(urllib.request.Request(base + p, method="HEAD"), timeout=20) as r:
                if r.status != 200:
                    bad.append(f"{p}: {r.status}")
        except Exception as e:  # noqa: BLE001 - any failure to fetch is a failure to show
            bad.append(f"{p}: {e}")
    if bad:
        print("\n".join(bad))
        return 1
    OUT.write_text(text, encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(set(paths))} images at {sha[:7]}, every one answered 200")
    return 0


if __name__ == "__main__":
    sys.exit(main())
