"""Build the native installer from a clean checkout on its target OS."""

from pathlib import Path
import json
import os
import platform
import shutil
import struct
import subprocess
import sys

from runtime import bundle

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
DIST = ROOT / "dist"
VERSION = "1.1.0"
ASSETS = ("print.tex", "review.lua", "md2pdf.svg", "LICENSE")
RUNTIME = ("md2pdf_gui.py", "md2pdf.py", "install_check.py", *ASSETS)


def run(*args):
    subprocess.run(list(map(str, args)), check=True)


def write(path, data, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data.strip() + "\n", encoding="utf-8")
    path.chmod(mode)


def linux():
    pkg = BUILD / "deb"
    if pkg.exists():
        shutil.rmtree(pkg)
    arch = subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()
    app = pkg / "usr/lib/md2pdf"
    app.mkdir(parents=True)
    for name in RUNTIME:
        shutil.copyfile(ROOT / name, app / name)
    bundle(app / "runtime", VERSION)
    write(pkg / "usr/bin/md2pdf-gui", """
#!/bin/sh
exec /usr/bin/python3 -Es /usr/lib/md2pdf/md2pdf_gui.py "$@"
""", 0o755)
    for script, path in (("packaging/md2pdf.desktop", "applications/md2pdf.desktop"),
                         ("md2pdf.svg", "icons/hicolor/scalable/apps/md2pdf.svg"),
                         ("LICENSE", "doc/md2pdf-gui/copyright")):
        target = pkg / "usr/share" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / script, target)
    write(pkg / "DEBIAN/control", f"""
Package: md2pdf-gui
Version: {VERSION}
Architecture: {arch}
Section: text
Priority: optional
Maintainer: MISC-THU <88756991+MISC-THU@users.noreply.github.com>
Homepage: https://github.com/MISC-THU/md2pdf
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, librsvg2-common, libgmp10, libnuma1, zlib1g
Description: Markdown to PDF desktop converter
 Convert Markdown, equations and figures to printable PDF and editable LaTeX.
""")
    run("desktop-file-validate", pkg / "usr/share/applications/md2pdf.desktop")
    run("dpkg-deb", "--build", "--root-owner-group", pkg, DIST / f"md2pdf-gui_{VERSION}_{arch}.deb")


def icon(windows):
    source = str(ROOT / "md2pdf.svg")
    if windows:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf

        def render(size):
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(source, size, size, True)
            return bytes(pixbuf.save_to_bufferv("png", [], [])[1])
    else:
        from resvg_py import svg_to_bytes

        def render(size):
            return svg_to_bytes(svg_path=source, width=size, height=size)

    (BUILD / "md2pdf.png").write_bytes(render(58))
    sizes = (16, 32, 48, 64, 128, 256) if windows else (16, 32, 64, 128, 256, 512, 1024)
    pages = [render(size) for size in sizes]
    if windows:
        header = struct.pack("<HHH", 0, 1, len(pages))
        offset = 6 + 16 * len(pages)
        for size, page in zip(sizes, pages):
            header += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(page), offset)
            offset += len(page)
        path = BUILD / "md2pdf.ico"
        path.write_bytes(header + b"".join(pages))
    else:
        kinds = (b"icp4", b"icp5", b"icp6", b"ic07", b"ic08", b"ic09", b"ic10")
        body = b"".join(struct.pack(">4sI", k, len(p) + 8) + p for k, p in zip(kinds, pages))
        path = BUILD / "md2pdf.icns"
        path.write_bytes(struct.pack(">4sI", b"icns", len(body) + 8) + body)
    return path


