# Information Systems manuscript

Build the submission manuscript from this directory with a complete TeX Live installation. The source bundles the Elsevier class, its numbered BibTeX style, and the executable SQL listing used in Appendix B.

~~~sh
latexmk -pdf -interaction=nonstopmode -halt-on-error manuscript.tex
~~~

The manuscript uses the single-column Elsevier 3p layout. The appendix candidate table occupies the full text width. The cover letter and editable highlights are supplied as separate files.
