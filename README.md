# Research PPT · 科研汇报助手

把论文、课程要求和已有模板交给 Codex，用 `$research-ppt` 制作组会报告、论文精读或课程汇报。交付目标是可编辑的 PowerPoint 和配套的 PDF 预览。

这个 Skill 让助手先回到原文核对数据，再设计每一页。遇到复杂的模型图、公式或实验曲线时，先做最难的一页，把渲染结果与设计稿并排检查，再继续制作整套幻灯片。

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

确认目录下直接包含 [SKILL.md](SKILL.md)。如果列表中还没有显示该技能，重启 Codex。已有同名技能时，请先确认保留哪份，避免重复安装。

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

在仓库根目录运行以下命令。示例用[两组合成数据](references/dense-example.json)演示怎样把“第 5 轮相差 0.12”写成一页折线图的设计要求。

```sh
python scripts/visual_brief.py examples/plans.json output/requests --style examples/style.md --audit
```

打开 `output/requests/P01.txt` 查看标题、数据、坐标轴和标注位置。这个命令只生成文本，不调用模型。再次运行时换一个新的输出目录，保留上一次的结果。

手里已有 PPTX 时，也可以单独检查文件结构。以下命令假定报告共 12 页，第 5 页有原生图表，第 8 页有原生表格。按实际文件修改路径和页码。

```sh
python scripts/check_pptx.py talk.pptx --slides 12 --chart-slide 5 --table-slide 8
```

检查结果会逐页列出可编辑文本框、图表、表格和公式的数量。数据是否来自正确的实验、公式上下标是否清晰、图例是否遮挡曲线，仍需对照论文和渲染图核实。

## 深入使用

- [逐页制作与验收](references/page-workflow.md)涵盖从页面计划到并排审阅的全过程。
- [视觉设计](references/art-direction.md)说明如何组织每页的 11 个字段，可直接修改[单页示例](examples/plans.json)。
- [版面重建](references/reconstruction.md)和[分层处理](references/hybrid.md)介绍 OCR 测量、插图分离与 PowerPoint 校准。
- [复杂图表与公式](references/dense.md)和[定量图核对](references/material-fit.md)记录如何对照来源检查数据、公式和连接关系。

建议将论文、工作目录和交付文件放在技能仓库之外。使用外部图像工具前，先确认相关材料可以共享。只对可信的 PPTX 副本运行 Office 自动化脚本。

## 许可证

本项目采用 [MIT 许可证](LICENSE)。引用的论文、外部案例、字体和第三方工具各自保留原有许可。
