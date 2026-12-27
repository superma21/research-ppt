# 方框测量、分层与原生重建

适用视觉容器、卡片、色条、标签、空心框和嵌套边框。原图没有边框时保留开放留白。文字墨迹、可用内容区、外侧描边和阴影的边界分别处理。以下是[逐页流程](page-workflow.md)内的单页步骤，制作人自行核对，无需用户逐页批准。脚本在本技能 scripts 内，命令用项目内真实路径。只处理可信的新建单页副本。

## 1. 探测与取舍

完成 RapidOCR 和原有几何扫描，核实 `plan.json` 的文字、图形素材及受保护的科研槽位。保留原稿和干净底板，已独立还原的框要从底板中清除。存在容器时追加：

```text
python <scripts>/shape_detect.py draft.png scan-box-v1 --plan plan.json
```

脚本需要 NumPy、SciPy、OpenCV、Pillow。按多种颜色容差收集同色区域，结合线段和闭合轮廓。排除 OCR 和子元素后从内缩区域测色，去字只发生在测量副本。四角共同估计外半径。看原图与 `overlay.png`，对可疑对象按 ID 查 `candidates.json`。漏框可用新目录和重复的 `--hint 左 上 右 下` 补测。候选有误时以可见轮廓为准。不将矩阵格、刻度、表格单元格、数据条、连线或装饰误当面板。无有效框就继续原流程。

复制候选为本版 `approved.panels.json`。保留 canvas 和原图哈希。按背到前排列，父在子前。每个面板明确设置 `action`，使用原生对象选 `native`，误检选 `skip`，交原有混合分层重建选 `hybrid`。不能让未审的 review 直接进入成稿。虚线候选的半径 0 表示尚未确定，需看四角、线距、粗细、透明度和阴影。背景与内部颜色相同时，结合遮挡关系核实是否应当无填充。复核均由智能体完成。检查下列项目：

- `box` 为原像素 [左,上,右,下]，右下不含，含描边而不含阴影。半径 `radius` 也按外缘。脚本自动扣除半个描边宽。保持同一画布，不用文字框宽高替代。确认 `parent`、`content` 和 `padding`（左上右下），padding 是相对于已核实内容框的实测间距。修正布局时参考真实墨迹，原本等距的同类组件才统一间距和半径。
- `fill`、`stroke` 为 #RRGGBB 或 null，`stroke_px` 为像素。需手工核实的可选属性有 `opacity`、`stroke_opacity`（0–1），`dash`（solid/dash/dot/lgDash/dashDot/sysDash），`join`（miter/round/bevel）。阴影示例 `"shadow":{"blur":8,"distance":4,"angle":90,"color":"#102340","opacity":0.18}`。线性渐变示例 `"gradient":{"angle":90,"stops":[[0,"#ECF5FF"],[1,"#C7DDF6"]]}`，每个色标可加第三项透明度对应的不透明比例。不要把已混合的取样色再次设透明度。复杂纹理、玻璃与透视按[混合分层](hybrid.md)处理，只让不可分离的局部材质成为独立图片。
- 等半径用数值以保留黄色调整柄。横纵半径不同用 `"radius":[24,10]`，异形容器用闭合 SVG `path` 字符串，生成原生自由曲线，可编辑顶点。需要的复杂几何也可以从同尺寸、已核实的矢量图层导入：`python <scripts>/shape_svg.py draft.png frames.svg vector-candidates.json`。仅接受与原图一致的 viewBox、无嵌套的 rect、circle、ellipse、polygon 和闭合 path，显式纯色和描边。先展开变换，复杂效果在 JSON 单独设置。导入后择优合并、去重。绝不执行源文件脚本或加载外链。
- 独立、无交叉且边界确定的常规容器才设 `"fit":true`。遮挡、绑定端口、复杂材质、警告项或带科研语义的节点不自动位移。带绑定的网络节点继续在原构建器中按证据创建并检查每个端点。所有独立对象唯一命名。不移除原始校验，不从图片反推数据。

## 2. 原生化与局部校准

先用原构建器生成 `base.pptx`，保留内容、原生图表、公式、备注等，未插入本批面板。避免重复绘制。面板默认在全部前景之下、原生页面背景之上。若底板是一个整页图片对象，补 `--after 底板对象名`。多组交错层级分别按指定锚点插入，或在构建器中调用 `shape_native.shape(frame, serial, scale)` 放到正确 z 层，serial 唯一，scale 为每原图像素的 EMU 数。

```text
python <scripts>/shape_fit.py base.pptx draft.png approved.panels.json box-fit-v1 --plan plan.json
```

由主智能体排队，Windows PowerPoint 后台串行执行。只比较预先固定的边缘、四角和整页，屏蔽文字与保护区。小范围尝试四边位置、半像素、圆角和线条连接方式，局部不变差且整体改善才采用组合稿，否则保留初版。查看 `report.json`、初始和选定渲染，按需查 `trials.json`。输出 `result.pptx`、`render.png`、`panels.json`。不把这些试稿当作最终交付。

若无需局部拟合或没有 COM，运行 `python <scripts>/shape_native.py base.pptx approved.panels.json boxed.pptx` 再以可用方式渲染检查。新工具不可用或发现不适用场景时，继续原有原生制作与对照，并披露未执行的检查。单页制作和批处理均按相同标准执行。

## 3. 交接与验收

将本版原生化结果作为 build 输入。在原有 `page_flow.py mark ... layers` 文件末尾附加已审的候选文件、实际素材和测量计划。build 时登记对应原稿和当前实际采用的面板参数，例如：

```text
python <scripts>/page_flow.py mark p02 build box-fit-v1/result.pptx build.py --panels box-fit-v1/panels.json
```

无局部拟合时传 `--panels approved.panels.json`。之后按[重建校准](reconstruction.md#compare-and-correct)继续原来的 native_fit、hybrid_fit、dense/XY、背景和编辑测试，不要把同一批已核实的容器再次当普通图片参加位移。登记的面板在 build、fit、最终导出和 verify 重新检查。改变参数后按版本重新登记。旧项目未登记时沿用原检查。

检查文字是否贴边、相邻框是否挤压、圆角或阴影是否被切、底板有无重复残影。实际打开最终图片并放大比对。另存副本移动容器、修改填充和圆角，复查子层、文字和科研关系。脚本阈值不能替代视觉审查。
