# md2pdf

[![Platform checks](https://github.com/MISC-THU/md2pdf/actions/workflows/platforms.yml/badge.svg?branch=main)](https://github.com/MISC-THU/md2pdf/actions/workflows/platforms.yml)

Turn Markdown into a printable PDF and editable LaTeX on your computer. The desktop app and command line support equations, figures, tables, code, links and checklists.

![Markdown to PDF desktop window](examples/desktop.png)

## Install the desktop app

Download **one installer** from [GitHub Releases](https://github.com/MISC-THU/md2pdf/releases/latest). Each desktop installer includes **Pandoc 3.9 and a compact TeX Live 2026 distribution** with LuaLaTeX, packages and fonts for the supplied template. Once installed, the app converts documents offline. Set a default PDF viewer for automatic opening.

| System | Installer | How to install |
| --- | --- | --- |
| Ubuntu or Debian, x64 | `md2pdf-gui_1.1.0_amd64.deb` | Use APT below, then open **Markdown to PDF** from the applications menu. |
| Ubuntu or Debian, ARM64 | `md2pdf-gui_1.1.0_arm64.deb` | Use APT with the ARM64 filename. |
| Windows x64 | `md2pdf-1.1.0-windows-x64-setup.exe` | Run Setup and open **Markdown to PDF** from Start. |
| macOS, Apple Silicon | `md2pdf-1.1.0-macos-arm64.dmg` | Open the disk image and drag **Markdown to PDF** to Applications. |
| macOS, Intel | `md2pdf-1.1.0-macos-x86_64.dmg` | Follow the same Mac steps with the Intel disk image. |

Windows and macOS include Python and GTK. On Ubuntu or Debian, run these commands in the download folder. Use `dpkg --print-architecture` to check whether to replace `amd64` with `arm64`. APT may need internet access to install Python 3.10+, PyGObject, GTK 3, librsvg, libgmp, libnuma and zlib.

```bash
sudo apt update
sudo apt install ./md2pdf-gui_1.1.0_amd64.deb
```

The app keeps its tools private and leaves existing Pandoc and TeX installations in place. The first PDF can take longer while LuaLaTeX creates your font cache. To compile exported LaTeX independently or use additional packages, use your own TeX installation.

The Windows installer is unsigned. The Mac apps are ad hoc signed and have no Apple notarization. Your system may block them. See [Apple’s guidance on downloaded apps](https://support.apple.com/en-us/102445). Each release includes `SHA256SUMS.txt` for checking downloads.

To uninstall, run `sudo apt remove md2pdf-gui` on Debian or Ubuntu, use **Installed apps** on Windows, or move **Markdown to PDF** from Applications to the Trash on macOS.

## Convert a document

1. Open **Markdown to PDF**.
2. Choose a Markdown file or drop it onto the window. Try [the sample document](examples/oscillator.md) with equations, a PNG plot and a vector PDF plot.
3. **Save to** resets to the Markdown file’s folder each time you select a file. Use **Browse** for a different folder. Select A4 or US Letter and check **Also save LaTeX** if you want editable source.
4. Click **Convert to PDF**. The PDF opens automatically in your default viewer. **Open PDF** stays available to reopen it or retry if the viewer fails to start.

The app asks before replacing files. If a viewer locks a PDF, close it before converting again or choose another output folder.

## Run from source

For the command line, development or a manual desktop install, follow the instructions for [Linux](#linux-ubuntu), [Windows](#windows-x64) or [macOS](#macos).

| Feature | What to install |
| --- | --- |
| Markdown to LaTeX (`--tex-only`) | Python 3.10 or newer and [Pandoc](https://pandoc.org/installing.html) (tested with 3.9). The CLI uses only the Python standard library. |
| PDF output | Also install LuaLaTeX (`lualatex`) with the TeX packages and fonts below. Full TeX Live or MacTeX includes them. |
| Desktop app | Also install GTK 3, [PyGObject](https://pygobject.gnome.org/getting_started.html) (`gi`) and librsvg for the icon. Use a graphical session and set a default PDF viewer for automatic opening. |

Run the commands from the project folder. The converter looks for Pandoc under `.tools/pypandoc/files` first, then on `PATH`. If you already have Pandoc 3.9 on `PATH`, skip the Pandoc installation step.

### Linux (Ubuntu)

```bash
sudo apt update
sudo apt install python3 python3-pip
python3 -m pip install --target .tools --only-binary=:all: --no-deps pypandoc-binary==1.17
```

For PDF output, install the TeX packages and fonts.

```bash
sudo apt install texlive-luatex texlive-latex-recommended texlive-latex-extra \
  texlive-fonts-recommended lmodern fonts-linuxlibertine fonts-lato fonts-dejavu
```

For the desktop app, use the system Python so it can find the GTK bindings.

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 librsvg2-common
/usr/bin/python3 md2pdf_gui.py
```

### Windows (x64)

Install Pandoc from PowerShell. For PDF output, install [TeX Live for Windows](https://tug.org/texlive/windows.html) with the full scheme. Open a new PowerShell window and check that `pandoc --version` and `lualatex --version` work.

```powershell
winget install --source winget --exact --id JohnMacFarlane.Pandoc
```

For the CLI alone, install [Python for Windows](https://www.python.org/downloads/windows/) and use `py -3` in place of `python3` in the examples.

For the desktop app, install [MSYS2](https://www.msys2.org/). From PowerShell in the project folder, start UCRT64 with access to the Windows tools.

```powershell
C:\msys64\msys2_shell.cmd -ucrt64 -here -use-full-path
```

Run `pacman -Syu` in UCRT64. If prompted to restart, reopen it with the same command and repeat the update. Install the desktop packages and launch with **UCRT64 Python** so the GTK bindings and Python match.

```bash
pacman -S --needed mingw-w64-ucrt-x86_64-python mingw-w64-ucrt-x86_64-python-gobject \
  mingw-w64-ucrt-x86_64-gtk3 mingw-w64-ucrt-x86_64-librsvg
python md2pdf_gui.py
```

### macOS

Use [Homebrew](https://brew.sh/) for Python and Pandoc. For PDFs, install [MacTeX](https://formulae.brew.sh/cask/mactex-no-gui) and reopen Terminal.

```bash
brew install python pandoc
brew install --cask mactex-no-gui
```

For the desktop app, install GTK and launch with Homebrew Python.

```bash
brew install pygobject3 gtk+3 librsvg
"$(brew --prefix)/bin/python3" md2pdf_gui.py
```

### Smaller TeX installations

If you use TinyTeX, the [platform checks](.github/workflows/platforms.yml) install these packages with `tlmgr`.

```sh
tlmgr update --self
tlmgr install collection-luatex unicode-math fontspec lm lm-math dejavu libertine lato titlesec needspace fancyhdr lastpage truncate enumitem fvextra caption booktabs footnotehyper bookmark xurl microtype parskip upquote
```

The template uses Linux Libertine O and Lato, with DejaVu Serif and Sans as fallbacks. DejaVu Sans supplies symbols and DejaVu Sans Mono supplies code. The first PDF can take longer while LuaLaTeX builds its font cache.

For short documents, md2pdf can finish in one LuaLaTeX pass when the log confirms a single page and no unresolved references. Longer documents, tables and cross-references still use additional passes to settle layout and page totals. Each conversion starts in a fresh temporary folder.

## Command line

```bash
python3 md2pdf.py examples/oscillator.md -o output/demo
python3 md2pdf.py report.md --pdf-only --paper letter
python3 md2pdf.py report.md --tex-only -o output/source
```

The default command creates both PDF and TeX beside the source. Use `--force` to replace existing outputs. Compilation errors and missing glyphs stop conversion before new files are published. Check overflow warnings before printing. TeX-only mode skips compilation.

## Document tips

- Use `$...$` or `\(...\)` for inline math and `$$...$$` or `\[...\]` for display math.
- Put a captioned image on its own line, for example `![A plot](figures/plot.png){width=90%}`. Keep figures with the Markdown file. For manual TeX builds, run LuaLaTeX from the Markdown directory so relative paths resolve.
- Adjust the layout in [print.tex](print.tex) and table formatting in [review.lua](review.lua).

Use trusted local documents. The converter disables shell escape, but TeX can still read local files. Conversion runs locally without an AI service.

## Tests

[GitHub Actions](https://github.com/MISC-THU/md2pdf/actions/workflows/platforms.yml) runs the CLI and desktop tests on Ubuntu, Windows Server (MSYS2 UCRT64) and macOS (Apple Silicon). The tests convert synthetic documents and inspect real PDFs. They simulate the external viewer launch to check automatic opening, manual reopening and retry behavior.

For tests only, install Poppler (`pdfinfo`, `pdftotext` and `pdfimages`). Use the desktop Python and a graphical session for the GTK tests.

| System | Install test tools | Run all tests |
| --- | --- | --- |
| Ubuntu | `sudo apt install poppler-utils` | `/usr/bin/python3 -m unittest discover -s tests -v` |
| Windows UCRT64 | `pacman -S --needed mingw-w64-ucrt-x86_64-poppler` | `python -m unittest discover -s tests -v` |
| macOS | `brew install poppler` | `"$(brew --prefix)/bin/python3" -m unittest discover -s tests -v` |

On headless Ubuntu, install `xvfb` and `xauth` and prefix the test command with `xvfb-run -a`. NumPy and Matplotlib are only needed to regenerate the included plots with `python3 examples/plot.py`.

## Build the installers

Use a clean checkout on the target operating system. Follow the [installer workflow](.github/workflows/installers.yml) to prepare a fresh TinyTeX tree, install the template packages and build the LuaLaTeX format. Run `python packaging/build.py` with the build dependencies for your platform. The build downloads and verifies the Pandoc archive, copies the TeX files and creates the installer in `dist/`.

Each job installs its package and launches the GUI with an empty tool search path. The test checks that both tools come from the app, converts the example and checks the numbered equations and figures in the PDF and the editable LaTeX. It records the viewer request without launching an external viewer.

## License

md2pdf uses [MIT + NO CLAUDE, MITNC-1.0](LICENSE) ([license template](https://github.com/the-shop/mitnc)). Bundled third-party programs, libraries, packages and fonts retain their own licenses. See `runtime/README.md2pdf` in the installed app and the source archives on the [release page](https://github.com/MISC-THU/md2pdf/releases).
