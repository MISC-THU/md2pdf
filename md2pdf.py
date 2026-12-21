#!/usr/bin/env python3
"""Convert trusted local Markdown to editable LaTeX and optionally PDF."""

import argparse
from collections.abc import Callable
import errno
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent
READER = (
    "markdown+pipe_tables+task_lists+lists_without_preceding_blankline"
    "+tex_math_single_backslash-raw_html-raw_tex"
    "+smart+autolink_bare_uris-subscript-superscript-yaml_metadata_block-pandoc_title_block"
)


def runtime() -> Path:
    if getattr(sys, "frozen", False):
        location = Path(sys.executable).parent
        if sys.platform == "darwin":
            location = location.parent / "Resources"
        return location / "runtime"
    return ROOT / "runtime"


def executable(name: str) -> Path:
    package = runtime()
    if package.is_dir() or getattr(sys, "frozen", False):
        folder = package if name == "pandoc" else package / "texlive/bin/native"
        binary = folder / (name + ".exe" if sys.platform == "win32" else name)
        if binary.is_file() and os.access(binary, os.X_OK):
            return binary
        raise RuntimeError(f"The installed copy of {name} is missing. Reinstall Markdown to PDF.")
    bundled = ROOT / ".tools/pypandoc/files" / ("pandoc.exe" if sys.platform == "win32" else "pandoc")
    if name == "pandoc" and bundled.is_file() and os.access(bundled, os.X_OK):
        return bundled
    found = shutil.which(name)
    if not found and sys.platform == "darwin":
        for directory in ("/Library/TeX/texbin", "/opt/homebrew/bin", "/usr/local/bin"):
            found = shutil.which(name, path=directory)
            if found:
                break
    if not found:
        raise RuntimeError(f"Install {name} and make it available on PATH.")
    return Path(found).absolute()


def tex_environment(package: Path) -> dict[str, str]:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Caches"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    cache = base / "md2pdf" / "texlive-2026"
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    tree = package / "texlive"
    env = {key: value for key, value in os.environ.items()
           if not key.upper().startswith(("TEX", "LUAINPUTS", "LUAOTFLOAD", "KPSE", "OSFONTDIR"))}
    env.update(
        TEXMFROOT=tree.as_posix(),
        TEXMFCNF=(tree / "texmf-dist/web2c").as_posix(),
        TEXMFDIST=(tree / "texmf-dist").as_posix(),
        TEXMFSYSVAR=(tree / "texmf-var").as_posix(),
        TEXMFSYSCONFIG=(tree / "texmf-config").as_posix(),
        TEXMFHOME=(cache / "home").as_posix(),
        TEXMFCONFIG=(cache / "config").as_posix(),
        TEXMFVAR=cache.as_posix(),
        TEXMFCACHE=cache.as_posix(),
    )
    return env


