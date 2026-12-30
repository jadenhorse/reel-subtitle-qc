# Reel Subtitle QC · 短剧出海字幕交付质检

**让漏交、错版本和结构问题在发片之前被发现。**

面向短剧本地化制作、翻译工作室、字幕交付验收人员。独立离线工具，支持按集数和语种检查交付矩阵、声明版本与 SHA-256、SRT 格式、时间轴、阅读速度、疑似覆盖缺口与词表一致性。基础规则和复交验收无需账号、API Key 或第三方运行依赖。v0.4 可选语义层需本地 ONNX Runtime、NumPy 与 tokenizer。

## 操作界面

![Synthetic local workbench](../examples/workbench-v05.png)
```sh
reelqc web --port 8765
```

打开 http://127.0.0.1:8765/?lang=zh ，也可用 EN / 中文 切换四个工作区，也可在 Mac 双击项目里的 `Start-ReelQC.command`，并打开终端显示的网址。界面可选择字幕文件夹，导入合同与交付清单，运行质检并导出报告。支持一键合成演示。仅监听本机地址，传输不离开电脑，数据放临时目录并清理；网页模式合计限 20 MB，较大批次用 CLI。Ctrl-C 停止。

## 快速体验

```sh
python -m pip install .
reelqc demo --out demo-output
```

打开 `demo-output/report/report.html`。内置**原创合成样例**：4 集、3 语种，12 条应交字幕中实际 11 条，故意加入 4 个阻断问题和 5 个待人工复核提示。

可以先生成 60 集、4 语种的可编辑合同模板：

```sh
reelqc init --series example-series --episodes 60 --source zh --languages zh,en,ja,ko --revision v2 --out contract.json
```

正式使用：把字幕按 `EP001/zh.srt`、`EP001/en.srt` 等路径放置；使用交付合同 JSON 明确要求的集数、语种、版本、时长、阅读速度、词表等。其中版本核对需要提交方提供交付清单，以及每个文件的 SHA-256。供货方可以使用 `reelqc receipt --root delivery --contract contract.json --revision v2 --out receipt.json` 生成声明清单，但它不是独立来源认证。

```sh
reelqc audit --root delivery --contract contract.json --receipt receipt.json --out qc-output
```

输出 HTML（支持筛选）、JSON、CSV，保留原文件。合同与收货清单格式见 [English README](USAGE.md)。未要求版本核对时可省略 expected_revision 和 receipt。

- HOLD：有阻断问题。
- REVIEW：有需人工核查的警告，无阻断问题。
- CHECKED：现有检查未发现问题，并不等于专业翻译或视频审核通过。
- 返回码 0（CHECKED）、1（HOLD/REVIEW）、2（输入或输出错误）。

默认阈值是示例，可按客户要求调整，并非任何平台官方认证。工具不检查影音画面、不验证声明版本来源。可选语义层只筛查复核候选，不保证翻译语义真实性。时间覆盖率和人名词表提示均需人工核查。报告无字幕原文，但项目标识和哈希可能敏感，对外发报告前请审查。

[示例报告](../examples/report.html) / [JSON](../examples/report.json) / [CSV](../examples/findings.csv)


## v0.2 复交验收（CLI）

```sh
reelqc redelivery-demo --out redelivery-demo
```

[示例复交验收单](../examples/redelivery_receipt.html)：2 集 × 2 语种，初交缺 1 条轨且另 1 条有重叠。明确声明的补丁仅替换指定轨，保留其余轨；重新质检后 2 条未变、1 条修复、1 条新补交。如果补丁只修重叠，漏交仍阻断；如果把相同补丁误作全量复交，则缺少的原轨也会被标为漏交。父批次 ID 和哈希必须匹配，重复轨或文件字节变化会拒绝比较。原报告与当前报告均保留。

详见英文 README 的命令。全量和增量复交必须明确声明，不根据文件名猜版本。该 CLI 能力在 v0.3 网页复交工作台中也可使用，不代表人工确认翻译合格，不验证来源身份。

[双供应商模拟交付实验](../examples/HANDOFF.md)：显式映射非标准命名，先阻断语言歧义与重复轨，明确排除项后复交；漏交仍不放行。仅为本地合成实验，并非生产导入器。

## v0.3 买方复交验收工作台

本地启动后打开 http://127.0.0.1:8765/?lang=zh ，也可用 EN / 中文 切换四个工作区intake，或者从单批质检页面进入。先加载双供应商合成演示，查看重复轨和语种冲突，再应用示例买方确认并复查。修复第一集仍缺第二集时，验收单为 HOLD。

实际操作：选择合同、两个批次、声明剪辑版本，选取初交/复交 SRT 目录；按精确文件相对路径生成或导入 UTF-8 CSV 映射，采用/排除（排除写理由），预览无冲突后确认并复查。选择增量或全量复交，下载 HTML/JSON 验收单。两批合计 20 MB，仅本机临时处理，不改原始文件、不根据文件名猜测语种、未验证实际剪辑或翻译。仅支持每集每语种一条字幕轨。

## v0.4 本地 AI 语义复核（可选）

默认规则引擎保持不变。可选第二层采用时间区间连通分组（支持一对多、多对一），用 [多语言 MiniLM](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) INT8 ONNX 进行 384 维向量编码、掩码均值池化、归一化余弦相似度。固定公开权重及 tokenizer 的 SHA-256，完全本地 CPU 推理，无 API。

```sh
python3 -m pip install '.[semantic]'
python3 scripts/install-minilm.py  # 明确下载约127MB的公开模型
reelqc semantic-demo --out semantic-demo
reelqc semantic-audit --root delivery/ --contract contract.json --out semantic-output --threshold 0.48 --limit 500
reelqc web --model-dir .models/minilm
```

网页 /semantic 支持独立规则 + AI 复核；/intake 中可勾选复交后附加语义复核，规则 HOLD 不会被 AI 覆盖。相似度低是模型候选；缺少对齐原文/译文、数字变化和疑似原文未翻译为规则候选。无效轨、过短/过宽/超长 token 窗口不乱给分。阈值 0.48 为试验值，需真实人工标注语料校准。

[真实模型合成样例](../examples/semantic_reference.html)：英→中、英→葡 12 个窗口，11 个获模型评分，3 个待复核（刻意错译、漏译候选、数字变化各一个）。这不是准确率测试；报告提供时间戳和字幕条号、不含字幕原文。具体参见 [算法与模型来源](../examples/SEMANTIC.md)。

## v0.5 · 工作台重设计

统一深色工作区、左侧导航、紧凑参数栏、连续指标面板、可交互复核筛选与导出菜单。模型及规则能力沿用 v0.4；窄屏仅表格区域横向滚动。

## v0.6 · 爆款选题雷达

打开 /radar 工作区，查看原创虚构快照或用户获授权的题材数据、组合及并列参照；虚构问卷与榜单份额独立展示。支持 UTF-8 CSV 导入和虚构两期趋势演示，同口径的不同日期才可计算榜单份额变化。真实样本只有一个日期时不会伪造趋势。

输入文本或 SRT，提取前10秒（仅有时间轴时）、冲突、反转/揭晓关键词、悬念及关系角色线索，可选本地 MiniLM 题材相似度，输出时间点和可复核依据。未训练爆款分类器，不输出命中概率。详细来源与定义见 [市场快照及方法](../examples/RADAR.md)。未来若有授权真实曝光、留存、转化、收入/成本数据，可按 [数据模板](../examples/radar_outcomes_template.csv) 设计模型训练，但当前不声称已有该模型。

