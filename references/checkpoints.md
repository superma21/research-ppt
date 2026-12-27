# 项目文件和命令

在当前任务私有的项目根目录执行。用真实的 Skill 脚本目录替换 `<scripts>`，路径含空格时加引号。文件用 UTF-8，项目内相对路径。脚本管理文件和检查，智能体负责调用工具、做设计与审查、持续调度和交付。重试使用新版本路径。不要将整个项目或日志读回对话。

## 1. 主智能体准备

在根目录保留 `style.md`、`evidence.json`、`outline.json`、`requests/` 和 `anchors.json`。新生图页先按[逐页策划与预审](planning.md)生成 `plans.json` 和已审 `preflight.json`。主智能体写 `project.json`，示例仅说明接口，实际内容须来自已核实的材料。

```json
{
  "brief": "受众、核心问题、叙事顺序、时长、用户约束、模板和交付要求",
  "planning": 2,
  "hardest": "p02",
  "pages": [
    {"id":"p01","title":"标题","brief":{"copy":"核实文案","seconds":25,"source":"文献首页"}},
    {"id":"p02","title":"两路如何汇合","kind":"机制","brief":{"takeaway":"共同基准","source":"论文第 4 页图 2","seconds":90,"copy":"逐字内容","visual":"沿两路追踪至输出"}}
  ]
}
```

- `pages` 按播放顺序。每页含稳定 ID、标题、精简但足够独立执行的 brief，包括证据定位、条件与原数值、图注、讲解重点和前后衔接。原稿默认 `mode="generated"`。复用用户原稿用 `provided`，生图确不可用且允许原生布局时用 `native`。改变模式须记录原因。仅 generated 页按序进入全局 plans，页 ID 与 `content.title` 逐字匹配项目记录。最难试制正文页默认 `focus`。brief 引用页内策划即可，保留时长、来源与特殊约束，不必再粘贴一遍整页提示。style 仅放允许传给图像工具的内容。
- 新建项目用 `"planning": 2`。旧项目没有该标记时，扁平计划按原算法逐字编译，已完成页保持原有断点。旧项目可只把新增或重新设计的生图页换成 `content` 和 `design`，这些页仍需预审。全部迁移后再切换整套标记。`provided`、`native` 不需要评分文件，也不参与生图编译。
- 中断在预审阶段时，从现有内容稿、方案和预览接续。若 `status` 报缺少或失效的预审，先核对变更页、重编预览、补齐真实评审再同步。不得删掉新版字段来绕过检查。
- 可在全局或页内用 `inputs` 列出项目内已冻结的模板、素材、证据片段等文件路径数组。只列真正影响该范围的输入，避免加入进行中的进度或输出。源材料在项目外时，保留原始定位并将核实的摘录或指纹存入页内。版本变化需同步更新。页内 `dense` 和 `xy` 分别列出适用的原始证据文件路径数组，显式写真实播放页号 `slide`。原生图表或表格另标 `"chart":true`、`"table":true`。冻结后再生图。
- `python <scripts>/page_flow.py sync` 编译计划、提示查重、分发每页的 `packet.json`、适用的 `prompt.txt` 和 `checks/` 本地证据副本，只改局部校验页号为 1。全局证据不变。仅首次或输入变更后运行。先停下受影响页的写入。保留旧版策划、实参和原图。新一批或中断恢复运行 `python <scripts>/page_flow.py status`，默认最多显示 3 条，`--batch 1` 至 `--batch 5` 可调。最难页优先。完整索引在 `progress.json`，可重建，真实进度以各页文件和校验为准。

## 2. 单页检查点

有原稿且按[方框流程](panels.md)插入了原生面板时，在 build 命令末尾附加 `--panels 当前采用的面板文件`，以便在 fit 和整套验收时复查。若校准改变了方框参数，登记校准输出的版本。

每次只读本页包、适用基准、证据和当前步骤需要的参考。重试前在 `pages/<id>/attempts.json` 记录阶段、累计轮次、版本、原图或渲染路径、问题和决定，恢复时先核实上轮文件，避免重复付费调用或重置上限。通过[逐页流程](page-workflow.md)对应检查后按下列顺序落盘。以下 p02 和 v1 换成实际页、版本、路径。额外关键依赖可接在命令末尾，一并校验。

