---
name: paper-translate
description: "通用论文、文献和 PDF 的严格中文翻译流程。基于用户指定 PDF 同目录下的 MinerU 解析输出生成与 PDF 并列的单个 Markdown 译文文件；适用于文献翻译、PDF 翻译和基于 MinerU 输出的逐段忠实翻译。"
---

# 文献翻译

## 目标

基于单篇论文的 MinerU 解析输出目录，把原文 PDF 严格翻译成中文 Markdown。译文必须忠实对应原文，不润色、不扩写、不总结、不删减。

最终只输出一个完整翻译文件，位置与被翻译 PDF 并列：

```text
<pdf_stem>_zh_translation.md
```

PDF 到 Markdown / JSON / 规范图片目录的前置处理由 `$mineru-pdf-parse` 完成。

## 适用范围

- 用户提供单篇 PDF 路径，并要求翻译论文、文献、PDF 或 MinerU 解析后的论文内容。
- 用户要求基于 MinerU 输出做严格中文翻译，而不是论文精读、摘要、解读或润色。
- 用户要求图表只翻译标题 / caption，并在译文中附对应图片。

如果用户只给了目录或多篇 PDF，先确认要翻译哪一篇。不要默认批量处理，除非用户明确要求逐篇翻译。

如果用户要求精读、深度解读，而不是逐段翻译，说明本 skill 只负责严格翻译。

## 必要输入

开始前必须具备：

- 用户指定的单个 PDF 路径。
- 与 PDF 同目录并列的 MinerU 输出目录，默认命名为 `<pdf_stem>_mineru/`。

如果缺少 MinerU 输出目录、主 Markdown、content list 或规范图片索引，停止并提示先运行 `$mineru-pdf-parse`。不要使用普通 PDF 文本抽取、OCR 或手工复制来冒充 MinerU 输出。

## MinerU 输出校验

读取前必须定位并检查：

- 主 Markdown：通常是 `*.md`，用于正文和章节结构。
- `content_list.json` / `content_list_v2.json`：用于确认阅读顺序、文本块、图表、公式和页码。
- `images/image_index.md`：用于查找规范图片文件、图号 / 表号、caption、页码和匹配依据。
- `layout.pdf` / `span.pdf`，如存在：用于复核明显错序、漏识别、caption 归属或多栏解析问题。
- 原 PDF：必要时用于核对 MinerU 解析结果是否忠实于原文。

图片目录必须满足 `$mineru-pdf-parse` 的规范：输出树中只能有一个 `images/` 目录，即 `<pdf_stem>_mineru/images/`。如果仍存在内部 `auto/images/` 或其他嵌套 `images/`，停止并要求先补做或重跑 `$mineru-pdf-parse`。

## 翻译规则

- 严格按原文翻译，不润色、不改写、不添加解释、不合并意思相近但原文分开的句子。
- 保留原文章节层级、标题编号、段落顺序、引用编号、脚注、公式编号、变量名、缩写、单位、专有名词、工具名、数据集名称和 benchmark 名。
- 专有名词首次出现时可采用 `中文译名（English Term）`；后文根据可读性保留英文或中文，但不能改变含义。
- 对 MinerU 解析缺字、乱码、`??`、断裂公式或轻微符号丢失的片段，优先结合前后文、同段定义、公式维度、常见论文记法与相邻内容做保守补全，直接输出补全后的译文，不要把明显可推断的位置原样保留为 `??`。
- 只有在缺失信息无法高可信补全、且继续补全会明显改变原意时，才保留原文并用简短括注说明 `原文解析不确定`；不要无依据臆造内容。
- 公式和变量表达式保持原样，只翻译公式前后的说明文字。
- 参考文献章节默认不翻译，也不输出到译文文件中；除非用户明确要求保留或翻译 references。
- 不输出译者说明、摘要、阅读建议、术语表、日志或额外索引文件。

## 图表处理

- 图、表、chart、算法图、流程图、框图、实验截图等对象，只翻译其标题 / caption。
- 译文中必须先把 caption 作为普通 Markdown 文本单独输出，让常见 Markdown 预览器可以直接显示该标题；不要把 caption 只放在图片的 alt text 里。
- caption 文本后紧邻插入对应 Markdown 图片引用，路径使用相对于输出译文文件的相对路径：

完整示例如下

```markdown
图 1：译文 caption

![图 1：译文 caption](<pdf_stem>_mineru/images/fig_1__example.jpg)
```

- 只引用 `<pdf_stem>_mineru/images/` 中的规范图片文件，不引用 MinerU 内部 `auto/images/` 或乱码文件名。
- 如果 `image_index.md` 无法可靠匹配对应图片，写出译文 caption，并注明 `对应图片未能从 image_index.md 可靠确认`；不要伪造图片路径。
- 表格正文不重建为中文 Markdown 表格；按“标题翻译 + 原图引用”处理。

## 执行流程

1. 校验 PDF 路径：
   - 确认输入是单个 `.pdf` 文件。
   - 推导同目录 `<pdf_stem>_mineru/` 和输出文件 `<pdf_stem>_zh_translation.md`。
2. 校验 MinerU 输出：
   - 找到主 Markdown、content list、`images/image_index.md`。
   - 抽查 Markdown、content list 和 image index 的章节 / 图表 / caption 对应关系。
3. 生成译文：
   - 以主 Markdown 的阅读顺序为主线。
   - 用 content list 校正错序、漏段、图表和页码问题。
   - 必要时用原 PDF、`layout.pdf` 或 `span.pdf` 复核。
   - 逐节翻译正文；图表位置输出“可见 caption 文本 + 图片引用”，不要把 caption 仅塞进 alt text。
   - 对局部 `??`、乱码或断裂公式，先做保守补全再翻译；仅当上下文不足以支持高可信补全时，才保留不确定标记。
   - 遇到 `References` / `Reference` / `参考文献` 章节时，默认停止写入译文，不把参考文献条目输出到结果文件中。
4. 写出唯一结果：
   - 输出到 PDF 同目录的 `<pdf_stem>_zh_translation.md`。
   - 如果目标文件已存在，先询问是否覆盖；用户未确认前不要覆盖。
5. 完成校验：
   - 确认只生成了一个译文 Markdown 文件。
   - 检查译文中的图片引用都指向 `<pdf_stem>_mineru/images/`。
   - 抽查若干章节、caption、公式说明和引用编号，确认没有摘要化、润色化或漏译。

## 完成标准

只有满足以下条件，才算完成：

- 已实际读取 MinerU 主 Markdown、content list 和 `images/image_index.md`。
- 译文文件与原 PDF 并列，文件名为 `<pdf_stem>_zh_translation.md`。
- 译文严格对应原文结构和内容，没有主动总结、解释、润色或删减。
- 对明显可由上下文恢复的 MinerU 解析缺损，已优先做保守补全；不要把大量可推断的 `??` 直接留在译文中。
- 图表只翻译 caption，并以“可见 caption 文本 + 紧邻的规范图片路径”形式输出。
- 默认不包含参考文献章节或参考文献条目，除非用户明确要求保留或翻译 references。
- 未引用 MinerU 内部 `auto/images/` 或乱码图片路径。
- 未生成额外输出文件、Notion 页面、日志目录或截图目录。

如果 MinerU 输出不完整、图片索引不规范或原文解析质量不足以支撑准确翻译，停止并报告缺失项与建议的前置处理步骤，不要继续生成低可信译文。
