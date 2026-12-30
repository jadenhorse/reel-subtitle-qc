# ReelQC · 短剧出海字幕交付质检

**发片前，知道漏了什么、改了什么、还有什么需要复核。**

为短剧出海、本地化制作和买方验收设计的离线工具。批量检查多集多语种 SRT、独立复交验收、可选本地 AI 语义复核。不需要 API Key 或账号。

**[下载 v0.8.0 便携版](https://github.com/jadenhorse/reel-subtitle-qc/releases/download/v0.8.0/ReelQC-v0.8.0-Portable.zip)** · [English](README.md) · [详细使用手册](docs/USAGE.zh-CN.md) · [质检报告](examples/report.html) · [复交验收单](examples/redelivery_receipt.html) · [模型实测](examples/benchmark/README.md)

![本地合成字幕质检工作台](examples/workbench-v08-en.png)

[28 秒实际操作演示](examples/quick-demo.webp)（原创虚构数据，语义复核使用真实本地模型）。

## 30 秒免安装体验

**[下载 v0.8.0 便携 ZIP](https://github.com/jadenhorse/reel-subtitle-qc/releases/download/v0.8.0/ReelQC-v0.8.0-Portable.zip)** · [正式发布与校验值](https://github.com/jadenhorse/reel-subtitle-qc/releases/tag/v0.8.0) · [28 秒演示视频](https://github.com/jadenhorse/reel-subtitle-qc/releases/download/v0.8.0/ReelQC-v0.8.0-quick-demo.mp4)

解压后运行（需 Python 3.10 或以上）：

```sh
python3 ReelQC.pyz web --port 0
```

打开终端显示的本机地址，选择 **EN / 中文**，点击合成示例。Windows 可将 `python3` 换成 `py -3`。单文件应用不需要 pip 安装、不下载模型，文件字节可复现。也可从源码构建：`python3 scripts/build-standalone.py --out ReelQC.pyz`。常规安装：`python -m pip install .`。

| 工作区 | 对应实际需求 |
|---|---|
| 单批质检 | 确认漏交、版本声明与哈希、时间轴、可读性、覆盖线索 |
| 复交验收 | 显式确认非标准命名和语种，区分补丁/全量，保留未变轨 |
| AI 复核 | MiniLM 本地推理，输出时间对齐与语义复核候选 |
| 选题雷达 | 分析可追溯题材快照、区域调查和本地剧本线索；不预测爆款概率 |

内置原创 4 集 × 3 语种样例：应交 12 条、实交 11 条；4 个阻断、5 个警告。只检查被启用的条件，CHECKED 不代表人工审核通过。[更多使用方法](docs/USAGE.zh-CN.md)。

## AI 能力不是黑盒

新增 30 个原创中英、英葡翻译挑战样例，区分正确表达、角色互换、否定、时序、数字变化、漏译等情形。报告同时公开命中和漏检，阈值实验不等于真实场景准确率。[评测方法与结果](examples/benchmark/README.md)。模型需独立下载并校验 SHA-256，不随单文件分发。

## 选题辅助（实验）


内置榜单和调查均为原创虚构示例，二者独立展示。允许导入自己的同口径 CSV，比较两个日期；不凭单期数据声称趋势，不用相似度冒充预测概率。[来源和口径](examples/RADAR.md)。

## 开源参与

**[首批用户反馈：供应商还需补交什么？](https://github.com/jadenhorse/reel-subtitle-qc/issues/2)** 欢迎体验虚构的部分复交验收单（实收 3/4、仍有一条漏交），指出不清楚的标签或真实工作流中的缺口。无需上传客户资料，也不要求 Star。

[贡献指南](CONTRIBUTING.md) · [更新记录](CHANGELOG.md) · [发布清单](docs/RELEASE.md) · [MIT 许可](LICENSE)。请用原创或获授权的最小示例反馈问题。不要上传客户资料、私有字幕、真实验收凭证或模型权重。
