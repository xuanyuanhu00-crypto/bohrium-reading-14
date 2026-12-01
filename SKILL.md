---
name: nanopub-extract
description: 把真实科研论文中的关键结论拆成一条条可独立判断真假的科研断言（Nanopublication），为每条断言绑定逐字证据片段与页码/偏移定位，记录来源元数据，输出通过机检的可机器读取 JSON。当任务是阅读论文并抽取关键结论、断言级知识结构化、证据绑定、结论-证据核验、科研问答需回溯依据，或输入为论文 PDF/全文并要求输出结构化断言时使用。不适用于：凭记忆脱离原文回答、撰写综述正文、把整段摘要塞进一个字段的粗放摘要。
---

# nanopub-extract：论文关键结论 → 断言-证据-来源结构化抽取

围绕四个目标设计：**拆得细**（一条断言只含一个可判真假的命题）、**对得上**（每条断言绑定最小充分逐字证据片段）、**追得回**（断言→证据→页码/偏移→论文→DOI 链路完整）、**读得懂**（JSON 通过 Schema 与锚点机检，下游可直接解析）。

确定性工作全部在脚本里（提取、定位、机检、组装），Agent 只做语义判断（选段落、拆断言、定关系类型、判强度），因此任何 Agent 按本文件执行都能得到可复核的结果。

## 工作流程（必须按序执行）

### 0. 识别输入与边界
- Harbor 运行时：读 `/input/task.md` 与 `/input/case.json`，论文 PDF 在 `/input` 下查找；工作目录 `/app/work`，最终产物写入 `/app/output`。交互使用时为用户给出的 PDF 与要求。
- `case.json` 含 `output_contract` 时，其字段**必须原样**出现在最终 `result.json` 中（第 6 步由脚本保证）。
- **不要凭文件名、领域标签或摘要印象假设内容**，一切以下一步提取的文本为准。预算有限（约 64 次请求/900 秒）：先跑脚本，再做语义工作；每个中间结果即时落盘。

### 1. 分页提取文本
运行 `python scripts/extract_pages.py <论文.pdf> work/pages.json`。
- 输出含每页文本、字符数与 `low_text_pages`。低文本页超过 1/3 → 疑似扫描件：有 OCR 工具则对缺文本页 OCR 后补入，否则状态记 `partial` 并说明（references/edge-cases.md）。
- 加密/无法提取 → 状态 `cannot_judge`，写明原因，不编造。

### 2. 圈定关键结论文本
- 从 pages.json 中定位：摘要（Abstract）、结论（Conclusions/Concluding Remarks）、结果与讨论各节**末段**、亮点（Highlights）。这些是关键结论的高密度区。
- 正文过长时分批处理，每批断言即时追加写入 `work/nanopubs.json`。
- 数量控制：每案例抽取 **10–30 条**断言，优先摘要与结论中的核心主张；不要为凑数把背景知识、文献综述内容拆成断言（除非任务要求）。

### 3. 断言拆解（拆得细）
按 `references/assertion-rules.md` 执行，要点：
- **一条断言 = 一个可独立判真假的命题**。并列句（"A 提升且 B 下降"）、因果句（"X 通过 Y 导致 Z"）拆成多条，因果链的"机制断言"与"结果断言"分开。
- 保留**条件与限定范围**（温度、浓度、体系、方法、数据集）于 `qualifiers`；原有限定不得丢弃导致断言过宽。
- 断言措辞强度沿用原文层级（证实/表明/初步表明/有望），记入 `strength`；不得拔高。
- 主体、关系、客体按 `references/relation-vocabulary.md` 的受控词表填写；关系方向（谁作用于谁）不得颠倒。
- 字段定义见 `references/field-dictionary.md`；条目模板见 `assets/nanopub-entry.template.json`。

### 4. 证据绑定（对得上、追得回）
对每条断言：
1. 从 pages.json **逐字复制**支撑该断言的最小充分片段（通常 1–3 句；判据见 references/evidence-criteria.md）。
2. 运行 `python scripts/locate_evidence.py work/pages.json "<引文>"`（引文长时写入临时文件用 `@文件` 传入），取返回的 `page/start/end` 填入 `evidence.locator`。
3. 区分 `support: direct`（片段本身即支撑）与 `indirect`（需一步推论，必须在 `note` 写明推论链）；证据跨图表/跨页时逐条列出多个 evidence 条目。
4. 找不到支撑片段的断言：不得写成事实——标注 `flags: ["no_direct_evidence"]` 并降级 confidence，或移入 `not_reported`。

### 5. 来源元数据（追得回）
- 从论文首页与 PDF 元数据提取：标题、作者（全列）、年份、期刊/会议、DOI、版本（预印本/正式发表）、数据来源标识符（若有）。
- 无法从材料确认的字段写 `null` 并在 `uncertainty` 说明，**不得编造 DOI 或作者**。DOI 格式由机检校验。

### 6. 机检与修复（读得懂）
运行 `python scripts/validate_nanopubs.py work/nanopubs.json work/pages.json work/report.json`。
- 逐项修复 errors：E1 字段/词表 → 改正；E2 引文未命中 → 重跑 locate_evidence.py 逐字复制；E3 断言中的数字不在证据里 → 补证据或改断言；E4 措辞强度与证据不一致 → 降级；E6 来源缺失 → 补录或标 null。
- warnings（证据过长、疑似重复、间接证据缺注）尽量修复；无法修复的在 `uncertainty` 说明。
- 退出码非 0 时**不得**宣称结果已核验；可交付部分结果并如实记 `partial`。

### 7. 组装输出
运行 `python scripts/assemble_result.py /input/case.json work/nanopubs.json work/report.json output/result.json`。
- 脚本保证 `case_id` 与 `output_contract` 全部字段出现；无法映射的字段列入 `not_reported`，由 Agent 手工补填或保留 `null`。
- 同时输出 `output/nanopubs.json`（完整断言结构）、`output/nanopubs.md`（人读版，逐条：断言、证据引文、页码、来源），结构见 `references/output-contract.md`。
- 状态取值 `success / partial / cannot_judge / refused`，附原因、未报告项、不确定性、需人工接管位置。

## 诚实性硬规则
1. 未报告 → 写"未报告"；无法判断 → 写明原因；材料冲突 → 并置双方及出处。三者不得写成事实。
2. 证据引文必须逐字来自提取文本；机检未通过的锚点不得宣称"已核对"。
3. 不编造 DOI、作者、数值、图表内容；图表内容不可提取时写"图 N 内容未提取，需人工查看原 PDF 第 N 页"。
4. 部分完成也必须产出可用部分结果，标明覆盖范围与缺口。

## 异常处理速查
扫描件、加密文档、双栏错行引文、证据跨图表、断言无支撑、断言与证据冲突、字段缺失、超长文：见 `references/edge-cases.md`。

## 资源清单
- `scripts/extract_pages.py`：分页提取 PDF 文本（stdlib＋pdftotext/pypdf 回退）。
- `scripts/locate_evidence.py`：逐字引文 → 页码＋字符偏移（连字/断行/空白归一化容错）。
- `scripts/validate_nanopubs.py`：断言机检（Schema E1／锚点 E2／数值一致 E3／强度一致 E4／去重 E5／来源 E6＋最小充分 W1／间接证据注 W2）。
- `scripts/assemble_result.py`：按 output_contract 组装 result.json。
- `references/`：字段字典、断言拆解规则、关系受控词表、证据判据、输出契约、边缘情况。
- `assets/nanopub-entry.template.json`：断言条目模板。
- `examples/minimal_example.md`：最小调用示例（示意输出，非正式案例结果）。
