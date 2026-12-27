# 视觉案例与可迁移方法

视觉参考只提供表达方式。研究新题材时，按实际任务查找同类论文原图与演讲成页，打开原图或渲染 PDF，记录链接、PDF 页码、第一视点、第二步、能解释什么、不能移植什么。只有摘要时标明未看图。不要把风格来源当科学依据。页码按 PDF 文件顺序。

## 从读图任务选构图

先从左列找到观众要做的动作，在 `reason` 说明从哪一例借什么关系，哪些语义必须留在原例。只把适用于本页的具体关系写进选中方案。下表的迁移方法和失败例是设计建议，与原例的实际内容分开。

| 构图与任务 | 案例定位 | 可迁移的空间关系 | 边界与失败例 |
|---|---|---|---|
| 全景与局部放大 · 找到某一步发生在哪里 | [CorrMLP，第 8–9 页](https://cvpr.thecvf.com/media/cvpr-2024/Slides/31722_HhBOWpY.pdf#page=8)，网络全景和模块细节 | 先让观众在全图定位一个接口，再沿无箭头引线读局部，保留输入输出方向。 | 仅相同部件可直接连回。把放大引线画成有向边，会多出一条计算路径。 |
| 爆炸分解与剖视 · 看清被遮住的层间关系 | [NASA Webb，第 41 页](https://science.nasa.gov/wp-content/uploads/2024/08/webbmediakit.pdf#page=41)，遮阳板五层截面 | 从整机圈选截面，沿法向拉开各层，将热侧和冷侧标回对应边。 | 适用于有明确层序的器件和材料。拉开的间隙不能用来读真实厚度，示意需注明。 |
| 连续形态变化 · 找到在哪里收窄、恢复 | [U-Net，图 1](https://arxiv.org/pdf/1505.04597#page=2)，特征图通道和空间尺寸分开标 | 沿一条中心线追踪同一对象，选一个维度用厚度表示，其他量就地标注，变化发生在对应算子处。 | 有离散变换时保留边界。通道减少却把三个方向一起缩小，会暗示空间下采样。 |
| 同基准镜像对照 · 找到唯一改变项 | [Stacking Your Transformers，第 12 页](https://neurips.cc/media/neurips-2024/Slides/95968.pdf#page=12)，两组实验步骤对齐 | 从相同输入沿平行轨道读到差异行，再看共同终点。以相同时间或条件对齐，必要时镜像排布标签。 | 不同时间窗不要强行对齐。镜像标签时反转一条时间轴会造成假趋势。 |
| 数据驱动构图 · 比方向、差值或份额 | [ResNet，图 4 和表 2](https://openaccess.thecvf.com/content_cvpr_2016/papers/He_Deep_Residual_Learning_CVPR_2016_paper.pdf#page=5)，训练轨迹和离散验证结果 | 走势用同轴位置，差值用同条件两点间的括线。分解量用同零点、同尺度的分段条。 | 离散点只连实测端点。把中心裁剪曲线与十裁剪结果拼在同一条线上会混淆口径。 |
| 单个样本追踪 · 跟随一个查询到其响应 | [Attention Is All You Need，图 3](https://arxiv.org/pdf/1706.03762#page=13)，单词 making 的注意力 | 固定一个查询，将各目标按原顺序对齐，保留所示层和头的标识，其他路径退后。 | 只代表该例。混合不同样本的连线，或把注意力权重当作因果效应，都会误导。 |
| 多尺度嵌套 · 核对局部与整体证据 | [AlphaFold，图 1b–d](https://yiheng-zhu.github.io/Yiheng/papers/5/AlphaFold2_Nature_2021.pdf#page=2)，结构叠合、结合位点和结构域 | 先定位尺度，再对照同层证据。对同一样本逐级标范围和方向，不同样本保留各自编号并列展示。 | 原例各面板是不同靶标。将 T1056 位点接到 T1049 结构上会捏造对应关系。 |
| 重复单元与节奏 · 数出各组及总量 | [ResNet，图 3](https://openaccess.thecvf.com/content_cvpr_2016/papers/He_Deep_Residual_Learning_CVPR_2016_paper.pdf#page=4) 的逐层排列与[表 1](https://openaccess.thecvf.com/content_cvpr_2016/papers/He_Deep_Residual_Learning_CVPR_2016_paper.pdf#page=5) 的重复次数 | 先用一个样例定义单位，再等距重复，以大间距分组。首尾例外单列，按来源逐组复算。 | 层、块和阶段分开数。不可把图 3 的 34 层块直接搬给 50 层。若刻度无法精确核验，改用带次数的括组。 |

## 更多演讲与论文参照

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
