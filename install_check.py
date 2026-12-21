"""Exercise an installed desktop build with a temporary copy of the public example."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def check_install(window, source):
    from gi.repository import GLib, Gtk
    import md2pdf

    for name in ("pandoc", "lualatex"):
        if not md2pdf.executable(name).resolve().is_relative_to(md2pdf.runtime().resolve()):
            raise RuntimeError(f"{name} is outside the installed runtime")

    opened = []
    errors = []
    window.open_result = lambda: opened.append(window.pdf)
    window.show_details = lambda title, message: errors.append(f"{title}\n{message}")
    window.confirm_replace = lambda files: False
    window.select(source)
    window.keep_tex.set_active(True)
    window.show()
    window.convert.clicked()

    def finished():
        if window.busy:
            return True
        Gtk.main_quit()
        return False

    GLib.timeout_add(100, finished)
    GLib.timeout_add_seconds(180, Gtk.main_quit)
    Gtk.main()
    if errors and sys.stderr:
        print("\n".join(errors), file=sys.stderr)
    valid = (not errors and not window.busy and window.open_pdf.get_visible()
             and opened == [source.with_suffix(".pdf")] and window.destination == source.parent)
    return 0 if valid else 1


def exercise(launcher):
    examples = Path(__file__).resolve().parent / "examples"
    with tempfile.TemporaryDirectory(prefix="md2pdf check ") as tmp:
        source = Path(tmp) / "Damped oscillator.md"
        shutil.copyfile(examples / "oscillator.md", source)
        shutil.copytree(examples / "figures", source.parent / "figures")
        empty = Path(tmp) / "empty-bin"
        empty.mkdir()
        env = dict(os.environ, PATH=str(empty), TEXMFCNF=str(empty), TEXINPUTS=str(empty))
        result = subprocess.run([launcher, "--check-install", source], cwd=tmp, env=env, timeout=210)
        if result.returncode:
            raise RuntimeError(f"Installed app failed with exit code {result.returncode}")
        tool = os.environ.get("MD2PDF_PDFTOTEXT", "pdftotext")
        text = subprocess.check_output([tool, "-layout", source.with_suffix(".pdf"), "-"],
                                       encoding="utf-8")
        if not all(item in text for item in ("Figure 1.", "Figure 2.", "(1)", "(2)")):
            raise RuntimeError("Expected figures and numbered equations in the PDF")
        if r"\begin{aligned}" not in source.with_suffix(".tex").read_text(encoding="utf-8"):
            raise RuntimeError("Expected editable math in the LaTeX output")
        print("Bundled tools converted the sample with an empty search path and requested PDF opening.")


if __name__ == "__main__":
    exercise(Path(sys.argv[1]).resolve())
