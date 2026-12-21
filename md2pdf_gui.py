#!/usr/bin/env python3
"""Desktop interface for md2pdf."""

from pathlib import Path
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

ROOT = Path(__file__).resolve().parent
EXTENSIONS = {".md", ".markdown", ".mdown", ".mkd"}
STYLE = b"""
#main { background: #fafbfc; color: #162f40; font-size: 14px; }
#main #title { font-size: 25px; font-weight: 800; letter-spacing: -0.5px; }
#main .muted { color: #566977; font-size: 13px; }
#main .field { font-weight: bold; }
#main button { background: white; color: #213d4d; border: 1px solid #cbd5da;
  border-radius: 8px; padding: 7px 15px; box-shadow: none; text-shadow: none; }
#main button:hover, #main button:focus { background: #edf7f5; border-color: #27867b; }
#main button:disabled { color: #788691; background: #edf0f3; }
#main #drop { background: #f0f8f6; border: 1.5px dashed #84b7ae; padding: 18px; }
#main #drop:hover, #main #drop:focus, #main #drop:drop(active) {
  background: #e2f3ee; border-color: #116963; }
#main #drop image, #main #name { color: #116963; font-size: 16px; font-weight: bold; }
#main #convert { background: #116963; border-color: #116963; color: white;
  font-weight: bold; padding: 10px 20px; }
#main #convert:hover, #main #convert:focus { background: #064f4b; }
#main #convert:disabled { background: #d9e5e4; border-color: #d9e5e4; color: #536e71; }
#main #open { color: #116963; font-weight: bold; }
#main #status { font-size: 13px; }
#main #status.error { color: #a12c27; }
#main separator { background: #dfe5e8; }
"""

def label(text, style=None):
    widget = Gtk.Label(label=text, xalign=0)
    if style:
        widget.get_style_context().add_class(style)
    return widget


def row(parent, spacing=12):
    box = Gtk.Box(spacing=spacing)
    parent.pack_start(box, False, False, 0)
    return box