def run(command: list[str | Path], cwd: Path, env: dict[str, str] | None = None) -> str:
    if getattr(sys, "frozen", False):
        env = (env or os.environ).copy()
        env["PATH"] = os.pathsep.join([str(Path(command[0]).parent), env.get("PATH", "")])
        env.pop("DYLD_LIBRARY_PATH", None)
    bundled_windows = sys.platform == "win32" and getattr(sys, "frozen", False)
    if bundled_windows:
        import ctypes
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    try:
        result = subprocess.run(
            command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
    finally:
        if bundled_windows:
            ctypes.windll.kernel32.SetDllDirectoryW(sys._MEIPASS)
    if result.returncode:
        tail = "\n".join(result.stdout.splitlines()[-35:])
        raise RuntimeError(f"{command[0]} failed (exit {result.returncode})\n{tail}")
    return result.stdout


def single_page_candidate(tex: Path) -> bool:
    # Keep draft mode for long documents, tables and cross-references.
    if tex.stat().st_size > 16 * 1024:
        return False
    preamble, _, body = tex.read_text(encoding="utf-8").partition(r"\begin{document}")
    if not body or body.count("\n\n") > 48 or r"\pageref*{LastPage}" not in preamble:
        return False
    return not re.search(
        r"\\(?:begin\{longtable\}|[a-z@]*(?:ref|cite)|hyperlink|tableofcontents)", body, re.I
    )


def single_page_log(log: str) -> str | None:
    if not re.search(r"^Output written on .+ \(1 page, \d+ bytes\)\.", log, re.M):
        return None
    # New section labels alone trigger this notice even when nothing refers to them.
    log = log.replace(
        "LaTeX Warning: Label(s) may have changed. Rerun to get cross-references right.", ""
    )
    if re.search(r"^(?!Package: ).*(?:\brerun\b|undefined (?:references?|citations?)|Table widths have changed)",
                 log, re.I | re.M):
        return None
    return log


def compile_pdf(engine: Path, build: Path, cwd: Path, warn: Callable[[str], None]) -> None:
    if sys.platform == "win32":
        # Expand Windows short names before TeX interprets a tilde as a command.
        build = build.resolve()
    package = runtime()
    env = tex_environment(package) if package.is_dir() else os.environ.copy()
    env["max_print_line"] = "1000"
    local_tex = ROOT / ".tools/luatex/usr/share/texlive/texmf-dist"
    if not package.is_dir() and local_tex.is_dir():
        cache = ROOT / ".tools/tex-cache"
        cache.mkdir(exist_ok=True)
        env["TEXMFCACHE"] = str(cache)
        previous = env.get("TEXMFHOME")
        env["TEXMFHOME"] = str(local_tex) + (os.pathsep + previous if previous else "")
    command = [
        engine, "-no-shell-escape", "-halt-on-error", "-interaction=nonstopmode",
        "-file-line-error", f"-output-directory={build.as_posix()}", (build / "document.tex").as_posix(),
    ]
    logfile = build / "document.log"
    log = None
    if single_page_candidate(build / "document.tex"):
        # Seed only this temporary build. LuaLaTeX writes the actual total for later passes.
        (build / "document.aux").write_text(
            "\\newlabel{LastPage}{{}{1}{}{page.1}{}}\n"
            "\\gdef\\lastpage@lastpage{1}\n"
            "\\gdef\\lastpage@lastpageHy{1}\n",
            encoding="ascii",
        )
        run(command, cwd, env)
        log = single_page_log(logfile.read_text(encoding="utf-8", errors="replace"))
    else:
        run([engine, "-draftmode", *command[1:]], cwd, env)
    if log is None:
        for _ in range(3):
            run(command, cwd, env)
            log = logfile.read_text(encoding="utf-8", errors="replace")
            if not re.search(r"Rerun to get|Rerun LaTeX|Table widths have changed", log):
                break
    warnings = ("Overfull ", "LaTeX Warning:", "Package longtable Warning:")
    missing = []
    for line in dict.fromkeys(log.splitlines()):
        if line.startswith(warnings):
            warn(line)
        elif line.startswith("Missing character:"):
            missing.append(line)
    if missing:
        raise RuntimeError(
            "The selected fonts lack required characters. Choose fonts that cover them.\n"
            + "\n".join(missing[:5])
        )
    if not (build / "document.pdf").is_file():
        raise RuntimeError("LuaLaTeX produced no pages. Check that the input has visible content.")


def publish(staged: Path, target: Path, force: bool) -> None:
    if force:
        try:
            staged.replace(target)
        except PermissionError as exc:
            raise PermissionError(
                f"Cannot replace {target}. Close it in other apps or choose a writable folder."
            ) from exc
    elif os.name == "nt":
        # Windows rename is exclusive even on volumes without hard links.
        staged.rename(target)
    else:
        try:
            os.link(staged, target)
        except OSError as exc:
            if exc.errno not in (errno.EPERM, errno.ENOTSUP, errno.ENOSYS, errno.EXDEV):
                raise
            with staged.open("rb") as src, target.open("xb") as dst:
                try:
                    shutil.copyfileobj(src, dst)
                    dst.flush()
                except OSError:
                    if os.path.samestat(target.stat(), os.fstat(dst.fileno())):
                        target.unlink()
                    raise


def convert(args: argparse.Namespace, warn: Callable[[str], None]) -> list[Path]:
    source = args.input.absolute()
    if not source.is_file():
        raise ValueError(f"Expected an existing input file: {source}")
    output = args.output_dir.absolute() if args.output_dir else source.parent
    suffixes = [".tex", ".pdf"]
    if args.tex_only:
        suffixes = [".tex"]
    elif args.pdf_only:
        suffixes = [".pdf"]
    targets = [output / source.with_suffix(ext).name for ext in suffixes]
    for target in targets:
        if target.resolve() == ROOT / "print.tex":
            raise ValueError("This output would replace the template. Use -o DIR.")
        if target.is_symlink() or (target.exists() and (
            not target.is_file() or target.samefile(source) or target.stat().st_nlink > 1
        )):
            raise ValueError(f"Unsafe output path: {target}")
        if target.exists() and not args.force:
            raise ValueError(f"Output exists: {target}. Use --force to replace it.")

    pandoc = executable("pandoc")
    engine = None if args.tex_only else executable("lualatex")
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output, prefix=".md2pdf-") as directory:
        build = Path(directory)
        messages = run([
            pandoc, f"--from={READER}", "--to=latex", "--standalone",
            "--syntax-highlighting=none", "--wrap=none", "--top-level-division=section",
            f"--lua-filter={ROOT / 'review.lua'}",
            f"--include-in-header={ROOT / 'print.tex'}",
            "-V", f"papersize:{args.paper}", "-V", "fontsize:11pt",
            "-V", "geometry:margin=23mm", "-V", "links-as-notes",
            "--output", build / "document.tex",
            "--", source,
        ], source.parent)
        if messages:
            warn(messages.rstrip())
        if engine:
            compile_pdf(engine, build, source.parent, warn)
        for target in targets:
            staged = build / ("document" + target.suffix)
            publish(staged, target, args.force)
    return targets


def main() -> int:
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if stream and hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, metavar="INPUT.md")
    parser.add_argument("-o", "--output-dir", type=Path, metavar="DIR",
                        help="write outputs here (default: beside input)")
    parser.add_argument("--paper", choices=("a4", "letter"), default="a4")
    parser.add_argument("--force", action="store_true", help="replace existing output files")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--tex-only", action="store_true", help="skip PDF compilation")
    mode.add_argument("--pdf-only", action="store_true", help="save only the finished PDF")
    args = parser.parse_args()
    try:
        for target in convert(args, lambda line: print(line, file=sys.stderr)):
            print(target)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"md2pdf: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
