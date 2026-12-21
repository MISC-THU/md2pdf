"""End-to-end CLI checks. All inputs are synthetic and all outputs temporary."""

import base64
from contextlib import redirect_stderr, redirect_stdout
import errno
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import md2pdf


TESTS = Path(__file__).resolve().parent
SCRIPT = TESTS.parent / "md2pdf.py"


class ConverterTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="converter tests ")
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.source = self.work / "sample v1.md"
        self.source.write_text((TESTS / "workshop.md").read_text(encoding="utf-8"),
                               encoding="utf-8")
        self.tex = self.source.with_suffix(".tex")
        self.pdf = self.source.with_suffix(".pdf")

    def cli(self, *args, success=True):
        p = subprocess.run([sys.executable, SCRIPT, self.source, *args],
                           capture_output=True, encoding="utf-8", cwd=TESTS.parent, timeout=180)
        self.assertEqual(p.returncode == 0, success, p.stdout + p.stderr)
        self.assertNotIn("Traceback", p.stderr)
        return p

    def test_letter_pdf_with_image_and_spaces(self):
        (self.work / "dot.png").write_bytes(base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
            "+A8AAQUBAScY42YAAAAASUVORK5CYII="))
        with self.source.open("a", encoding="utf-8") as f:
            f.write("\n![Indicator](dot.png)\n")
        original = self.source.read_bytes()
        out = self.work / "printed pages"
        result = self.cli("-o", out, "--paper", "letter")
        self.assertNotRegex(result.stderr, r"Missing character:|Overfull|undefined references")
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(sorted(p.name for p in out.iterdir()), [self.pdf.name, self.tex.name])
        pdf = out / self.pdf.name
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))
        info = subprocess.check_output(["pdfinfo", pdf], encoding="utf-8")
        self.assertIn("612 x 792 pts", info)
        text = subprocess.check_output(["pdftotext", pdf, "-"], encoding="utf-8")
        for token in ("Readings", "50%", "ΔT", "σ", "x₀", "✓", "✗", "compatible",
                      "Replace the cable", "Keep the original sample", "Indicator",
                      "☐", "☑", "https://example.org/guide"):
            self.assertIn(token, text)
        tex = (out / self.tex.name).read_text(encoding="utf-8")
        for token in (r"\begin{longtable}", r"\frac{1}{3}", r"\begin{verbatim}",
                      r"\includegraphics", r"\end{document}"):
            self.assertIn(token, tex)
        self.assertIn("x₀. The nominal", tex)

    def test_missing_glyph_is_not_published(self):
        self.source.write_text("Unassigned code point \u0378.", encoding="utf-8")
        self.assertIn("Missing character:", self.cli(success=False).stderr)
        self.assertFalse(self.tex.exists())
        self.assertFalse(self.pdf.exists())

    def test_tex_only_and_overwrite_protection(self):
        self.cli("--tex-only")
        self.assertIn("a4paper", self.tex.read_text(encoding="utf-8"))
        self.assertFalse(self.pdf.exists())
        self.tex.write_text("manual changes")
        self.assertIn("--force", self.cli("--tex-only", success=False).stderr)
        self.assertEqual(self.tex.read_text(), "manual changes")
        self.cli("--force", "--tex-only")
        self.assertIn("Workshop calibration log", self.tex.read_text(encoding="utf-8"))

    def test_force_refuses_symlink(self):
        original = self.source.read_bytes()
        try:
            self.tex.symlink_to(self.source)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Windows requires Developer Mode or permission to create symlinks")
            raise
        self.cli("--force", success=False)
        self.assertEqual(self.source.read_bytes(), original)

    def test_force_refuses_hardlink(self):
        original = self.source.read_bytes()
        self.pdf.hardlink_to(self.source)
        self.cli("--force", success=False)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertFalse(self.tex.exists())

    def test_unicode_filename_and_output_folder(self):
        self.source = self.source.rename(self.work / "Résumé – Δ.md")
        folder = self.work / "Données finales"
        self.cli("-o", folder, "--pdf-only")
        self.assertTrue((folder / "Résumé – Δ.pdf").read_bytes().startswith(b"%PDF-"))

    def test_no_hardlink_support_never_overwrites(self):
        for existing in (False, True):
            staged = self.work / "staged"
            staged.write_bytes(b"generated")
            with patch("md2pdf.os.link", side_effect=OSError(errno.EPERM, "unsupported")):
                if existing:
                    self.pdf.write_bytes(b"original")
                    with self.assertRaises(FileExistsError):
                        md2pdf.publish(staged, self.pdf, force=False)
                    self.assertEqual(self.pdf.read_bytes(), b"original")
                else:
                    md2pdf.publish(staged, self.pdf, force=False)
                    self.assertEqual(self.pdf.read_bytes(), b"generated")

    def test_windows_pandoc_executable(self):
        with patch.object(md2pdf, "ROOT", self.work), patch.object(sys, "platform", "win32"):
            path = self.work / ".tools/pypandoc/files/pandoc.exe"
            path.parent.mkdir(parents=True)
            path.touch(mode=0o755)
            self.assertEqual(md2pdf.executable("pandoc"), path)

    def test_installed_tools_are_private_and_do_not_fall_back_to_path(self):
        package = self.work / "runtime"
        suffix = ".exe" if sys.platform == "win32" else ""
        with patch.object(md2pdf, "runtime", return_value=package), \
                patch.object(shutil, "which", side_effect=AssertionError("Searched PATH")):
            for name, folder in [("pandoc", package), ("lualatex", package / "texlive/bin/native")]:
                folder.mkdir(parents=True, exist_ok=True)
                tool = folder / (name + suffix)
                with self.assertRaisesRegex(RuntimeError, "Reinstall"):
                    md2pdf.executable(name)
                tool.touch(mode=0o755)
                self.assertEqual(md2pdf.executable(name), tool)

    def test_bundled_tex_uses_user_cache_and_ignores_other_tex_trees(self):
        package = self.work / "read only runtime"
        cache = self.work / "user"
        env = {"XDG_CACHE_HOME": str(cache), "LOCALAPPDATA": str(cache), "TEXMFCNF": "wrong",
               "TEXMF": "wrong", "TEXINPUTS": "wrong", "LUAINPUTS": "wrong"}
        with patch.dict(os.environ, env), patch.object(Path, "home", return_value=cache):
            settings = md2pdf.tex_environment(package)
            self.assertEqual(settings["TEXMFCNF"], (package / "texlive/texmf-dist/web2c").as_posix())
            self.assertTrue(Path(settings["TEXMFCACHE"]).is_relative_to(cache))
            self.assertTrue(Path(settings["TEXMFCACHE"]).is_dir())
            self.assertFalse(package.exists())
            for key in ("TEXMF", "TEXINPUTS", "LUAINPUTS"):
                self.assertNotIn(key, settings)
            self.assertEqual(os.environ["TEXMFCNF"], "wrong")

    def test_locked_pdf_is_preserved(self):
        self.pdf.write_bytes(b"previous")
        staged = self.work / "staged.pdf"
        staged.write_bytes(b"replacement")
        with patch.object(Path, "replace", side_effect=PermissionError("locked")):
            with self.assertRaisesRegex(PermissionError, "Close it"):
                md2pdf.publish(staged, self.pdf, force=True)
        self.assertEqual(self.pdf.read_bytes(), b"previous")

    def test_failed_compilation_preserves_previous_pair(self):
        self.tex.write_text("previous TeX")
        self.pdf.write_bytes(b"previous PDF")
        self.source.write_text("# Failed run\n\n![Diagram](does-not-exist.png)\n")
        self.cli("--force", success=False)
        self.assertEqual(self.tex.read_text(), "previous TeX")
        self.assertEqual(self.pdf.read_bytes(), b"previous PDF")
        self.assertFalse(list(self.work.glob(".md2pdf-*")))

    def test_missing_input(self):
        self.source.unlink()
        self.assertIn("input file", self.cli(success=False).stderr)
        self.assertFalse(self.tex.exists())

    def test_equations_and_both_plot_formats(self):
        example = SCRIPT.parent / "examples"
        shutil.copyfile(example / "oscillator.md", self.source)
        shutil.copytree(example / "figures", self.work / "figures")
        errors = io.StringIO()
        with patch.object(md2pdf, "run", wraps=md2pdf.run) as run, \
                patch.object(md2pdf, "single_page_log", wraps=md2pdf.single_page_log) as inspect_log, \
                patch.object(sys, "argv", ["md2pdf", str(self.source)]), \
                redirect_stderr(errors), redirect_stdout(io.StringIO()):
            self.assertEqual(md2pdf.main(), 0, errors.getvalue())
        self.assertNotRegex(errors.getvalue(), r"Overfull|Missing character|undefined references|Rerun")
        passes = sum("-no-shell-escape" in call.args[0] for call in run.call_args_list)
        hints = []
        for call in inspect_log.call_args_list:
            hints.extend(line for line in call.args[0].splitlines()
                         if any(key in line.lower() for key in ("rerun", "undefined", "warning", "changed.", "output written")))
        self.assertEqual(passes, 1, "\n".join(hints))
        tex = self.tex.read_text(encoding="utf-8")
        for part in (r"\(A=4\)", r"\(\lambda=0.35", r"\begin{aligned}", r"\frac{\ln 2}",
                     r"\tag{1}", r"\tag{2}", "figures/displacement.png", "figures/phase.pdf"):
            self.assertIn(part, tex)
        self.assertEqual(tex.count(r"\caption{"), 2)
        text = subprocess.check_output(["pdftotext", "-layout", self.pdf, "-"], encoding="utf-8")
        self.assertRegex(text, r"1\s*/\s*1\s*$")
        for token in ("Figure 1.", "Figure 2.", "(1)", "(2)", "Velocity (cm/s)"):
            self.assertEqual(text.count(token), 1, token)
        rasters = subprocess.check_output(["pdfimages", "-list", self.pdf], text=True)
        self.assertRegex(rasters, r"image\s+2268\s+748\b")

    def test_short_source_spanning_multiple_pages_gets_correct_totals(self):
        self.source.write_text("# Readings\n\n" + "A short line.  \n" * 95)
        self.cli("--pdf-only")
        text = subprocess.check_output(["pdftotext", "-layout", self.pdf, "-"], encoding="utf-8")
        pages = text.strip().split("\f")
        self.assertGreater(len(pages), 1)
        for i, page in enumerate(pages, 1):
            self.assertRegex(page, rf"\b{i}\s*/\s*{len(pages)}\s*$")

    def test_references_tables_and_rerun_requests_keep_extra_passes(self):
        preamble = r"\pageref*{LastPage}\begin{document}"
        for body in (r"\eqref{x}", r"\hyperref[sec]{link}", r"\begin{longtable}", "Item.\n\n" * 95):
            self.tex.write_text(preamble + body)
            self.assertFalse(md2pdf.single_page_candidate(self.tex))
        one_page = "Output written on document.pdf (1 page, 1234 bytes).\n"
        for warning in ("LaTeX Warning: There were undefined references.",
                        "Rerun to get outlines right.", "Table widths have changed."):
            self.assertIsNone(md2pdf.single_page_log(one_page + warning))
        self.assertIsNone(md2pdf.single_page_log("No page count"))

    def test_pagination_and_repeated_headers(self):
        rows = [f"| Test-{n:03} | Checked |" for n in range(150)]
        self.source.write_text("# Samples\n\n| Sample ID | State |\n|---|---|\n"
                               + "\n".join(rows) + "\n")
        result = self.cli("--pdf-only")
        self.assertFalse(self.tex.exists())
        self.assertNotRegex(result.stderr, r"Overfull|undefined references|Rerun")
        text = subprocess.check_output(["pdftotext", "-layout", self.pdf, "-"], encoding="utf-8")
        pages = text.strip().split("\f")
        self.assertGreater(len(pages), 1)
        self.assertEqual(text.count("Test-"), len(rows))
        for i, page in enumerate(pages, 1):
            self.assertIn("Sample ID", page)
            self.assertRegex(page, rf"\b{i}\s*/\s*{len(pages)}\s*$")

    def test_invalid_equation_does_not_publish(self):
        self.source.write_text("$$\n" + r"\notAValidFormula{a}" + "\n$$\n")
        error = self.cli(success=False).stderr
        self.assertIn(r"\notAValidFormula", error)
        self.assertIn("Undefined control sequence", error)
        self.assertFalse(self.tex.exists())
        self.assertFalse(self.pdf.exists())

    def test_protects_latex_template_even_with_force(self):
        self.source = self.source.rename(self.work / "print.md")
        local_script = self.work / SCRIPT.name
        shutil.copyfile(SCRIPT, local_script)
        template = self.work / "print.tex"
        template.write_text("test template")
        p = subprocess.run([sys.executable, local_script, self.source, "--force", "--tex-only"],
                           capture_output=True, text=True, timeout=10)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("replace the template", p.stderr)
        self.assertEqual(template.read_text(), "test template")


if __name__ == "__main__":
    unittest.main()