class Converter(Gtk.Window):
    def __init__(self):
        super().__init__(title="Markdown to PDF")
        self.set_default_size(554, -1)
        self.set_icon_from_file(str(ROOT / "md2pdf.svg"))
        self.connect("delete-event", self.on_close)
        self.source = self.destination = self.pdf = None
        self.busy = False

        css = Gtk.CssProvider()
        css.load_from_data(STYLE)
        Gtk.StyleContext.add_provider_for_screen(
            self.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        panel.set_name("main")
        self.add(panel)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=19, margin=26)
        panel.add(body)

        header = row(body)
        header.add(Gtk.Image.new_from_pixbuf(self.get_icon()))
        title = label("Markdown to PDF")
        title.set_name("title")
        header.add(title)

        self.form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        body.add(self.form)
        self.pick = Gtk.Button()
        self.pick.set_name("drop")
        self.pick.connect("clicked", self.choose_source)
        self.pick.drag_dest_set(Gtk.DestDefaults.ALL, [], Gdk.DragAction.COPY)
        self.pick.drag_dest_add_uri_targets()
        self.pick.connect("drag-data-received", self.drop)
        area = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.icon = Gtk.Image.new_from_icon_name("document-open-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
        self.name = Gtk.Label(label="Choose a Markdown file")
        self.name.set_name("name")
        self.name.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self.hint = label("or drop a file here", "muted")
        self.hint.set_xalign(.5)
        for item in (self.icon, self.name, self.hint):
            area.add(item)
        self.pick.add(area)
        self.form.add(self.pick)

        folder = row(self.form)
        folder.add(label("Save to", "field"))
        self.path = label("Same folder as the Markdown file", "muted")
        self.path.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        folder.pack_start(self.path, True, True, 0)
        self.browse = Gtk.Button(label="Browse…")
        self.browse.connect("clicked", self.choose_folder)
        folder.add(self.browse)

        options = row(self.form)
        options.add(label("Paper", "field"))
        self.paper = Gtk.ComboBoxText()
        self.paper.append("a4", "A4")
        self.paper.append("letter", "US Letter")
        self.paper.set_active(0)
        options.add(self.paper)
        self.keep_tex = Gtk.CheckButton(label="Also save LaTeX (.tex)")
        options.pack_end(self.keep_tex, False, False, 0)

        body.add(Gtk.Separator())
        actions = row(body, 8)
        self.spinner = Gtk.Spinner()
        actions.add(self.spinner)
        self.status = label("Select a file to begin.", "muted")
        self.status.set_name("status")
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        actions.pack_start(self.status, True, True, 0)
        self.open_pdf = Gtk.Button(label="Open PDF")
        self.open_pdf.set_name("open")
        self.open_pdf.connect("clicked", self.open_result)
        actions.add(self.open_pdf)
        self.convert = Gtk.Button(label="Convert to PDF")
        self.convert.set_name("convert")
        self.convert.connect("clicked", self.start)
        actions.add(self.convert)
        self.paper.connect("changed", self.refresh)
        self.keep_tex.connect("toggled", self.refresh)
        panel.show_all()
        self.refresh()
        self.pick.grab_focus()

    def message(self, text, error=False):
        self.status.set_text(text)
        self.status.set_tooltip_text(text)
        style = self.status.get_style_context()
        (style.add_class if error else style.remove_class)("error")

    def refresh(self, *_):
        self.pdf = None
        self.open_pdf.hide()
        self.spinner.hide()
        self.convert.set_sensitive(self.source is not None)
        folder = self.destination or (self.source and self.source.parent)
        if folder:
            self.path.set_text(str(folder))
            self.path.set_tooltip_text(str(folder))
        if self.source:
            self.message("Ready to convert.")

    def select(self, source):
        if not source or source.suffix.lower() not in EXTENSIONS or not source.is_file():
            self.message("Choose an existing Markdown file.", True)
            return
        self.source = source.absolute()
        self.name.set_text(self.source.name)
        self.pick.set_tooltip_text(str(self.source))
        self.icon.set_from_icon_name("text-x-generic-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
        self.hint.set_text("Choose a different file")
        self.refresh()

    def drop(self, widget, context, x, y, data, info, timestamp):
        uris = data.get_uris()
        if len(uris) != 1:
            self.message("Drop one Markdown file at a time.", True)
            return
        path = Gio.File.new_for_uri(uris[0]).get_path()
        self.select(Path(path) if path else None)

    def choose_source(self, *_):
        dialog = Gtk.FileChooserNative.new("Choose Markdown", self,
            Gtk.FileChooserAction.OPEN, "Choose", "Cancel")
        files = Gtk.FileFilter()
        files.set_name("Markdown files")
        for suffix in sorted(EXTENSIONS):
            files.add_pattern("*" + "".join("[" + c + c.upper() + "]" for c in suffix))
        dialog.add_filter(files)
        if self.source:
            dialog.set_current_folder(str(self.source.parent))
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            self.select(Path(dialog.get_filename()))
        dialog.destroy()

    def choose_folder(self, *_):
        dialog = Gtk.FileChooserNative.new("Save files in", self,
            Gtk.FileChooserAction.SELECT_FOLDER, "Select folder", "Cancel")
        folder = self.destination or (self.source and self.source.parent)
        if folder:
            dialog.set_current_folder(str(folder))
        if dialog.run() == Gtk.ResponseType.ACCEPT:
            self.destination = Path(dialog.get_filename())
            self.refresh()
        dialog.destroy()

    def confirm_replace(self, files):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING,
                                   text="Replace existing files?")
        dialog.format_secondary_text("\n".join(map(str, files)))
        dialog.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Replace", Gtk.ResponseType.ACCEPT)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        replace = dialog.run() == Gtk.ResponseType.ACCEPT
        dialog.destroy()
        return replace

    def start(self, *_):
        if self.busy or not self.source:
            return
        folder = self.destination or self.source.parent
        pdf = folder / self.source.with_suffix(".pdf").name
        outputs = [pdf]
        cmd = [sys.executable, str(ROOT / "md2pdf.py"), str(self.source),
               "-o", str(folder), "--paper", self.paper.get_active_id()]
        if self.keep_tex.get_active():
            outputs.append(pdf.with_suffix(".tex"))
        else:
            cmd.append("--pdf-only")
        existing = [p for p in outputs if p.exists()]
        if existing:
            if not self.confirm_replace(existing):
                return
            cmd.append("--force")
        self.refresh()
        self.busy = True
        self.form.set_sensitive(False)
        self.convert.set_sensitive(False)
        self.spinner.show()
        self.spinner.start()
        self.message("Creating PDF…")
        try:
            process = Gio.Subprocess.new(cmd, Gio.SubprocessFlags.STDERR_PIPE |
                                         Gio.SubprocessFlags.STDOUT_SILENCE)
            process.communicate_utf8_async(None, None, self.finished, pdf)
        except GLib.Error as exc:
            self.complete(None, str(exc))

    def finished(self, process, result, pdf):
        try:
            _, _, errors = process.communicate_utf8_finish(result)
            success = process.get_successful() and pdf.is_file()
            self.complete(pdf if success else None, errors.strip())
        except GLib.Error as exc:
            self.complete(None, str(exc))

    def complete(self, pdf, details):
        self.busy = False
        self.spinner.stop()
        self.form.set_sensitive(True)
        self.refresh()
        self.pdf = pdf
        self.open_pdf.set_visible(bool(pdf))
        self.message("PDF saved." if pdf else "Conversion failed.", not pdf)
        if pdf:
            self.open_result()
        if details:
            self.show_details("PDF saved with warnings" if pdf else "Conversion failed", details)

    def show_details(self, title, details):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, buttons=Gtk.ButtonsType.CLOSE,
                                   message_type=Gtk.MessageType.WARNING, text=title)
        scroll = Gtk.ScrolledWindow(min_content_width=420, min_content_height=170)
        view = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        view.get_buffer().set_text(details)
        scroll.add(view)
        dialog.get_content_area().add(scroll)
        scroll.show_all()
        dialog.run()
        dialog.destroy()

    def open_result(self, *_):
        if self.pdf:
            try:
                Gio.AppInfo.launch_default_for_uri(self.pdf.as_uri(), None)
            except GLib.Error as exc:
                self.show_details("Could not open the PDF", f"{self.pdf}\n\n{exc}")

    def on_close(self, *_):
        if self.busy:
            self.message("Please wait for conversion to finish.")
        return self.busy


def main():
    GLib.set_prgname("md2pdf")
    window = Converter()
    window.connect("destroy", Gtk.main_quit)
    if len(sys.argv) == 2:
        window.select(Path(sys.argv[1]))
    window.show()
    Gtk.main()


if __name__ == "__main__":
    main()
