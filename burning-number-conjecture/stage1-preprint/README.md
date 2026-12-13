# 充分大阶连通图的燃烧数精确上界

**作者：** 李阳（西安邮电大学计算机学院）  
**日期：** 2026 年 12 月 12 日  
**状态：** 预印本 v2（正式排版修订版），尚未经过同行评审  
**Zenodo：** [10.5281/zenodo.25115650](https://doi.org/10.5281/zenodo.25115650)（v2，中文正式版 27 页；概念 DOI：10.5281/zenodo.25113107，自动指向最新版）  
**Zenodo v1：** [10.5281/zenodo.25113108](https://doi.org/10.5281/zenodo.25113108)（中文标准论文 15 页，仍可引用）

## 主要结果

存在绝对常数 \(n_0\)，使得每个 \(n\ge n_0\) 的 \(n\) 阶连通图 \(G\) 都满足

\[
b(G)\le \lceil\sqrt n\rceil,
\]

其中 \(b(G)\) 表示 \(G\) 的燃烧数。

## 适用范围与依赖

- 本文没有给出 \(n_0\) 的具体数值，也未处理所有较小阶数，更没有证明 \(n_0\) 的任何上界。
- 证明第一部分使用 Wu 与 Lu 的预印本 *Exact random covers of metric trees: balanced rounding, duality, and sharp thresholds*（arXiv:2608.18967v1）的定理 1.3 与引理 2.18，该预印本尚未经过同行评审。
- 证明第二部分（§§7–14）与附录 A 的浅侧枝森林覆盖引理不依赖上述预印本。
- v2 相对 v1 的变化：正式排版（中文 27 页）、参考文献扩充至 11 条、删去 v1 中一处无出处的有限检查表述；定理与证明与 v1 相同。

## 文件

- `manuscript-v2-scis.tex`：中文正式版 v2 的 LaTeX 源文件（《中国科学：信息科学》风格，已去掉期刊页眉），可生成 27 页 PDF。中文 PDF 本体见 Zenodo v2 记录。
- `manuscript-en-siam.tex`：英文版的 LaTeX 源文件（SIAM 风格，26 页，已去掉内部脚注并补齐 PDF 元数据）。英文 PDF 尚未公开存档，其 SHA-256 记录在 `SHA256SUMS.txt`。编译需要 `siamart250211.cls` 与 `siamplain.bst`（不在本目录内）。
- `manuscript.typ`：v1 中文标准论文的 Typst 源文件，可生成 15 页 PDF。
- `manuscript.tex`：v1 同一稿件的 LaTeX 源文件。
- `METADATA.md`：题名、作者、摘要、关键词与版本信息。
- `SHA256SUMS.txt`：v2 中文 PDF、英文 PDF 与两份正式版 TEX 源文件的 SHA-256 校验值（另附 v1 PDF 校验值）。

PDF 本体不经 GitHub 快照推送（该通道只收 UTF-8 文本）；中文 PDF 见 Zenodo，校验值见 `SHA256SUMS.txt`。
