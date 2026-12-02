# paper — 研究资料存档 / Research Archive

本仓库汇总李阳（Yang Li，西安邮电大学软件工程硕士研究生，导师王小银）的四条研究线的**文本资料**：三篇论文与燃烧数猜想长程研究计划。2026-12-02 汇编并公开。

This repository archives the **text materials** of four research lines by Yang Li (master's student in Software Engineering, Xi'an University of Posts and Telecommunications; advisor: Xiaoyin Wang): three papers and the long-running Burning Number Conjecture programme. Assembled and published on 2026-12-02.

## 文件夹地图 / Map

| 文件夹 Folder | 内容 Contents |
|---|---|
| `paper1-egraph/` | 论文 1：低树宽下 E-Graph 副作用安全精确提取（EffSafe）。投 TOPLAS（稿号 TOPLAS-00106-2026，2026-11-25 被拒，修订中）。子文件夹与本地来源同名：`paper-egraph-submit`（投稿包）、`paper-egraph-review`（复核包，ZIP 已解开取文本）、`paper-verified-code`（任务书与核验记录）。Paper 1: side-effect-safe exact extraction from E-graphs under low treewidth (TOPLAS submission; desk-rejected, under revision). |
| `paper2-sql/` | 论文 2：嵌套 SQL 外连接中局部谓词改写的有限反例（投 Information and Computation，稿号 YINCO-D-26-00824，2026-11-28 被拒）及其后续研究线（该项目共三篇：外连接原稿＋双篇正式稿）。`original-versions/`＝各投稿/修订版本的文本（按来源文件夹保真）；`research-lines/`＝八条后续研究线（非对齐研究、双轴边界、可判定性边界、序对计数、树宽二分、统一判定框架、独立终审与奇异可达、高维覆盖闭包）；`formal-manuscripts/`＝双篇正式稿（01-VASS、02-SQL）与《序对计数定理》§6.2 独立终审记录。Paper 2: finite counterexamples for local predicate rewrites in nested SQL outer joins, its submitted/revised versions, eight follow-up research lines, and the two formal manuscripts (VASS / SQL) with the §6.2 final-review records. |
| `paper3-path-forest-burning/` | 论文 3：路径森林图燃烧按分量数 p 的 FPT（投 Discrete Applied Mathematics，稿号 DA21735，2026-11-23 投稿）。此处只收与 DAM 投稿直接相关的材料（最终投稿包、投稿准备与成稿文档；Zenodo 数据包 doi:10.5281/zenodo.24439463 的说明见投稿清单）。猜想本身的逐步进展见 `burning-number-conjecture/`。Paper 3: FPT burning of path forests parameterized by the number of components (DAM submission DA21735). DAM-submission materials only. |
| `burning-number-conjecture/` | 燃烧数猜想（对一切连通图 b(G) ≤ ⌈√n⌉）长程研究计划的文本存档：旧线第 1–173 步、三次独立审核、反例猎杀线（A 线）、精确化线（B 线）与全局线（Line G，第 1–33 步）的报告、证据与清单。The Burning Number Conjecture programme: step reports, audits and evidence archives in text form. |

## 说明 / Notes

- 本批文本存档只收 **UTF-8 文本文件**（经快照方式推送）。未包含在本批快照中的二进制文件（PDF / ZIP / DOCX / 图片等），其路径与大小登记在根目录 `EXCLUDED-BINARIES.md`；体量过大的草稿树（如电脑端临时目录、单步工件海洋）也只在该清单中登记规模与原因。所有原件仍完整保存在本地与个人电脑档案中，本仓不做任何删除。
- This text snapshot stores **UTF-8 text files only** (snapshot pushes). Binaries not included in this snapshot are registered with paths, sizes and reasons in `EXCLUDED-BINARIES.md`. No source file is deleted anywhere.
- 各论文文件夹内另有 `pc-archive/` 与 `vm-supplement/` 子文件夹（2026-12-02 并行入仓，提交 738521ca），存放同一批资料的二进制原件（PDF / ZIP 本体），与文本存档互补。
- Inside each paper folder, `pc-archive/` and `vm-supplement/` subfolders (added in parallel, commit 738521ca) hold the binary originals (PDF / ZIP files) complementing this text archive.
- ZIP 压缩包在收录时解开取文本，置于同名 `.unzipped/` 子文件夹；ZIP 本体登记于 `EXCLUDED-BINARIES.md`。
- ZIP archives were unpacked and their text contents stored under sibling `.unzipped/` folders; the archives themselves are registered in `EXCLUDED-BINARIES.md`.
