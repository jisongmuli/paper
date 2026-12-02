# LaTeX source

The source uses ACM acmart 2.21 (2026-11-01). Install this class and its dependencies from a current TeX Live or MiKTeX distribution. Keep paper.tex, ccs.tex and references.bib together. The generated paper.bbl is included for workflows that request it. The DOI and publisher-assigned metadata are left to ACM. The acmsmall layout suppresses the class's default mock volume, issue and publication date.

The default entry point is the TOPLAS acmsmall layout.

~~~sh
latexmk -pdf paper.tex
~~~

For initial review under ACM's generic manuscript style, create a temporary entry file next to paper.tex, for example review.tex containing the following, and run latexmk -pdf review.tex.

~~~tex
\def\ACMInitialReview{1}
\input{paper.tex}
~~~

For anonymous review add \def\ACMAnonymous{1} before \input. Use only the appropriate variant requested by the journal's current workflow. The source retains the author information for the named variant. For corresponding author metadata, once the author confirms the role and contact, add \correspondingauthor after \author{Yang Li} and an \email{...} with the actual address after \affiliation.

The delivered files were built with the same class and BibTeX style via Tectonic. A current TeX distribution may reflow a few lines according to its engine and font versions.

For v3, keep figure-1.tex, figure-2.tex and figure-3.tex beside paper.tex and install PGF/TikZ. The corresponding generator and graph checks are in v3/figures.py in the artifact.
