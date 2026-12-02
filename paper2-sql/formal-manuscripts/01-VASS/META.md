# 论文2 新稿一 · 高维 VASS 矩阵 Zariski 闭包 — arXiv 投稿元数据

- **标题（与稿件原文一致）**：Matrix Zariski Closures for High-Dimensional Vector Addition Systems
  - 副标题（稿内 \large 行）：Singular Cover Closure and Decompositions for Exact Reachability
  - arXiv 标题栏建议写作：Matrix Zariski Closures for High-Dimensional Vector Addition Systems: Singular Cover Closure and Decompositions for Exact Reachability
- **作者**：Yang Li（School of Computer Science, Xi'an University of Posts and Telecommunications）
- **摘要（原文摘录）**：
  > Consider a vector addition system with states whose transitions carry rational matrices. Each accepting run yields the product of its matrices in run order. The Zariski closure of these products determines every polynomial relation that holds over the accepted runs. We prove that this closure is computable for coverability acceptance in arbitrary counter and matrix dimensions, with unrestricted singular and noncommuting matrices. An exterior-power pairing bounds the length of increasing sequences of cuts that fail to contain a rank-stable pump. A controlled form of Dickson's lemma then gives an effective reduction to systems with fewer counters. For exact reachability acceptance, we compute the closure for invertible labels by retaining the correlations between the perfect components of a reachability decomposition. We extend this algorithm to finite row-space orbits and give two further decompositions allowing unboundedly many singular transitions. One applies when the resources shared between one-dimensional cycle directions admit a finite product decomposition. The other detects finite sets of interface markings on accepting runs. Counterexamples delimit each method, including an instance where all terminal congruence approximations together fail to recover the exact closure.
- **建议分类**：主分类 **cs.LO**；交叉分类 cs.FL
- **comments 字段素材**：12 pages（article 类、letterpaper；随包附电脑端编译的 manuscript-pc.pdf，pdfinfo 实测 12 页）
- **版本说明**：论文2「epoch 级」新线于 2026-12-02 拆分写成的两篇正式长稿之一（电脑 `论文复现验证2\论文2-双篇正式稿\01-VASS\`）。尚未投任何期刊。源码为该目录的 manuscript.tex 原件（scp 只读取回，未改动电脑文件）。
- **源码校验**：
  - 单文件稿：无 \input / \includegraphics / \bibliography 外部引用；参考文献为内嵌 thebibliography（20 条）。**缺失 0 项**。
  - 宏包仅 geometry、amsmath/amssymb/amsthm、microtype、booktabs、hyperref，均为 arXiv TeX Live 自带。
  - **未在本地重新试编译**（tectonic 宏包束被代理 403 拦截）；但该稿已在电脑端由 Codex 用 tectonic 编译成交付 PDF，本包以 pdfinfo 核实其页数与文件完整性。
- **首次投稿 endorsement**：需要在 **cs.LO** 分类的背书。