```text
python <scripts>/page_flow.py mark p02 draft pages/p02/v1/target.json pages/p02/v1/draft.png
python <scripts>/page_flow.py mark p02 layers pages/p02/v1/plan.json
python <scripts>/page_flow.py mark p02 build pages/p02/v1/base.pptx pages/p02/v1/build.py
python <scripts>/page_flow.py mark p02 fit pages/p02/v1/result.pptx pages/p02/v1/render.png
python <scripts>/page_flow.py mark p02 review pages/p02/v1/review.json
```

- `draft` 先传目标 JSON，非空字符串 `keep`、`reading_path`、`preserve` 记录焦点、阅读顺序和不能简化的材质、比例及空间关系。记录纠错依据与禁止简化项。再传实际选用的原图 PNG。generated 页从本页编译文件直接取完整提示，保存真实调用实参至 `requests/<id>.txt`，不要用计划替代实参。provided 页保留用户原件。native 页只传目标 JSON，补 `reason`。无底稿时据已核实资料做独立布局、分层清单与真实渲染检查，不虚构 OCR 或图像对照。
- `layers` 保存含保护槽和对象 ID 的实际计划，附底板、独立素材或其校验清单。 `build` 是可信的原生单页。按 `packet.json` 的 `local_checks` 传入本页每份 dense 文件作为 `native_fit.py --slide 1 --evidence ...` 并核验 XY。混合校准数组只含本页。 `fit` 传最终采用的校准单页和同版重开导出的 PNG。build 和 fit 各自核验已登记的科研对象。
- `review` 写 `decision`、具体 `observation`。退修用 `revise`，按缺陷重新标记相应环节，再做后续检查。通过用 `pass`，另写 `science_pass:true` 和六条非空观察 `composition`、`material`、`depth`、`science`、`editability`、`visual`。记录实际审查方式与缺口。脚本只查证据和记录，不能代为判断。未通过页不标通过。
- 每个 mark 原子更新本页 `state.json`。重做较早阶段会保留历史记录并撤销后续状态。素材损坏、缺失或被改动时，从首个失效环节接续。状态未写完先查版本目录，能验证的已有工作可补登记，不能补造调用与评审。若重试用尽仍有问题，保留最佳可用稿、标出缺陷，按原有流程交付可用部分或说明无法完成的校验。不能伪造通过来强行组装。

## 3. 终验与接续

- 所有页 ready 后，主智能体运行 `python <scripts>/assemble.py build final/v1`。只对本项目可信新建单页使用本机 PowerPoint。每次用新目录。若走兼容构建方式，在新目录放入同版 `deck.pptx`、`deck.pdf` 和按播放顺序导出的 `1.png`、`2.png` 等，与各页 fit 渲染同尺寸。执行 `python <scripts>/assemble.py collect final/v1`。
- 两条路径均生成本版 `pages.json` 与待审 `pairs.review.json`，有全套原图时另有 `pairs.html`。审查者可直接分批查看原图和最终 PNG，不要将内嵌图片的 HTML 源码读进上下文。按[逐页验收](page-workflow.md)核对实际图像并逐页保存真实判断。原生或混合页明确对照范围。新版本仅在原图、渲染、科学证据与目标均无变化时可沿用真实旧判断。
- 运行 `python <scripts>/assemble.py verify final/v1`。自动复验当前页版本、最终文件、登记的 dense/XY、页数、图表、表格和评审，全套生图时增加 `--briefs`，全套有原图时增加 `--review`。混合来源仍逐个检查生图页实参、每页目标、渲染和评语。如有失败查看本版报告并修复，勿覆盖旧版本。
- 中断后 `status` 显示 pages 就处理队列，assemble 就组装，review/verify 就继续对照及检查，verified 就核对交付清单和 PDF 后交付。刚导出尚未登记时先检查已有目录再接入。只有将当前用户要求与磁盘记录核对后才能沿用通过结论。脚本不可用时，保留相同的逐页文件和验收步骤，按原手工流程在同一对话内接续。
