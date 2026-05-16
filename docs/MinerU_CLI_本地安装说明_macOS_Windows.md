# MinerU CLI 本地安装说明（macOS / Windows）

本文档整理了 MinerU CLI 的本地安装方法，目标是把 PDF 解析能力部署到命令行环境中，供后续文献精读、文献翻译和 PDF 转 Markdown 工作流直接调用。

本文分两部分：

1. 官方通用安装方法：适合新机器或标准重装。
2. 已验证安装方式：提供一套已经跑通的实际部署方案，便于直接复用。

## 1. 适用范围

适用于以下需求：

- 在本地命令行中运行 `mineru`
- 将 PDF 解析为 Markdown、JSON、图片等结构化输出
- 为后续 LLM 工作流提供稳定的本地解析前置步骤

不适用于：

- 仅使用 MinerU 图形客户端，不需要命令行自动化
- 仅使用 MinerU 官网云端 API

## 2. 官方文档与版本说明

建议优先参考官方文档：

- [MinerU Quick Start](https://opendatalab.github.io/MinerU/quick_start/)
- [MinerU Quick Usage](https://opendatalab.github.io/MinerU/usage/quick_usage/)
- [MinerU CLI Tools](https://opendatalab.github.io/MinerU/usage/cli_tools/)
- [MinerU Extension Modules](https://opendatalab.github.io/MinerU/quick_start/extension_modules/)
- [MinerU FAQ](https://opendatalab.github.io/MinerU/faq/)

本文写作时参考到的官方约束：

- `mineru[all]` 适用于 Windows / Linux / macOS 的完整安装。
- `mineru[core]` 是更精简的核心功能安装。
- Windows 上 Python 推荐使用 3.10 到 3.12。
- macOS 需要 14.0 或更高版本。
- 不带 `--api-url` 运行 `mineru` 时，CLI 会临时启动本地 `mineru-api`。

## 3. 安装前准备

### 3.1 Python 版本

建议：

- macOS：Python 3.10 到 3.12
- Windows：Python 3.10 到 3.12

不要优先用 Python 3.13，兼容性风险更高，尤其是 Windows。

检查命令：

```bash
python3 --version
```

Windows PowerShell：

```powershell
py --version
```

### 3.2 建议使用独立虚拟环境

原因很直接：

- 避免污染系统 Python
- 便于升级、重装、迁移
- 便于为 `mineru` 做固定包装脚本

### 3.3 安装 uv

官方文档使用 `uv pip install`。如果环境中没有 `uv`，先安装：

macOS / Linux:

```bash
python3 -m pip install --upgrade pip uv
```

Windows PowerShell:

```powershell
py -m pip install --upgrade pip uv
```

## 4. macOS 安装方法

### 4.1 官方标准安装

如果只按官方通用路径安装，可直接：

```bash
python3 -m venv ~/.venvs/mineru
source ~/.venvs/mineru/bin/activate
python -m pip install --upgrade pip
python -m pip install uv
uv pip install -U "mineru[all]"
```

安装完成后检查：

```bash
mineru --version
```

如果 `mineru` 不在 PATH，可直接用：

```bash
~/.venvs/mineru/bin/mineru --version
```

### 4.2 推荐的本地 CLI 安装方式

如果你的目标是长期给自动化 workflow 使用，建议采用固定目录安装。

下面这套方式是一种已验证可用的落地方案。

#### 步骤 1：创建独立 venv

```bash
python3 -m venv ~/.local/share/codex-tools/mineru-venv
```

#### 步骤 2：激活环境并安装依赖

```bash
source ~/.local/share/codex-tools/mineru-venv/bin/activate
python -m pip install --upgrade pip
python -m pip install uv
uv pip install -U "mineru[all]"
```

如果你只需要核心能力，也可以改为：

```bash
uv pip install -U "mineru[core]"
```

#### 步骤 3：创建固定命令入口

为了让 workflow 始终能通过统一命令调用，建议创建一个 PATH 包装脚本：

文件路径：

```text
~/.local/bin/mineru
```

内容示例：

```bash
#!/bin/zsh
export MINERU_MODEL_SOURCE="${MINERU_MODEL_SOURCE:-modelscope}"
exec ~/.local/share/codex-tools/mineru-venv/bin/mineru "$@"
```

赋予执行权限：

```bash
chmod +x ~/.local/bin/mineru
```

确认 `~/.local/bin` 在 PATH 中：

```bash
echo $PATH
```

如未包含，可在 `~/.zshrc` 中加入：

```bash
export PATH="$HOME/.local/bin:$PATH"
```

然后重新加载：

```bash
source ~/.zshrc
```

#### 步骤 4：验证安装

```bash
command -v mineru
mineru --version
```

预期结果：

- `command -v mineru` 返回你的包装脚本路径
- `mineru --version` 正常输出版本号

#### 步骤 5：做一次最小 smoke test

```bash
mineru -p /path/to/input.pdf -o /path/to/output_dir -b pipeline
```

建议输出目录使用独立文件夹，不要直接散落在 PDF 目录根层。

### 4.3 已验证的实际安装结果示例

以下内容给出一组已验证过的实际安装结果，可作为参考：

- `mineru` 命令路径：`/Users/zyheal/.local/bin/mineru`
- 独立虚拟环境：`/Users/zyheal/.local/share/codex-tools/mineru-venv`
- 当前版本：`mineru, version 3.1.13`
- 模型源默认值：`MINERU_MODEL_SOURCE=modelscope`
- 本地模型缓存目录：`/Users/zyheal/.cache/modelscope`

已验证命令：

```bash
mineru --version
```

已验证通过的解析命令形态：

```bash
mineru -p <input.pdf> -o <output_dir> -b pipeline
```

说明：

- 这是一套本地 CLI / 本地 FastAPI 方式，不是官网 Token API。
- 首次运行可能需要下载模型。
- 后续如果模型缓存完整，解析主要在本地完成。

## 5. Windows 安装方法

### 5.1 官方标准安装

Windows 建议优先使用 PowerShell。

#### 步骤 1：准备 Python

确认 Python 版本在 3.10 到 3.12：

```powershell
py --version
```

#### 步骤 2：创建独立虚拟环境

```powershell
py -m venv $env:USERPROFILE\.venvs\mineru
```

激活：

```powershell
$env:USERPROFILE\.venvs\mineru\Scripts\Activate.ps1
```

#### 步骤 3：安装 uv 和 MinerU

```powershell
py -m pip install --upgrade pip
py -m pip install uv
uv pip install -U "mineru[all]"
```

如果只需要核心模块：

```powershell
uv pip install -U "mineru[core]"
```

#### 步骤 4：验证

```powershell
mineru --version
```

如果当前 shell 找不到 `mineru`，直接试：

```powershell
$env:USERPROFILE\.venvs\mineru\Scripts\mineru.exe --version
```

### 5.2 Windows 推荐的固定安装方式

如果你希望后续脚本稳定调用，建议也做固定目录安装。

示例：

- venv：`%USERPROFILE%\.local\share\codex-tools\mineru-venv`
- wrapper：`%USERPROFILE%\.local\bin\mineru.cmd`

#### 步骤 1：创建目录和 venv

```powershell
New-Item -ItemType Directory -Force $env:USERPROFILE\.local\share\codex-tools | Out-Null
py -m venv $env:USERPROFILE\.local\share\codex-tools\mineru-venv
```

#### 步骤 2：安装 MinerU

```powershell
$env:USERPROFILE\.local\share\codex-tools\mineru-venv\Scripts\python.exe -m pip install --upgrade pip
$env:USERPROFILE\.local\share\codex-tools\mineru-venv\Scripts\python.exe -m pip install uv
uv pip install -U "mineru[all]"
```

注意：如果 `uv` 没安装到当前 PATH，可以改用：

```powershell
$env:USERPROFILE\.local\share\codex-tools\mineru-venv\Scripts\python.exe -m uv pip install -U "mineru[all]"
```

#### 步骤 3：创建 wrapper

先创建目录：

```powershell
New-Item -ItemType Directory -Force $env:USERPROFILE\.local\bin | Out-Null
```

创建文件：

```text
%USERPROFILE%\.local\bin\mineru.cmd
```

内容示例：

```bat
@echo off
if "%MINERU_MODEL_SOURCE%"=="" set MINERU_MODEL_SOURCE=modelscope
"%USERPROFILE%\.local\share\codex-tools\mineru-venv\Scripts\mineru.exe" %*
```

把 `%USERPROFILE%\.local\bin` 加入系统或用户 PATH。

新开 PowerShell 后验证：

```powershell
where mineru
mineru --version
```

### 5.3 Windows CUDA 加速说明

官方文档明确提到：

- Windows 若想获得 CUDA 加速，需要自行按显卡和 CUDA 版本安装正确的 `torch` / `torchvision`。
- 如果 CUDA 装错，MinerU 仍可能可用，但速度会明显变慢。

这部分要按你的 GPU、CUDA 版本、PyTorch 官方安装命令单独处理，不建议在未确认版本匹配时直接照搬别人命令。

## 6. 常用运行方式

最常用命令：

```bash
mineru -p <input.pdf> -o <output_dir> -b pipeline
```

说明：

- `-p`：输入 PDF 路径
- `-o`：输出目录
- `-b pipeline`：常用本地解析后端

如果不传 `--api-url`，CLI 会临时拉起本地 `mineru-api`，这是正常行为。

## 7. 推荐输出目录约定

建议不要把输出文件散落到 PDF 所在目录。

推荐：

- 输入 PDF：`/path/to/paper.pdf`
- 输出目录：`/path/to/paper_mineru/`

命令示例：

```bash
mineru -p /path/to/paper.pdf -o /path/to/paper_mineru -b pipeline
```

这样更适合后续精读、翻译、Notion 整理等工作流复用。

## 8. 预期输出内容

常见输出包括：

- Markdown
- `content_list.json`
- `content_list_v2.json`
- `layout.pdf`
- `span.pdf`
- `middle.json`
- `model.json`
- 图片目录

不同版本或参数下文件名细节可能有差异，但核心目标是得到 Markdown + JSON + 图片这些后续处理所需材料。

## 9. 常见问题

### 9.1 安装成功但命令找不到

先查：

```bash
command -v mineru
```

Windows：

```powershell
where mineru
```

通常是 PATH 没配好，或者只装进了虚拟环境，没做 wrapper。

### 9.2 第一次运行很慢

常见原因：

- 首次下载模型
- CPU 路径运行
- Windows CUDA 依赖未正确安装

### 9.3 macOS 上建议用 Docker 吗

不建议。官方文档明确说明，不要在 macOS 上用 Docker 部署 MinerU 来期待 MPS / MLX 加速收益。

### 9.4 Windows 上直接装完很慢

优先排查 CUDA 对应的 PyTorch 安装是否正确。官方 FAQ 专门提到了这一点。

## 10. 给自动化 workflow 的建议

如果你后续要把 MinerU 接入 AI 工作流，建议固定以下约定：

- 统一命令入口：`mineru`
- 统一输出目录：`<pdf_stem>_mineru/`
- 不直接依赖图形客户端
- 先做 MinerU 解析，再做精读、翻译、表格抽取、Notion 写入

这样后续 skill 可以稳定复用，不需要在每个 workflow 里重复处理 PDF 解析逻辑。

## 11. 文档末尾检查项

完成安装后，可用以下命令检查 CLI 是否可直接调用：

```bash
command -v mineru
mineru --version
```

已确认可用结果：

- 命令路径：`/Users/zyheal/.local/bin/mineru`
- 版本：`mineru, version 3.1.13`

如果以上检查通过，说明本地 MinerU CLI 已可直接使用。
