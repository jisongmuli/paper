# Information Systems 平行稿修订说明

2026-11-22。底本为《Finite Counterexamples for Local Predicate Rewrites in Nested SQL Outer Joins》的 TODS 稿。本文件夹单独存放 Information Systems 版本，供作者比较和选刊。

## 指令审验

- **期刊与分区。** 核对 ISSN 0306-4379。西北农林科技大学公示附件的 2025 年中科院分区表列计算机科学大类三区。2026 年发布的 JCR 采用 2025 年数据，计算机科学：信息系统类别为 Q2（105/266）。本次备稿采用作者已确认的档位。［[高校公示及附件 6](https://ylxy.nwafu.edu.cn/tzgg/8192f9eaa0af46fe9015a5050ccc0fdc.htm) · [2025 JCR 类别记录](https://www.sci365.cn/journals/information-systems-03064379/)］
- **出版路线与范围。** 该刊提供订阅和付费 OA 选项。出版社期刊主页的 2026 年 1 月存档明确列明订阅发表不向作者收取发表费。本版按订阅路线准备。期刊范围包括数据管理理论与查询处理，稿件以真实优化器的外连接故障说明研究动机。［[Elsevier 期刊简介](https://shop.elsevier.com/journals/information-systems/0306-4379) · [期刊主页存档](https://web.archive.org/web/20260107215116id_/https://www.sciencedirect.com/journal/information-systems)］
- **作者指南。** ScienceDirect 实时指南返回 403。核对了 2024 年官方网页存档、2026 年 11 月的指南摘录及 Elsevier 当前通用政策。能交叉核验的要求包括单匿名评审、数字顺序引文、独立 Highlights 和按附录编号。单栏 LaTeX 采用官方 elsarticle 模板。［[指南官方网页存档](https://web.archive.org/web/20240422095307id_/https://www.sciencedirect.com/journal/information-systems/publish/guide-for-authors) · [近期指南摘录](https://journalcompass.com/journals/information-systems-03064379.html#submission) · [Elsevier LaTeX 说明](https://www.elsevier.com/researcher/author/policies-and-guidelines/latex-instructions)］
- **现稿三项小修。** TODS 底本已有全宽候选表、DuckDB 查询对和 QBF 信号流图。本版保留三项内容并调整显示体例。

## 与 TODS 版的差异

| 位置 | Information Systems 版本 |
| --- | --- |
| 题名页与全文 | 改用 elsarticle 3.5 单栏 3p 版式。单匿名稿显示实名、机构、通讯邮箱及 ORCID。按学院公开地址补列韦郭路和邮编 710121。保留原摘要和 5 个关键词，去除 ACM CCS 与 ACM 书目信息块。 |
| 参考文献 | 沿用同一份 23 项 BibTeX 文献数据，改用 elsarticle-num 按首次引文顺序编号。 |
| §5.3 与附录 | 保留 QBF 信号流图、DuckDB 规范化 SQL 和见证。PostgreSQL 附录表按全正文宽度排版，改用表 A.1 编号，六条取舍和原四席第 4 项保留。 |
| §6 和 §6.7 | 增列一段说明工具辅助和可复算结果的来源。实验小节仅调整附录交叉引用格式，文字结论和表数据与底本一致。Calcite 的 444 组仍限 QED 随附的规则，205 组仍限该批构造的安全对照。 |
| 文末声明 | 采用 Elsevier 的 CRediT 栏目并单列资助、利益冲突、AI 使用与数据代码可用性。按出版社政策，在解释性图的图注披露 Codex 对 LaTeX 排版的辅助。整体 AI 声明保留对证明、实现、验证和写稿的辅助说明。已知产品与模型系列已列出，历史图稿的具体模型构建版本未记录。［[Elsevier AI 政策](https://www.elsevier.com/about/policies-and-standards/generative-ai-policies-for-journals)］ |
| 投稿信与 Highlights | 投稿信围绕数据管理和查询处理，主述逐表有限反例界、最小反例下界和复杂度刻画。用 SQL 入口、既有历史故障重放和同后端消融支撑。另备 5 条可编辑 Highlights，最长 73 个字符。 |

题名页机构邮寄地址依据学院公开信息。［[西安邮电大学计算机学院](https://cs.xupt.edu.cn/info/1073/1355.htm)］

**待作者最终确认**：无资助、无利益冲突、单作者全贡献的声明，通讯地址及 AI 使用声明。稿件与工件当前用于备稿，最终选刊及投稿由作者决定。

## 离线复算

- 从工件中解包核验了 25 个数学块。比较排除了图注里新增的辅助声明和排版标记。实验小节和表数据保持一致，§6.7 文件逐字节一致。
- 重放 DuckDB 附录 SQL。缩小见证使原式返回空袋、移动过滤后返回一份 (0, NULL, NULL)。1,000 个小数据库上与归档查询对一致。
- 复算 VeriEQL 的归档模型和表格、QED 的 205 条归档状态、Calcite 的 444 组筛查、六组指数反例及单行删除、211 项 QBF 检查和 1,216 次 SQL 前端对照。时间表由归档样本重建。
- 本地复算包包含旧版稿件及原始证据，另有独立 LaTeX 源包和本版 PDF。

## 交付核验

稿件 PDF 共 24 页，投稿信 1 页。已检查题名页、图 6（第 12 页）、附录通栏表 A.1 与可运行 SQL（第 24 页）的版面。LaTeX 和文献编译日志无警告。与备稿前记录的 SHA-256 逐一比对，TODS 版全部 30 个文件（含复算工件）一致。