def notices(windows):
    dest = BUILD / "notices"
    dest.mkdir()
    if windows:
        share = Path(sys.executable).parent.parent / "share/licenses"
        for folder in share.iterdir():
            if folder.is_dir():
                shutil.copytree(folder, dest / folder.name)
        packages = subprocess.check_output(["pacman", "-Q"], text=True)
        link = "https://packages.msys2.org/"
    elif (Path(sys.prefix) / "conda-meta").is_dir():
        packages = ""
        for path in sorted((Path(sys.prefix) / "conda-meta").glob("*.json")):
            meta = json.loads(path.read_text())
            packages += f"{meta['name']} {meta['version']} {meta.get('license', '')}\n"
            licenses = Path(meta["link"]["source"]) / "info/licenses"
            if licenses.is_dir():
                shutil.copytree(licenses, dest / meta["name"])
        link = "https://github.com/conda-forge"
    else:
        prefix = Path(subprocess.check_output(["brew", "--prefix"], text=True).strip())
        names = ["gtk+3", "pygobject3", "librsvg", "python"]
        deps = subprocess.check_output(["brew", "deps", "--union", "--installed", *names], text=True)
        packages = subprocess.check_output(["brew", "list", "--versions", *names, *deps.split()], text=True)
        for name in set(names + deps.split()):
            for path in (prefix / "opt" / name).glob("*"):
                if path.is_file() and path.name.upper().startswith(("LICENSE", "COPYING", "NOTICE")):
                    write(dest / name / path.name, path.read_text(encoding="utf-8", errors="replace"))
        link = "https://formulae.brew.sh/"
    write(dest / "runtime.txt", f"""Third-party runtime components retain their own licenses.
Package information and upstream source links are available at {link}
Build environment (includes build-only dependencies)
{packages}""")
    return dest


def desktop(windows):
    artwork = icon(windows)
    requirements = BUILD / "requirements.txt"
    write(requirements, """Markdown to PDF includes Pandoc 3.9 and a compact TeX Live 2026 installation.
No separate Pandoc or TeX installation is needed. The first conversion builds a local font cache.
Setup instructions and source: https://github.com/MISC-THU/md2pdf
""")
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
           "--name", "md2pdf", "--icon", artwork, "--specpath", BUILD,
           "--add-data", f"{BUILD / 'md2pdf.png'}:.",
           "--exclude-module", "tkinter", "--exclude-module", "matplotlib",
           "--add-data", f"{notices(windows)}:notices"]
    for asset in [*ASSETS, requirements.name]:
        source = requirements if asset == requirements.name else ROOT / asset
        cmd.extend(["--add-data", f"{source}:."])
    if windows:
        cmd.extend(["--console", "--hide-console", "hide-early"])
    else:
        cmd.extend(["--windowed", "--osx-bundle-identifier", "org.misc-thu.md2pdf"])
    run(*cmd, ROOT / "md2pdf_gui.py")
    if windows:
        bundle(DIST / "md2pdf/runtime", VERSION)
        compiler = Path(os.environ["ProgramFiles(x86)"]) / "Inno Setup 6/ISCC.exe"
        run(shutil.which("ISCC") or compiler, f"/DVersion={VERSION}", ROOT / "packaging/windows.iss")
    else:
        image = BUILD / "image"
        image.mkdir()
        app = image / "Markdown to PDF.app"
        (DIST / "md2pdf.app").rename(app)
        bundle(app / "Contents/Resources/runtime", VERSION)
        run("plutil", "-replace", "CFBundleShortVersionString", "-string", VERSION, app / "Contents/Info.plist")
        run("codesign", "--force", "--sign", "-", app)
        run("codesign", "--verify", "--deep", "--strict", app)
        (image / "Applications").symlink_to("/Applications")
        shutil.copyfile(requirements, image / "Read Me.txt")
        run("hdiutil", "create", "-volname", "Markdown to PDF", "-srcfolder", image, "-format", "UDZO",
            DIST / f"md2pdf-{VERSION}-macos-{platform.machine()}.dmg")


if __name__ == "__main__":
    os.chdir(ROOT)
    os.umask(0o022)
    BUILD.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    if sys.platform.startswith("linux"):
        linux()
    elif sys.platform in ("win32", "darwin"):
        desktop(sys.platform == "win32")
    else:
        sys.exit("Build on Linux, Windows or macOS.")
