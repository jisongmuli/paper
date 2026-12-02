# 论文2 新稿二 · SQL 袋等价双轴结构理论 — arXiv 投稿元数据

- **标题（与稿件原文一致）**：Two Structural Axes of SQL Bag Equivalence
  - 副标题（稿内 \large 行）：Graph Dichotomies, Guarded Counting, and Ordered Two-Variable Counting Ideals
  - arXiv 标题栏建议写作：Two Structural Axes of SQL Bag Equivalence: Graph Dichotomies, Guarded Counting, and Ordered Two-Variable Counting Ideals
- **作者**：Yang Li（School of Computer Science, Xi'an University of Posts and Telecommunications）
- **摘要（原文摘录）**：
  > SQL bag equivalence asks whether two queries return each row with the same multiplicity on every legal finite database. We separate the support of a database from the positive multiplicities of its stored tuples. After this separation, equivalence reduces to a finite family of equalities between counts of satisfying assignments. On the data axis, for a fixed minor-closed class of support graphs, the resulting decidability thresholds are bounded treewidth with equality, bounded matching number with a free linear order, and bounded vertex count with Presburger comparisons. Each decidable case has a computable bound on counterexample rows per table. One outermost bag difference or bag intersection separates freely repeatable inputs from key-controlled inputs. On the query axis, we prove decidability of assignment-count comparison in guarded-negation logic with constants, and obtain undecidability when selected functionality or comparison features are added. Two-variable counting logic recovers decidability for several key and foreign-key constraints. In this logic, with equality or one linear order and its successor, we compute a finite basis for all polynomial identities among given counts of unary and binary definable sets. The ordered construction preserves the entire word of vertex colors and computes its ordered-pair statistics by unipotent matrix products.
- **建议分类**：主分类 **cs.DB**；交叉分类 cs.LO
- **comments 字段素材**：17 pages（article 类、letterpaper；随包附电脑端编译的 manuscript-pc.pdf，pdfinfo 实测 17 页）
- **版本说明**：论文2「epoch 级」新线于 2026-12-02 拆分写成的两篇正式长稿之二（电脑 `论文复现验证2\论文2-双篇正式稿\02-SQL\`）。其中 §6.2（序对计数定理）已经过独立终审并做一处实质修补：颜色字归约的接受条件除检查 Cut 外，还显式要求暂存计数器 Processed 在终点清零，修补后证明逐位置保持原颜色字；终审记录与复算材料在电脑 `论文2-双篇正式稿\终审\`。尚未投任何期刊。源码为该目录 manuscript.tex 原件（scp 只读取回）。
- **源码校验**：
  - 单文件稿：无 \input / \includegraphics / \bibliography 外部引用；参考文献为内嵌 thebibliography（30 条）。**缺失 0 项**。
  - 宏包仅 geometry、amsmath/amssymb/amsthm、microtype、booktabs、hyperref，均为 arXiv TeX Live 自带。
  - **未在本地重新试编译**（tectonic 宏包束被代理 403 拦截）；该稿已在电脑端编译成交付 PDF，本包以 pdfinfo 核实页数。
- **首次投稿 endorsement**：需要在 **cs.DB** 分类的背书（与论文2 原稿共用同一分类背书即可）。
