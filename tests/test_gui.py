from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

try:
    from md2pdf_gui import Converter, GLib, Gtk
except (ImportError, ValueError):
    Gtk = None


@unittest.skipUnless(Gtk and Gtk.init_check()[0], "Requires GTK 3 and a display")
class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.window = Converter()
        self.addCleanup(self.window.destroy)
        temp = tempfile.TemporaryDirectory(prefix="desktop test ")
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "my report.MD"
        shutil.copyfile(Path(__file__).with_name("workshop.md"), self.source)

    def test_file_selection_and_cancel_replace(self):
        app = self.window
        self.assertFalse(app.convert.get_sensitive())
        app.select(self.source)
        self.assertTrue(app.convert.get_sensitive())
        self.assertEqual(app.path.get_text(), str(self.source.parent))
        app.keep_tex.set_active(True)
        tex = self.source.with_suffix(".tex")
        tex.write_text("draft")
        with patch.object(app, "confirm_replace", return_value=False) as confirm:
            app.convert.clicked()
            confirm.assert_called_once_with([tex])
        self.assertFalse(app.busy)
        self.assertEqual(tex.read_text(), "draft")
        self.assertFalse(self.source.with_suffix(".pdf").exists())

    def test_pdf_only_in_another_folder(self):
        app = self.window
        app.destination = self.source.parent / "printed"
        app.destination.mkdir()
        app.select(self.source)
        tex = app.destination / "my report.tex"
        tex.write_text("keep")
        with patch.object(app, "show_details") as details, patch.object(
            app, "confirm_replace", return_value=False
        ) as confirm:
            app.convert.clicked()
            self.assertTrue(app.busy)
            self.assertFalse(app.convert.get_sensitive())
            loop = GLib.MainLoop()
            def poll():
                if not app.busy:
                    loop.quit()
                    return False
                return True
            GLib.timeout_add(100, poll)
            timeout = GLib.timeout_add_seconds(120, loop.quit)
            loop.run()
            self.assertFalse(app.busy)
            GLib.source_remove(timeout)
            details.assert_not_called()
            confirm.assert_not_called()
        self.assertTrue(app.open_pdf.get_visible())
        self.assertEqual(app.pdf, app.destination / "my report.pdf")
        self.assertTrue(app.pdf.read_bytes().startswith(b"%PDF-"))
        self.assertEqual(tex.read_text(), "keep")
        app.paper.set_active_id("letter")
        self.assertFalse(app.open_pdf.get_visible())
