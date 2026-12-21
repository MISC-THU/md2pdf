"""Stage the private Pandoc and TeX Live trees inside an installer."""

import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile


PANDOC = {
    ("linux", "x86_64"): ("linux-amd64.tar.gz", "872a10c7ec29d5278831d855b11bd4ade0df4d5ec9a089a3197bc63a37eb4003"),
    ("linux", "aarch64"): ("linux-arm64.tar.gz", "e09b97d7313bd417a35bde6c747c458486ec84f696e1cfd0f8c527cd69c89433"),
    ("win32", "amd64"): ("windows-x86_64.zip", "edccdaa95b5a33b3320187f0e291d58a232e21318a8081750bd31f847e598d18"),
    ("darwin", "arm64"): ("arm64-macOS.zip", "7d56ac6fe6fad0a7407bcd776aa142f61ca41838f286165f79d0584fa57b24d1"),
    ("darwin", "x86_64"): ("x86_64-macOS.zip", "f1dfb5a433976b131818c2e69db70bb46874604367e8923412a5c2fa673f2526"),
}


def download(url, dest):
    subprocess.run(["curl", "-fsSL", "--retry", "4", "--max-time", "240",
                    "--output", str(dest), url], check=True)


def pandoc(dest):
    system = sys.platform
    cpu = platform.machine().lower()
    if system == "win32" and cpu == "x86_64":
        cpu = "amd64"
    suffix, digest = PANDOC[system, cpu]
    url = "https://github.com/jgm/pandoc/releases/download/3.9/pandoc-3.9-" + suffix
    name = "pandoc.exe" if system == "win32" else "pandoc"
    binary = dest / name
    with tempfile.TemporaryDirectory() as temp:
        archive = Path(temp) / suffix
        download(url, archive)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
            raise RuntimeError("Unexpected Pandoc archive checksum")
        if suffix.endswith(".zip"):
            with zipfile.ZipFile(archive) as package:
                member, = [m for m in package.namelist() if Path(m).name == name]
                with package.open(member) as source, binary.open("wb") as output:
                    shutil.copyfileobj(source, output)
        else:
            with tarfile.open(archive) as package:
                member, = [m for m in package if m.isfile() and Path(m.name).name == name]
                with package.extractfile(member) as source, binary.open("wb") as output:
                    shutil.copyfileobj(source, output)
    binary.chmod(0o755)
    for file in ("COPYING.md", "COPYRIGHT"):
        download(f"https://raw.githubusercontent.com/jgm/pandoc/3.9/{file}", dest / ("pandoc-" + file))
    return binary


def texlive(dest):
    kpse = Path(shutil.which("kpsewhich") or "kpsewhich")
    root = Path(subprocess.check_output([kpse, "-var-value=TEXMFROOT"], text=True).strip())
    database = root / "tlpkg/texlive.tlpdb"
    if not database.is_file() or not (root / "texmf-dist/web2c/texmf.cnf").is_file():
        raise RuntimeError("Build with a fresh upstream TeX Live tree prepared by setup-tinytex.")
    binaries = dest / "bin/native"
    binaries.mkdir(parents=True)
    suffix = ".exe" if sys.platform == "win32" else ""
    engine = binaries / ("lualatex" + suffix)
    for name in ("lualatex", "kpsewhich"):
        shutil.copy2(kpse.parent / (name + suffix), binaries / (name + suffix))
    if suffix:
        shutil.copy2(kpse.parent / "luahbtex.exe", binaries)
        for dll in kpse.parent.glob("*.dll"):
            shutil.copy2(dll, binaries)

    def ignore(directory, names):
        return [name for name in names if name.endswith(".log") or name == "luatex-cache"
                or (name.endswith(".fmt") and name != "lualatex.fmt")]

    for tree in ("texmf-dist", "texmf-var", "texmf-config"):
        if (root / tree).is_dir():
            shutil.copytree(root / tree, dest / tree, ignore=ignore)
    for name in ("LICENSE.TL", "LICENSE.CTAN", "release-texlive.txt"):
        if (root / name).exists():
            shutil.copyfile(root / name, dest / name)
    if not (dest / "LICENSE.TL").exists():
        raise RuntimeError("TeX Live license missing")
    if not list((dest / "texmf-var").rglob("lualatex.fmt")):
        raise RuntimeError("Run fmtutil-sys --byfmt lualatex before packaging")
    with (dest / "packages.txt").open("w", encoding="utf-8") as output:
        for line in database.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith(("name ", "revision ", "catalogue-license ", "catalogue-version ")):
                output.write(line + "\n")
    return engine


def bundle(destination, version):
    destination.mkdir(parents=True)
    converter = pandoc(destination)
    engine = texlive(destination / "texlive")
    if sys.platform == "darwin":
        for binary in (converter, engine, engine.parent / "kpsewhich"):
            subprocess.run(["codesign", "--force", "--sign", "-", binary], check=True)
    versions = []
    for binary in (converter, engine):
        banner = subprocess.check_output([binary, "--version"], text=True).splitlines()[0]
        print(binary.name, banner, flush=True)
        versions.append(banner)
    if versions[0] != "pandoc 3.9" or "TeX Live 2026" not in versions[1]:
        raise RuntimeError(f"Unexpected bundled tool versions: {versions}")
    (destination / "README.md2pdf").write_text(
        f"Markdown to PDF {version}\n" + "\n".join(versions) + "\n\n"
        "These separate programs keep their upstream licenses. The md2pdf license applies only "
        "to md2pdf. See pandoc-COPYING.md, pandoc-COPYRIGHT, texlive/LICENSE.TL and texlive/packages.txt.\n"
        "This is a reduced distribution based on TeX Live 2026, prepared by md2pdf using TinyTeX. "
        "It retains the LuaLaTeX engine, format, supporting packages and fonts. It omits the installer, "
        "package manager, other engines and build caches. Report packaging problems to md2pdf.\n"
        "https://tug.org/texlive/\nhttps://pandoc.org/\n"
        f"Sources: https://github.com/MISC-THU/md2pdf/releases/tag/v{version}\n",
        encoding="utf-8",
    )
