# A Fractional–Integral Separation for Online Bipartite Matching at Every Bounded Online Degree

Yang Li, School of Computer Science, Xi'an University of Posts and
Telecommunications (li785755@gmail.com, ORCID: 0009-0008-1301-0917).

Preprint, December 14, 2026. Zenodo DOI:
[10.5281/zenodo.25184016](https://doi.org/10.5281/zenodo.25184016)
(CC BY 4.0). The published PDF is on Zenodo; this folder archives the
LaTeX source and the verification programs. The PDF SHA-256 is recorded
in `SHA256SUMS.txt`.

## Result

The paper proves the Bhangale–Chakraborty–Harsha conjecture that
I(d) < F(d) for every d >= 2 in unweighted online bipartite matching
with maximum online degree d, via a finite oblivious distribution and
a policy-independent conditional transition law for unoccupied-vertex
counts. The separation is at least (1-1/d)^(2d-1)/d^2; a
correlated-retirement construction determines the asymptotic order
F(d) - I(d) = Theta(1/d), with the scaled gap between
(3 log(3/2) - 1)/(2e) and 1/(2e). For d = 3, I(3) < 0.684224533391
versus F(3) = 19/27, and a distribution on nine vertices per side
already separates (511/729 < 513/729).

Scope limits: the exact value of I(d) for d >= 3 and the leading
constant of the Theta(1/d) gap remain open. This is a preprint and has
not been peer reviewed.

## Files

- `main.tex` — LaTeX source (pdflatex; geometry, amsmath, amssymb,
  amsthm, hyperref, booktabs).
- `verify_separation.py` — exact rational verification: Table 1
  bounds, the d=2 limit, the charging identity, full enumeration of
  the 1944 draws of the d=3, t=2 distribution with perfect-matching
  certificates, the optimal-policy dynamic program (optimum exactly
  511/729), and Lemma 7 / Theorem 6 numerics. Python 3, standard
  library only, about one minute.
- `verification-output.txt` — script output for this deposit.
- `METADATA.md`, `SHA256SUMS.txt` — deposit metadata and hashes.
