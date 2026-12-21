# 视觉案例与可迁移方法

视觉参考只提供表达方式。研究新题材时，按实际任务查找同类论文原图与演讲成页，打开原图或渲染 PDF，记录链接、PDF 页码、第一视点、第二步、能解释什么、不能移植什么。只有摘要时标明未看图。不要把风格来源当科学依据。以下为已看过的案例，页码按文件顺序。

- [CVPR 2024 Oral · CorrMLP](https://cvpr.thecvf.com/media/cvpr-2024/Slides/31722_HhBOWpY.pdf#page=8) 第 8 页把双层多尺度路径对齐，用红色虚线区别跨尺度路由。给相同阶段同一纵轴，把跨级连接留在独立通道。压缩时先移走重复图例，保留端点。
- [ICML 2024 · FlashAttention I/O](https://icml.cc/media/icml-2024/Slides/35531.pdf#page=8) 第 8 页让读写速率和容量分列存储金字塔两侧，第 12 页按缓存条件拆不等式。可将条件直接附在推导行，保留同一符号颜色。手写体不宜照搬到密集中文公式。
- [ICLR 2024](https://iclr.cc/media/iclr-2024/Slides/19727.pdf#page=8) 第 8 页从样本集合变成潜在分布再回到权重条带。转换前后的对象共享形状编码。演讲时避免把文献小字混进主路径。
- [NeurIPS 2024 · Stacking Your Transformers](https://neurips.cc/media/neurips-2024/Slides/95968.pdf#page=12) 第 12 页两个试验按时间步骤对齐，适合对照变化项。第 6 页两张原表缩得过小，演讲页应就近抽取关键行和条件。
- [DeepMind · Nature · AlphaFold](https://yiheng-zhu.github.io/Yiheng/papers/5/AlphaFold2_Nature_2021.pdf#page=2) 图 1 将结构叠合、局部原子和全模型置于不同尺度，图 2 以两根无箭头线界定放大范围。只在改变量上用强色，局部保留母图方向和坐标。不可用美术渲染代替观测。
- [NVIDIA GTC 2021](https://images.nvidia.com/gtc/keynote/GTC21-Jensen-Huang-Keynote_03.pdf#page=20) 第 20 页黑底机架使用同视角、金色中间层和重复轮廓，能区分规模和组件角色。轴测适合解释堆叠和并行，定量比较转向正视图。
- [VAE 科研海报](https://raw.githubusercontent.com/AKlushyn/NeurIPS/master/poster-vhp-vae.pdf) 右侧动作序列与人脸阵列通过重复采样揭示变化。移植一个有比较意义的小多图组，海报的正文栏数不宜直接移入投影。
- [Cancer Cell · DrugCell 图形摘要](https://idekerlab.ucsd.edu/wp-content/uploads/2020/10/Kuenzi-Park_CancerCell2020.pdf#page=1) 上游两类输入汇合，输出分为预测和解释。对各分支用不同终点图形，避免让解释路径看起来像另一次测量。
- [Stanford · Sidrane 博士答辩](https://web.stanford.edu/group/sisl/public/defense_sidrane.pdf#page=35) 第 35 页将姿态示意与误差热图并置，色标紧贴图，底部导航标出章节。把热图坐标连回可观察的物理量，保留单位和色标方向。

复用时先回答该页的提问。定位部件用全景剖面，解释数学用行列追踪，比较性能用同尺度小多图，追踪因果或计算用连续路径。方案应能说出遮住标题后仍看得出的差别。
