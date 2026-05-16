# PDF Parsing and Translation Skills

![License: MIT](https://img.shields.io/badge/License-MIT-blue)
![Claude Code compatible](https://img.shields.io/badge/Claude%20Code-compatible-purple)
![Codex compatible](https://img.shields.io/badge/Codex-compatible-brightgreen)
![version 1.0](https://img.shields.io/badge/version-1.0-brightgreen)

这个项目包含两个 skill

1. 通过 MinerU 将论文 PDF 结构化解析为可读文本、JSON 和规范图片目录
2. 根据解析结果生成严格中文译文

## 包含内容

- `skills/mineru-pdf-parse/`：调用本机 MinerU CLI 解析单篇 PDF，整理 Markdown、JSON 和图片目录；包含 `scripts/mineru_image_tool.py`，用于复核后规范整理图片。
- `skills/paper-translate/`：基于 MinerU 输出，把单篇论文逐段翻译为中文 Markdown。
- `docs/MinerU_CLI_本地安装说明_macOS_Windows.md`：MinerU CLI 的 macOS / Windows 本地安装教程。

## 示例与展示文件

- `example/1.png`、`example/2.png`：用于展示实际翻译效果/pdf解析图片经脚本处理后规范化命名的截图。
- `example/2604.26103v2.pdf`：示例原始 PDF。
- `example/2604.26103v2_mineru/`：使用 `mineru-pdf-parse` 生成并整理后的示例 MinerU 输出目录。
- `example/2604.26103v2_zh_translation.md`：基于示例 MinerU 输出生成的中文译文结果。

这些示例文件用于快速查看 release 包的预期输出形态；安装 skill 时只需要复制 `skills/mineru-pdf-parse/` 和 `skills/paper-translate/`。

![翻译效果展示](example/1.png)

![图片规范化命名展示](example/2.png)

## 工作流关系

先解析，再翻译：

```text
PDF
  -> mineru-pdf-parse
  -> <pdf_stem>_mineru/
  -> paper-translate
  -> <pdf_stem>_zh_translation.md
```

`paper-translate` 依赖 `mineru-pdf-parse` 的输出，不直接从 PDF 做普通文本抽取或 OCR。

## 前置条件

本机需要可用的 `mineru` 命令：

```bash
command -v mineru
mineru --version
```

如果还未安装，请先参考：

```text
docs/MinerU_CLI_本地安装说明_macOS_Windows.md
```

## 安装到 Codex

把两个 skill 目录复制到 Codex skills 目录：

```bash
mkdir -p ~/.codex/skills
cp -R skills/mineru-pdf-parse ~/.codex/skills/
cp -R skills/paper-translate ~/.codex/skills/
```

安装后可在 Codex 中直接按 skill 名称调用，例如：

```text
使用 mineru-pdf-parse 解析 /path/to/paper.pdf
使用 paper-translate 翻译 /path/to/paper.pdf
```

## 安装到 Claude Code

把两个 skill 目录复制到 Claude Code 的用户级 skills 目录：

```bash
mkdir -p ~/.claude/skills
cp -R skills/mineru-pdf-parse ~/.claude/skills/
cp -R skills/paper-translate ~/.claude/skills/
```

如果只想在某个项目中使用，也可以复制到该项目根目录下的 `.claude/skills/`：

```bash
mkdir -p .claude/skills
cp -R skills/mineru-pdf-parse .claude/skills/
cp -R skills/paper-translate .claude/skills/
```

安装后可在 Claude Code 中按 skill 名称调用，例如：

```text
使用 mineru-pdf-parse 解析 /path/to/paper.pdf
使用 paper-translate 翻译 /path/to/paper.pdf
```

## mineru-pdf-parse 简介

用途：

- 输入单篇 PDF。
- 调用 `mineru -p <input.pdf> -o <output_dir> -b pipeline`。
- 在 PDF 同目录生成 `<pdf_stem>_mineru/`。
- 定位主 Markdown、content list JSON、layout/span PDF 等 MinerU 输出。
- 使用 `scripts/mineru_image_tool.py inventory` 生成待复核图片 manifest，agent复核后再用 `apply` 执行整理。
- 将所有 MinerU 图片移动或转换到唯一规范目录 `<pdf_stem>_mineru/images/`，并统一为以类型+序号+内容规范化的 `.jpg` 文件名。
- 回写主 Markdown 的图片引用，使其指向规范图片路径。
- 生成 `images/image_index.md`，记录原始图片到规范图片名的映射。


## paper-translate 简介

用途：

- 输入单篇 PDF。
- 读取同目录下 `<pdf_stem>_mineru/`。
- 要求存在 MinerU 主 Markdown、content list 和 `images/image_index.md`。
- 基于 MinerU 主 Markdown 和 content list 逐段翻译。
- 在 PDF 同目录输出唯一译文文件 `<pdf_stem>_zh_translation.md`。

该 skill 只做严格翻译，不做任何修改润色。

## 注意事项

- 默认只处理单篇 PDF；多篇 PDF 需要明确要求逐篇处理。
- 如果 MinerU 输出不完整，翻译 skill 会停止并要求先补齐解析结果。
- 参考文献默认不输出，除非用户明确要求保留或翻译 references。
