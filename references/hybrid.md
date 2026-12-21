# 科研图稿的混合分层重建

已批准图稿、密集技术插画、透明叠层默认执行本流程，补充原有 dense.md、material-fit.md、reconstruction.md。继续执行原生证据检查与 OCR。先按原图与文献分别审查布局和科学内容。

1. 从原始页面实际调用内置 ImageGen 编辑。保存源文件、原样返回、完整请求、源图编号、透明选项。分别要求去掉全部前景的纸张、保持原位的无字空壳、单物件透明补全、必要时单独投影。禁止补造数据、观测、节点数或公式。任何返回都要复核边界和透视。局部漂移按四个同名角点用 hybrid.warp 配准，另验未参与拟合的点，不能配准评分图。材质重复的对象按实例分别保存，优先使用本体可见面，补全依据限于同材质的几何延伸。不能唯一反求透明度。
2. 在项目构建器中 import hybrid，使用 read(path) 读取 RGB。透明原件直接用 PIL.Image.open。alpha_check(im) 检查 RGBA、半透明像素和边缘。solve(I,B,support,prior) 接受同尺寸 RGB uint8、匹配底板、0–1 浮点二维支持域和内部不透明度先验，返回 RGBA。颜色下界以可显示色域为约束，不是物理折射模型。避免过宽的矩形掩膜，检查前景和阴影边缘，清空完全透明的 RGB。无字背景不得平铺、含字影或数据。OCR 后再目视低对比区域。每件导出 Alpha、白底、深底、彩底及叠加图。移动前景检查是否露出重复碎片、断口或未跟随的阴影。
3. 用原生页面背景 L0、光影 L1、材质 L2、结构 L3、连接 L4、文本 L5、Office Math L6、可编辑数据 L7 记录语义和独立 z。允许单组跨层。形状唯一命名并记录实际坐标，1 pt 等于 12700 EMU。原生模块优先绑定端口。折线路径和贝塞尔曲线检查实际端点与箭头。图表和工作簿由原始数值生成，热图另行逐格复算。无数据空坐标面与 XY 图分开。表格不自动联动时明确说明。
4. 在工作目录冻结 JSON 数组，每页包含 id、source 原图路径、old 上轮或基线渲染路径、text、art、background 三组抽样矩形及 B 科研纠错、C 原生公式、D 数据重算、E 遮挡、F 排版调整。每组为 [[左,上,右,下],...]，右下不含，原图像素。优先级 B>D>C>E>F，其余 A。用 hybrid.masks(shape,plan) 保存分类图，数值 0–5 对应 AFECDB。全图保持原尺寸，corrected 仅去 B、D，空区域无分数，foreground 为背景样区的补集。禁止按差异事后改掩膜。
5. 每页 fit 是对象名到独立搜索矩形的字典。仅用深色、已核对内容、无邻居的墨迹或公式，font 列出单一字号可改的普通文本。frames 可选，映射同名图片、组、图表或表格到 [x,y,w,h]，仅经复核的独立对象参与。图表小幅缩放，其他框平移。不得将误标科学图、跨组连接或有外部依赖的对象直接交给拟合。先在可信的自建副本检查 dense_check.py 和 xy_check.py，在项目目录执行 python <scripts>/hybrid_fit.py base.pptx plan.json new_folder。默认最多六轮，逐对象平滑误差筛选后再看全页亮度 SSIM、五尺度 MS-SSIM 与 RGB MAE。保存试渲染、拒绝原因所需参数与最佳稿，重开应逐像素一致。重新执行全部证据校验和 check_pptx.py，失败不得交付。字体、路由、遮挡、图表内部坐标和表格行列仍需目视确认。避免把局部拟合解释为全对象自动优化。
6. python <scripts>/hybrid_report.py plan.json new_folder review_folder 生成相对路径 HTML、离线 PDF、差异图及指标。输入以 1.png 起按顺序编号。依赖原有 Windows PowerPoint、pywin32、NumPy、OpenCV、Pillow、PyMuPDF。SSIM 使用 11×11 高斯窗，MS-SSIM 用 pyrDown 五尺度近似，Chamfer 双向 Canny，CIEDE2000 用 OpenCV 浮点 Lab。无 LPIPS 模型不得填值。
7. 另存测试副本。COM TextFrame2.TextRange.Replace 修改公式内部数字，重开检查 m:oMath 及可见变化。用 ChartData.Activate 后在嵌入工作簿内写入测试值，读取系列再关闭工作簿并 Refresh。保存重开核对 XLSX、缓存和重渲染三个结果，任何一项不变都要追查。逐项测试标题、正文、表格、透明度、图层移动和端口绑定。独立报告未绑定线段和无法复原的部分。不得将测试稿交付为正式稿。
