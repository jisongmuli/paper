# ACM TODS 转投修订说明

2026-11-22。以《Finite Counterexamples for Local Predicate Rewrites in Nested SQL Outer Joins》深度研究稿为底本。作者已定刊 ACM Transactions on Database Systems，本轮材料待作者确认。

## 指令审验

- **定刊依据。** 高校公开的 2025 年中科院分区附件，以及武汉大学图书馆单刊记录，均支持两刊的计算机科学大类为二区。JCR 只供参考。投稿定位按作者确定的理论契合优先执行，未以任何预估录用率作决定。［[2025 分区高校公示及附件 6](https://ylxy.nwafu.edu.cn/tzgg/8192f9eaa0af46fe9015a5050ccc0fdc.htm) · [TODS 单刊记录](https://topj.lib.whu.edu.cn/show.asp?cat=sci&id=4680) · [VLDB Journal 单刊记录](https://topj.lib.whu.edu.cn/show.asp?cat=sci&id=4411)］
- **投稿格式。** ACM 作者通用指南要求 LaTeX 送审稿使用单栏 manuscript 模式。按 TODS 已公开的双匿名作者说明制作送审 PDF 与匿名 LaTeX 源。独立向编辑部提供实名投稿信。TODS 的当前专刊指南网页返回 403，本地材料依据可访问的 ACM 作者指南、TODS 公开评审说明与 CTAN 正式模板制作。［[ACM 投稿指南](https://prod-www.acm.bloomreach.cloud/publications/authors/submissions) · [TODS 作者匿名说明](https://www2.cs.arizona.edu/~rts/pubs/TODS07.pdf) · [acmart 正式发行](https://www.ctan.org/tex-archive/macros/latex/contrib/acmart)］
- **附录表。** 原 Table 8 表头后已有换行和分隔线。待修的是窄单栏排版。双栏底本中的跨栏需求在 ACM 单栏送审版里对应通栏，表格用标准浮动体占用全正文宽度。

## 改动对照

| 位置 | 本轮修订 |
| --- | --- |
| 封面与全稿 | 改为 acmart 2.21 的 manuscript、review、anonymous 模式。启用类自带的 nonacm 选项隐藏尚未分配的卷期与 DOI，保留 ACM Reference Format。补 ACM CCS 分类，23 条参考文献转为 ACM BibTeX 样式。匿名文本保留 AI 工具使用声明、单作者贡献和利益冲突声明。姓名、单位、邮箱、ORCID、无基金资助及利益冲突声明写入编辑部投稿信。 |
| 引言与投稿信 | 主贡献写成可计算的逐表有限反例界、精确最小反例及指数下界、等价判定复杂度三项。历史故障、检查型 SQL 入口、VeriEQL 与 QED 作为支撑。 |
| §5.3，图 6，第 13 页 | 新增 QBF 信号流图，展示从左输入和递归阶段到信号种子、守卫链和根输出的关系。标明角色 0 的真值信号与其他角色的可用性标记。 |
| 附录 A，表 8，第 24 页 | PostgreSQL 六条候选表改为全宽排版。六条取舍及 9df8f903eb67 原四席第 4 项保留。 |
| §6.2 与附录 B，第 24 页 | 新增 DuckDB issue #24540 / PR #25211 的可执行规范化查询对。真实故障的过滤移动与原证据一致，附录实例使用原工件中的缩小见证。原式返回空袋，移动过滤后返回一份 (0, NULL, NULL)。 |
| §6.7 | 与底本逐字节一致。Calcite 只覆盖 QED 随附的 444 组规则，QED 只覆盖为本实验构造的 205 个相关安全对照。 |

## 离线核验

- 从工件核对 25 个数学定义、定理、命题、推论及证明块。比较时只忽略排版的证毕命令和图的替代文字。原有求解器范围段落逐字节一致。
- SQLite 重放新附录的缩小见证。所展示的两条 SQL 也在 1,000 个含空表、NULL 和重复行的小数据库上与工件对应查询逐一比较。
- 重新检查归档的 VeriEQL 模型、QED 的 205 条诊断输出和 Calcite 筛查。离线重放六组指数反例及删除检查、211 项 QBF 检查、1,216 项 SQL 前端检查。
- 24 页匿名送审稿和 1 页投稿信均以 TeX Live 2026 的 LuaLaTeX 编译。逐页渲染核对版面，并检查匿名稿的正文、PDF 元数据和 LaTeX 源均无作者联系方式。
- 本地复算工件保留旧版实名稿和原始证据，用于检查与复算。匿名送审稿与匿名 LaTeX 源另供投稿准备，实名投稿信仅供编辑部。
