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

    @patch("md2pdf_gui.Gio.AppInfo.launch_default_for_uri")
    def test_file_selection_and_cancel_replace(self, launch):
        app = self.window
        self.assertFalse(app.convert.get_sensitive())
        self.assertFalse(app.browse.get_sensitive())
        app.select(self.source)
        self.assertTrue(app.convert.get_sensitive())
        self.assertTrue(app.browse.get_sensitive())
        self.assertEqual(app.path.get_text(), str(self.source.parent))
        app.keep_tex.set_active(True)
        tex = self.source.with_suffix(".tex")
        tex.write_text("draft")
        with patch.object(app, "confirm_replace", return_value=False) as confirm:
            app.convert.clicked()
            confirm.assert_called_once_with([tex])
        self.assertFalse(app.busy)
        launch.assert_not_called()
        self.assertEqual(tex.read_text(), "draft")
        self.assertFalse(self.source.with_suffix(".pdf").exists())

    def test_new_source_resets_output_folder(self):
        app = self.window
        app.select(self.source)
        app.destination = self.source.parent / "printed"
        app.refresh()
        another = self.source.parent / "other folder" / "report.md"
        another.parent.mkdir()
        shutil.copyfile(self.source, another)
        app.select(another)
        self.assertEqual(app.destination, another.parent)
        self.assertEqual(app.path.get_text(), str(another.parent))
        self.assertEqual(app.path.get_tooltip_text(), str(another.parent))
        existing = another.with_suffix(".pdf")
        existing.write_bytes(b"previous")
        with patch.object(app, "confirm_replace", return_value=False) as confirm:
            app.convert.clicked()
            confirm.assert_called_once_with([existing])

    @patch("md2pdf_gui.Gio.AppInfo.launch_default_for_uri")
    def test_pdf_only_in_another_folder(self, launch):
        app = self.window
        app.select(self.source)
        app.destination = self.source.parent / "printed"
        app.destination.mkdir()
        app.refresh()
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
        self.assertTrue(app.open_pdf.get_sensitive())
        self.assertEqual(app.pdf, app.destination / "my report.pdf")
        self.assertTrue(app.pdf.read_bytes().startswith(b"%PDF-"))
        self.assertEqual(tex.read_text(), "keep")
        launch.assert_called_once_with(app.pdf.as_uri(), None)
        launch.reset_mock()
        app.open_pdf.clicked()
        launch.assert_called_once_with(app.pdf.as_uri(), None)
        self.assertTrue(app.open_pdf.get_visible())
        app.paper.set_active_id("letter")
        self.assertFalse(app.open_pdf.get_visible())

    @patch("md2pdf_gui.Gio.AppInfo.launch_default_for_uri")
    def test_failure_never_opens_previous_pdf(self, launch):
        app = self.window
        app.pdf = self.source.with_suffix(".pdf")
        with patch.object(app, "show_details"):
            app.complete(None, "Failed to convert")
        launch.assert_not_called()
        self.assertFalse(app.open_pdf.get_visible())

    @patch("md2pdf_gui.Gio.AppInfo.launch_default_for_uri")
    def test_opens_even_with_warnings(self, launch):
        pdf = self.source.with_suffix(".pdf")
        with patch.object(self.window, "show_details") as details:
            self.window.complete(pdf, "Layout warning")
        launch.assert_called_once_with(pdf.as_uri(), None)
        details.assert_called_once_with("PDF saved with warnings", "Layout warning")

    @patch("md2pdf_gui.Gio.AppInfo.launch_default_for_uri")
    def test_viewer_failure_allows_retry(self, launch):
        pdf = self.source.with_suffix(".pdf")
        launch.side_effect = GLib.Error("No PDF viewer")
        with patch.object(self.window, "show_details") as details:
            self.window.complete(pdf, "")
        self.assertIn(str(pdf), details.call_args.args[1])
        self.assertEqual(self.window.pdf, pdf)
        self.assertTrue(self.window.open_pdf.get_visible())
        launch.assert_called_once_with(pdf.as_uri(), None)
        launch.reset_mock(side_effect=True)
        self.window.open_pdf.clicked()
        launch.assert_called_once_with(pdf.as_uri(), None)
        self.assertTrue(self.window.open_pdf.get_visible())
