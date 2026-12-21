# md2pdf

Turn Markdown into a printable PDF on your computer. The desktop app and command line use Pandoc and LuaLaTeX to render equations, figures, tables, code, links and checklists.

![Markdown to PDF desktop window](examples/desktop.png)

## Setup on Ubuntu

Use Python 3.10 or later. Run the following from the project directory. The desktop app uses GTK 3. The command line works without GTK.

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 librsvg2-common python3-pip \
  texlive-luatex texlive-latex-extra texlive-fonts-recommended \
  fonts-linuxlibertine fonts-lato fonts-dejavu poppler-utils
python3 -m pip install --target .tools pypandoc-binary==1.17
```

If you already have Pandoc 3.9 on your path, skip the pip command. The converter checks the local installation first.

## Desktop app

```bash
python3 md2pdf_gui.py
```

1. Choose a Markdown file or drop it onto the window.
2. Keep the default folder beside the source or choose another with **Browse**.
3. Select A4 or US Letter. Check **Also save LaTeX** if you want editable source.
4. Click **Convert to PDF**. The finished PDF opens automatically in your default viewer. Use **Open PDF** to reopen it.

The app asks before replacing files. Use [the sample document](examples/oscillator.md) to try both a PNG plot and a vector PDF plot.

## Command line

```bash
python3 md2pdf.py examples/oscillator.md -o output/demo
python3 md2pdf.py report.md --pdf-only --paper letter
python3 md2pdf.py report.md --tex-only -o output/source
```

The default command creates both PDF and TeX beside the source. Use `--force` to replace existing outputs. Compilation errors and missing glyphs stop conversion before the new files are published. Check overflow warnings before printing. TeX-only mode skips compilation.

## Document tips

- Use `$...$` or `\(...\)` for inline math and `$$...$$` or `\[...\]` for display math.
- Put a captioned image on its own line, for example `![A plot](figures/plot.png){width=90%}`. Keep figures with the Markdown file. For manual TeX builds, run LuaLaTeX from the Markdown directory so relative paths resolve.
- Adjust the layout in [print.tex](print.tex) and table formatting in [review.lua](review.lua).

Use trusted local documents. The converter disables shell escape, but TeX can still read local files. Conversion runs locally without an AI service.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests use synthetic inputs and Poppler tools. Desktop tests require a display. To regenerate the plots, install NumPy and Matplotlib and run `python3 examples/plot.py`.

## License

[MIT + NO CLAUDE, MITNC-1.0](LICENSE) · [License template](https://github.com/the-shop/mitnc)
