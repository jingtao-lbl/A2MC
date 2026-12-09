#!/bin/bash
# Render a case's markdown reports to PDF, each beside its markdown with the same stem.
#
# visibility: public
#
# Each argument is a report folder (every *.md in it is rendered, a figure's *.caption.md excepted)
# or a case's reports/ folder (every dated YYYYMMDDx_topic/ folder in it is rendered; the folder's
# own README.md is not). The PDF is a snapshot: commit it again after the markdown changes.
#
# pandoc is taken from PATH, else from the pypandoc package of the A2MC Python environment
# ($A2MC_VENV, which the machine config exports); pdflatex from PATH, else from a texlive module.
# Two companion files beside this script shape the output:
#   render_report_pdfs.header.tex   keeps each figure with its bold caption paragraph (the caption
#                                   is markdown text, not a LaTeX \caption), sets tables smaller and
#                                   maps the Unicode minus sign;
#   render_report_pdfs.filters.lua  sizes each table's columns by the text they hold, no narrower
#                                   than their longest word, and lets inline paths break after
#                                   / _ . - : with no hyphen added.
# pandoc builds the PDF in a temporary directory, so TMPDIR is pointed at the repository's tmp/.
#
# Usage:
#   source use_cases/<Model>_<Case>/config/<case>_config.sh     # sets A2MC_VENV when pandoc is not on PATH
#   bash tools/render_report_pdfs.sh use_cases/<Model>_<Case>/reports
#   bash tools/render_report_pdfs.sh use_cases/<Model>_<Case>/reports/<YYYYMMDDx_topic> [...]
#
# Exit: 0 every document rendered, 1 one or more failed, 2 a tool or argument is missing.
#
# Author: Jing Tao with Claude
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(git -C "$HERE" rev-parse --show-toplevel)"
[ $# -gt 0 ] || { sed -n '2,25p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 2; }

if ! command -v pandoc >/dev/null; then
  PD="$("${A2MC_VENV:-/nonexistent}/bin/python" -c 'import pypandoc; print(pypandoc.get_pandoc_path())' 2>/dev/null)"
  [ -x "$PD" ] || { echo "pandoc not found: put it on PATH, or source a site config so A2MC_VENV names a Python with pypandoc"; exit 2; }
  export PATH="$(dirname "$PD"):$PATH"
fi
command -v pdflatex >/dev/null || module load texlive 2>/dev/null || true
command -v pdflatex >/dev/null || { echo "pdflatex not found: install TeX or load a texlive module"; exit 2; }
export TMPDIR="$REPO/tmp/pandoc_tmp"
mkdir -p "$TMPDIR"

docs=()
for arg in "$@"; do
  [ -d "$arg" ] || { echo "not a folder: $arg"; exit 2; }
  d="$(cd "$arg" && pwd)"
  if [ "$(basename "$d")" = "reports" ]; then
    for f in "$d"/[0-9]*/*.md; do docs+=("$f"); done
  else
    for f in "$d"/*.md; do docs+=("$f"); done
  fi
done

fail=0
for md in "${docs[@]}"; do
  [ -f "$md" ] || continue
  case "$md" in *.caption.md) continue ;; esac
  d="$(dirname "$md")"; name="$(basename "$md" .md)"
  if out="$(cd "$d" && pandoc "$name.md" -o "$name.pdf" --pdf-engine=pdflatex \
        -V geometry:margin=1in -V fontsize=11pt \
        -V colorlinks=true -V linkcolor=blue -V urlcolor=blue \
        -H "$HERE/render_report_pdfs.header.tex" --lua-filter="$HERE/render_report_pdfs.filters.lua" \
        --syntax-highlighting=tango 2>&1)"; then
    echo "wrote ${d#$REPO/}/$name.pdf"
    [ -n "$out" ] && echo "$out" | grep -v -i -E 'overfull|underfull' | sed 's/^/    /' | head -5
  else
    echo "FAILED ${d#$REPO/}/$name.md"
    echo "$out" | tail -15 | sed 's/^/    /'
    fail=1
  fi
done
exit $fail
