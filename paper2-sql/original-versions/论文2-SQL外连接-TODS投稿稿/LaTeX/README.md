# ACM TODS review manuscript

The main file is **manuscript.tex**. Compile from this directory with a complete TeX Live 2026 installation.

~~~sh
latexmk -lualatex -interaction=nonstopmode -halt-on-error manuscript.tex
~~~

The source includes the unmodified CTAN acmart 2.21 class and its ACM bibliography style. TeX Live must supply the class dependencies, including the ACM fonts. The bibliography is in references.bib. The DuckDB listing is read from duckdb-case.sql.

This source produces the anonymous, single-column review manuscript with line numbers. The class option nonacm suppresses unassigned publication metadata. The ACM Reference Format block and the ACM bibliography style are retained.
