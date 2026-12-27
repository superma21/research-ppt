# Research PPT · 科研汇报助手

把论文、课程要求和已有模板交给 Codex，用 `$research-ppt` 制作组会报告、论文精读或课程汇报。交付目标是可编辑的 PowerPoint 和配套的 PDF 预览。

这个 Skill 让助手先回到原文核对数据，再设计每一页。遇到复杂的模型图、公式或实验曲线时，先做最难的一页，把渲染结果与设计稿并排检查，再继续制作整套幻灯片。

## 当前版本（P1 · 2026-12-23）

- 先形成逐页内容稿与证据，再独立比较版式候选；正式生图前需核对实际提示词和科学性。
- 增加空间、材质、光影与视觉层次指导，包括保持关键对象不失真的约束。
- 新增断点恢复、逐页状态与选择性修订，避免部分改动导致整套重做。
- 支持识别并原生重建矩形、圆角面板及复杂形状，保留可编辑性，并提供校准与验收流程。

## 用自己的论文试一次

安装后，在存放论文的项目里打开 Codex，附上文件并输入一段像这样的要求。

> $research-ppt 用我上传的论文做一份 12 分钟的中文组会汇报。听众了解机器学习，但没读过这篇论文。先用一页讲清作者解决了什么问题，再用原文图 2 解释机制。根据表 3 的数据做可编辑图表，保留实验条件和来源。最后讲清一个局限。请交付 PPTX 和 PDF。

已经有设计稿时，可以限定修改范围。

> $research-ppt 只重建第 4 页。保留现有版式，标题和公式要能单独编辑。用附件表格里的数据重做折线图，另存一份，并把渲染结果与原稿并排对照。

## 安装

将仓库克隆到 [Codex 的个人技能目录](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)。Windows PowerShell、macOS 和 Linux 都可以使用下面的命令。

```sh
git clone https://github.com/superma21/research-ppt.git "$HOME/.agents/skills/research-ppt"
cd "$HOME/.agents/skills/research-ppt"
```

确认目录下直接包含 [SKILL.md](SKILL.md)。重新打开 Codex 会话，在任务中输入 `$research-ppt` 即可明确调用。已有同名技能时，请先确认保留哪份，避免重复安装。

如果没有 Git，可在仓库页面选择 **Code → Download ZIP**，解压后将完整目录重命名为 `research-ppt` 并放入 `$HOME/.agents/skills/`；不要只复制 SKILL.md。

### 更新已有安装

如果之前通过 Git 克隆安装，先确认没有需要保留的本地改动，再执行：

```sh
git -C "$HOME/.agents/skills/research-ppt" pull --ff-only
cd "$HOME/.agents/skills/research-ppt"
python -m pip install -r requirements.txt
```

如果之前通过 ZIP 安装，请备份本地自定义内容，再以最新版完整目录替换旧版。

使用 Python 3.10 或更高版本。完整安装辅助脚本的依赖时，请在 Codex 执行脚本所用的 Python 环境中运行以下命令。

```sh
python -m pip install -r requirements.txt
```

| 想完成的工作 | 需要的环境 |
| --- | --- |
| 编译逐页提示词、检查 PPTX 结构 | Python 标准库即可 |
| 识别文字、提取 PDF 线条、核对图表数据、生成并排对照页 | [Python 依赖清单](requirements.txt) |
| 制作整套报告 | 由 Codex 调用可用的 PDF 阅读、幻灯片制作和渲染工具。生成整页视觉草稿还需 ImageGen，缺少生图能力时可按页面计划直接排版 |
| 通过 PowerPoint 自动调整对象并重新渲染 | Windows、桌面版 Microsoft PowerPoint 和 pywin32。编辑嵌入工作簿时还需 Excel |

## 离线运行示例

在仓库根目录运行以下命令。新版[规划示例](references/planning-example.json)演示内容、证据、构图候选与材质／光影设计的预审流程。

```sh
python scripts/visual_brief.py references/planning-example.json output/preview --preview
```

打开 `output/preview/storyboard.md`、`output/preview/p02.txt` 与 `output/preview/preflight.json` 查看候选构图、逐页提示和待审记录。该命令只生成预审文件，不调用模型；不得直接用未通过预审的提示生图。正式流程参见[规划与预审](references/planning.md)。再次运行时换一个新的输出目录，保留上一次的结果。

手里已有 PPTX 时，也可以单独检查文件结构。以下命令假定报告共 12 页，第 5 页有原生图表，第 8 页有原生表格。按实际文件修改路径和页码。

```sh
python scripts/check_pptx.py talk.pptx --slides 12 --chart-slide 5 --table-slide 8
```

检查结果会逐页列出可编辑文本框、图表、表格和公式的数量。数据是否来自正确的实验、公式上下标是否清晰、图例是否遮挡曲线，仍需对照论文和渲染图核实。

## 深入使用

- [整体策划与预审](references/planning.md)、[空间与材质指导](references/spatial-direction.md)说明如何审查证据、构图、表现手法和正式生图提示。
- [断点恢复](references/checkpoints.md)记录如何恢复项目与选择性推进。
- [面板和原生形状](references/panels.md)介绍检测、重建与校验。
- [逐页制作与验收](references/page-workflow.md)涵盖从页面计划到并排审阅的全过程。
- [视觉设计](references/art-direction.md)说明如何组织画面与读取证据，可修改[新版单页示例](references/planning-example.json)；[旧版示例](examples/plans.json)保留用于兼容旧项目。
- [版面重建](references/reconstruction.md)和[分层处理](references/hybrid.md)介绍 OCR 测量、插图分离与 PowerPoint 校准。
- [复杂图表与公式](references/dense.md)和[定量图核对](references/material-fit.md)记录如何对照来源检查数据、公式和连接关系。

建议将论文、工作目录和交付文件放在技能仓库之外。使用外部图像工具前，先确认相关材料可以共享。只对可信的 PPTX 副本运行 Office 自动化脚本。

## 许可证

本项目采用 [MIT 许可证](LICENSE)。引用的论文、外部案例、字体和第三方工具各自保留原有许可。适配的第三方几何代码及其原许可详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
