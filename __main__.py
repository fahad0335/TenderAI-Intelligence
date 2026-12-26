"""Optional installer for an existing TenderAI project. Run with Python directly on the ZIP."""

import sys
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, is_zipfile


def install():
    project = Path.cwd().resolve()
    archive = Path(sys.argv[0]).resolve()
    modules = project / "modules"
    if not is_zipfile(archive):
        raise SystemExit("Use the .zip directly or run the extracted dashboard from the project root.")
    if not modules.is_dir() or not (project / "pyproject.toml").is_file():
        raise SystemExit("Open the existing TenderAI folder with modules and pyproject.toml first.")
    if modules.resolve() != modules:
        raise SystemExit("Use a project with a local modules folder.")
    added = 0
    skipped = []
    with ZipFile(archive) as bundle:
        for name in bundle.namelist():
            path = PurePosixPath(name)
            if (
                len(path.parts) < 3
                or path.parts[0] != "modules"
                or path.suffix not in {".py", ".md", ".json", ".css"}
            ):
                continue
            target = project.joinpath(*path.parts)
            if ".." in path.parts or not target.resolve().is_relative_to(modules):
                raise SystemExit("Unsafe archive path.")
            body = bundle.read(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                with target.open("xb") as f:
                    f.write(body)
                added += 1
            except FileExistsError:
                if target.read_bytes() != body and path.suffix != ".md":
                    skipped.append(name)
    print(f"Added {added} missing files. Existing files were preserved.")
    if skipped:
        print("Local versions kept. Run the tests before using the dashboard.")
        for path in skipped:
            print(" -", path)
    print("uv run python -m unittest modules.m09_dashboard.test_dashboard")
    print("uv run python -m modules.m09_dashboard.start")


if __name__ == "__main__":
    install()
