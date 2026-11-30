#!/usr/bin/env python3
"""Installs or updates Trooper's Coordinator Skills (agent-coordinator and project-handoff).

Run from a local clone (bundles templates/ into each skill, matching the release zips):

    python scripts/install.py                           # installs to ~/.gemini/config/skills/
    python scripts/install.py --project path/to/repo    # installs to <repo>/.agents/skills/
    python scripts/install.py --dest path/to/skills     # custom skills folder

Or download straight from GitHub Releases (no clone needed, or to grab the latest release):

    python scripts/install.py --from-github
    python scripts/install.py --from-github --version v1.8.0

Add --dry-run to preview what would be installed without writing anything.
Only uses the Python standard library (Python 3.9+).
"""
import argparse
import io
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

REPO = "Trooper-code/Trooper-s-Coordinator-Skills"
ALL_SKILLS = ("agent-coordinator", "project-handoff")


def default_dest(project: str | None, dest: str | None) -> Path:
    if dest:
        return Path(dest).expanduser().resolve()
    if project:
        return (Path(project).expanduser().resolve() / ".agents" / "skills")
    return (Path.home() / ".gemini" / "config" / "skills").resolve()


def find_local_repo() -> Path | None:
    """Returns the repo root if this script lives inside a clone with skills/ and templates/."""
    candidate = Path(__file__).resolve().parent.parent
    if (candidate / "skills").is_dir() and (candidate / "templates").is_dir():
        return candidate
    return None


def release_zip_url(skill: str, version: str | None) -> str:
    if version:
        tag = version if version.startswith("v") else f"v{version}"
        return f"https://github.com/{REPO}/releases/download/{tag}/{skill}.zip"
    return f"https://github.com/{REPO}/releases/latest/download/{skill}.zip"


def safe_extract_zip(zf: zipfile.ZipFile, dest: Path) -> None:
    """Extracts a zip while blocking path-traversal entries (zip-slip)."""
    dest_resolved = dest.resolve()
    for info in zf.infolist():
        target = (dest_resolved / info.filename).resolve()
        if not target.is_relative_to(dest_resolved):
            raise ValueError(f"Unsafe zip entry outside target directory: {info.filename}")
    zf.extractall(dest_resolved)


def replace_dir(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def install_from_local(repo: Path, skill: str, target_dir: Path, dry_run: bool) -> None:
    src_skill = repo / "skills" / skill
    src_templates = repo / "templates"
    if not src_skill.is_dir():
        raise FileNotFoundError(f"Skill folder not found: {src_skill}")
    dst = target_dir / skill
    action = "Would install" if dry_run else "Installed"
    if not dry_run:
        with tempfile.TemporaryDirectory() as tmp:
            staged = Path(tmp) / skill
            shutil.copytree(src_skill, staged)
            staged_templates = staged / "templates"
            if staged_templates.exists():
                shutil.rmtree(staged_templates)
            shutil.copytree(src_templates, staged_templates)
            replace_dir(staged, dst)
    print(f"{action} {skill} -> {dst} (from local clone: {repo})")


def install_from_zip_bytes(data: bytes, skill: str, target_dir: Path, source_label: str, dry_run: bool) -> None:
    dst = target_dir / skill
    action = "Would install" if dry_run else "Installed"
    with tempfile.TemporaryDirectory() as tmp:
        stage_root = Path(tmp)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            safe_extract_zip(zf, stage_root)
        extracted = stage_root / skill
        if not extracted.is_dir() or not (extracted / "SKILL.md").is_file():
            raise ValueError(f"Zip from {source_label} did not contain expected '{skill}/SKILL.md'.")
        if not dry_run:
            replace_dir(extracted, dst)
    print(f"{action} {skill} -> {dst} (from {source_label})")


def install_from_github(skill: str, version: str | None, target_dir: Path, dry_run: bool) -> None:
    url = release_zip_url(skill, version)
    if dry_run:
        print(f"Would download and install {skill} -> {target_dir / skill} (from {url})")
        return
    req = urllib.request.Request(url, headers={"User-Agent": "Trooper-Coordinator-Skills-Installer"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Download failed ({e.code}) for {url}. Check the version tag or your connection.") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Could not reach GitHub ({e.reason}). Check your internet connection.") from e
    install_from_zip_bytes(data, skill, target_dir, url, dry_run=False)


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Install or update Trooper's Coordinator Skills (with templates bundled)."
    )
    target = p.add_mutually_exclusive_group()
    target.add_argument(
        "--project",
        help="Install into <project>/.agents/skills/ instead of global ~/.gemini/config/skills/.",
    )
    target.add_argument(
        "--dest",
        help="Install into a custom skills directory.",
    )
    p.add_argument(
        "--skill",
        action="append",
        choices=ALL_SKILLS,
        help="Install only the named skill (repeatable; default installs both).",
    )
    p.add_argument(
        "--from-github",
        action="store_true",
        help="Download release zips from GitHub instead of copying from the local clone.",
    )
    p.add_argument(
        "--version",
        help="Release tag to download with --from-github (e.g. v1.8.0; default: latest).",
    )
    p.add_argument(
        "--zip-file",
        help="Install a single skill from a local .zip file (requires --skill).",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be installed without modifying any files.",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    skills = list(dict.fromkeys(args.skill)) if args.skill else list(ALL_SKILLS)
    dest = default_dest(args.project, args.dest)

    if args.zip_file:
        if len(skills) != 1:
            print("Error: --zip-file installs one skill at a time; pass --skill <name>.", file=sys.stderr)
            return 1
        zip_path = Path(args.zip_file).expanduser().resolve()
        if not zip_path.is_file():
            print(f"Error: zip file not found: {zip_path}", file=sys.stderr)
            return 1
        try:
            install_from_zip_bytes(zip_path.read_bytes(), skills[0], dest, str(zip_path), dry_run=args.dry_run)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        return 0

    local_repo = None if args.from_github else find_local_repo()
    if args.version and not args.from_github and local_repo is not None:
        args.from_github = True
        local_repo = None

    try:
        for skill in skills:
            if local_repo is not None:
                install_from_local(local_repo, skill, dest, dry_run=args.dry_run)
            else:
                install_from_github(skill, args.version, dest, dry_run=args.dry_run)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    if not args.dry_run:
        print(f"Done. Skills ready in {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
