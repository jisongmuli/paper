# 双篇正式稿 / Two Formal Manuscripts

论文 2 项目的第三阶段成果：由原 SQL 外连接研究线分出的**两篇全新独立论文**的正式长稿（英文）。2026-12-02 定稿；经《序对计数定理》§6.2 独立终审并完成一处实质修补（接受条件显式要求暂存计数器 Processed 在终点清零，修补逐位置保持每个有限模型的颜色字），26,244 组计数器搬运检查与 1,093 个矩阵词测试全部通过。终审与复算记录见 `终审/`。

Two new, independent formal manuscripts (in English) split from the Paper 2 research line, finalized 2026-12-02 after an independent final review of §6.2 of the Ordered Pair Counting Theorem and one substantive repair (the acceptance condition now explicitly requires the staging counter Processed to be empty at the end; the repair preserves the colour word of every finite model position by position). All 26,244 counter-transport checks and 1,093 matrix-word tests pass; see `终审/`.

## 论文 1 · `01-VASS/`

**Matrix Zariski Closures for High-Dimensional Vector Addition Systems — Singular Cover Closure and Decompositions for Exact Reachability**

任意维、一般奇异且非交换矩阵下的 VASS 覆盖闭包（Cover Closure），以及四类精确可达闭包的结构条件与算法；一般奇异情形的 Reach Closure 仍是开放问题。12 页。

The matrix Zariski (cover) closure of high-dimensional vector addition systems for general singular, non-commuting matrices, with structural conditions and algorithms for four classes of exact-reachability closures. The general singular Reach Closure remains open. 12 pages.

- 定稿 PDF / Final PDF (Zenodo): **doi:10.5281/zenodo.24741973**
- 本文件夹含 `manuscript.tex`（LaTeX 源码）与 `META.md`（元数据说明）。

## 论文 2 · `02-SQL/`

**Two Structural Axes of SQL Bag Equivalence — Graph Dichotomies, Guarded Counting, and Ordered Two-Variable Counting Ideals**

SQL 袋等价的双轴结构理论：数据图的三项精确二分、守卫计数，以及有序双变量的全次数计数理想；有序计数所需的幂幺矩阵闭包证明收入附录，可独立审阅。查询轴覆盖稿中明确列出的语法与约束组合。17 页。

A two-axis structural theory of SQL bag equivalence: an exact three-way dichotomy for data graphs, guarded counting, and full-degree counting ideals for ordered two-variable logic; the appendix gives the unipotent-matrix closure proof needed for ordered counting, independently checkable. 17 pages.

- 定稿 PDF / Final PDF (Zenodo): **doi:10.5281/zenodo.24742147**
- 本文件夹含 `manuscript.tex`（LaTeX 源码）与 `META.md`（元数据说明）。

## 未随本批推送的二进制件 / Binaries not in this snapshot

下列二进制件不在连接器快照推送范围内，已在 Zenodo 定稿存档，后续以 git 直推补入：

The following binaries are outside the connector snapshot format; the final PDFs are archived on Zenodo (DOIs above) and the files will be added later by a direct git push:

- `01-VASS/manuscript.pdf`（119,105 B）
- `02-SQL/manuscript.pdf`（153,337 B）
- `两篇正式稿与离线复算.zip`（381,380 B，两篇正式稿与离线复算交付包）

## 附带文件 / Also included

- `交付说明.md` — 交付说明（两篇成稿、终审结论与复算一致性）。
- `离线复核.json` — 离线复核结果。
- `终审/` — 《序对计数定理》与《计数器系统矩阵恒等》全文、§6.2 独立终审记录、复算脚本 `check_ordered_interface.py` 与 `复算结果.json`。
