# 充分大阶连通图的燃烧数精确上界

**作者：** 李阳（西安邮电大学计算机学院）  
**日期：** 2026 年 12 月 12 日  
**状态：** 中文预印本（2026-12-12 第二节修订版），尚未经过同行评审  
**Zenodo：** [10.5281/zenodo.25113108](https://doi.org/10.5281/zenodo.25113108)（v1；概念 DOI：10.5281/zenodo.25113107）

## 主要结果

存在绝对常数 \(n_0\)，使得每个 \(n\ge n_0\) 的 \(n\) 阶连通图 \(G\) 都满足

\[
b(G)\le \lceil\sqrt n\rceil,
\]

其中 \(b(G)\) 表示 \(G\) 的燃烧数。

## 适用范围与依赖

- 本文没有给出 \(n_0\) 的具体数值，也未处理所有较小阶数。
- 证明使用 Wu 与 Lu 的预印本 *Exact random covers of metric trees: balanced rounding, duality, and sharp thresholds*（arXiv:2608.18967v1）的定理 1.3 与引理 2.18。
- 文中引用的 \(1\le n\le100\) 有限证书与定理 1 的证明相互独立；本文没有证明 \(n_0\le101\)。

## 文件

- `manuscript.typ`：中文标准论文的 Typst 源文件，可生成 15 页 PDF。
- `manuscript.tex`：同一稿件的 LaTeX 源文件。
- `METADATA.md`：题名、作者、摘要、关键词与版本信息。
- `SHA256SUMS.txt`：2026-12-12 生成的 PDF 文件校验值。

PDF 本体见 Zenodo 记录；其 SHA-256 记录在 `SHA256SUMS.txt`。
