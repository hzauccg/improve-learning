# KaTeX 0.19.1

本目录保存线性代数讲义使用的 KaTeX 数学排版引擎、样式及字体，以支持直接打开本地 HTML 和离线阅读。

- 官方文档：https://katex.org/docs/browser
- 来源：https://registry.npmjs.org/katex/-/katex-0.19.1.tgz
- 保留发行包中的 `dist/katex.min.js`、`dist/katex.min.css`、`dist/fonts/`。
- 许可证见同目录 `LICENSE`。

正文的 LaTeX 源码位于 `index.html` 中各公式元素的 `data-tex` 属性。`math-render.js` 将其渲染为可视 HTML 与辅助阅读用 MathML；原始 HTML 内容作为无法运行脚本时的回退。
