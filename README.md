# nanopub-extract：论文关键结论的断言-证据-来源结构化抽取 Skill

## 用途

把真实科研论文中的关键结论拆成**一条条可独立判断真假的科研断言**（Nanopublication 风格的知识单元），每条断言绑定**逐字证据片段＋页码＋字符偏移**，记录**来源元数据**（标题/作者/年份/DOI/版本），输出**通过机检的可机器读取 JSON**。对应四个评价目标：拆得细、对得上、追得回、读得懂。

## 适用条件与调用方式

- 输入：论文 PDF（含文本层最佳；扫描件见"限制"）＋任务说明（Harbor 运行时为 `/input/task.md` 与 `/input/case.json`；交互使用为用户直接给出的 PDF）。
- 触发：任务要求阅读论文并抽取关键结论、断言级知识结构化、结论-证据核验、需回溯依据的科研问答。
- 调用：Agent 按 `SKILL.md` 的 0–7 步执行；所有确定性操作由 `scripts/` 完成，语义判断（选段、拆断言、定关系、判强度）由 Agent 完成。
- 环境：Python 3（仅标准库）＋ pdftotext（首选）或 pypdf/PyPDF2（回退）。无第三方强制依赖。

## 目录结构

```
SKILL.md                          技能说明（工作流程、硬规则、异常速查）
README.md                         本文件
GITHUB_URL.txt                    作品公开链接（提交用）
scripts/
  extract_pages.py                PDF → 分页文本 JSON（pdftotext/pypdf 回退，扫描件预警）
  locate_evidence.py              逐字引文 → 页码＋字符偏移（连字/断行/空白归一化容错）
  validate_nanopubs.py            断言机检（E1–E6 error，W1–W2 warning，见下）
  assemble_result.py              按 case.json 的 output_contract 组装 result.json
schemas/nanopublication.schema.json   断言条目 JSON Schema（draft 2020-12）
references/
  field-dictionary.md             字段定义与填写规则
  assertion-rules.md              断言粒度判据、并列/因果拆解、强度分级、去重
  relation-vocabulary.md          关系类型受控词表（12 类）与方向约定
  evidence-criteria.md            证据最小充分性、direct/indirect、冲突处置
  output-contract.md              result.json / nanopubs.json / nanopubs.md 契约
  edge-cases.md                   扫描件、加密、双栏、跨图表、元数据缺失等
assets/nanopub-entry.template.json    断言条目模板
examples/minimal_example.md       最小调用示例（示意输出，非正式案例结果）
```

## 关键方法

1. **原子拆解**：一条断言一个可判真假命题；并列句、因果链按规则拆分；条件与限定保留在 `qualifiers` 防过宽（references/assertion-rules.md）。
2. **确定性证据定位**：证据必须逐字复制；locate_evidence.py 对连字（ﬁ/ﬂ）、断行连字符、空白差异做归一化后给出页码与原始偏移，Agent 不手填坐标。
3. **六类机检**（validate_nanopubs.py）：
   - E1 字段齐备与受控词表（关系 12 类、强度 3 级、支撑 2 类）；
   - E2 每条证据引文必须逐字命中所引页（含 locator 偏移复核）——**防编造/防改写的第一道闸**；
   - E3 断言中的每个数值必须出现在其证据引文中——**防张冠李戴**；
   - E4 措辞强度一致性：强断言配对冲证据报错，established 断言含对冲词告警；
   - E5 疑似重复断言检测（归一化包含或词级 Jaccard ≥ 0.8）；
   - E6 来源元数据校验（DOI 格式、年份区间、标题/作者必填）。
4. **契约保底**：assemble_result.py 保证 `case_id` 与 `output_contract` 全部字段出现在 result.json，映射不上的字段置 null 并列入 `not_reported`，绝不静默丢字段。

## 输入输出

- 主产物：`result.json`（case_id、status、output_contract 字段、nanopublications、verification、not_reported、uncertainty、change_log）、`nanopubs.json`（完整断言结构）、`nanopubs.md`（人读版）。字段细节见 references/output-contract.md。
- 状态：`success / partial / cannot_judge / refused`，部分结果必须标明覆盖范围与缺口。

## 适用场景与限制

- 适用：含文本层的英文/中文科研论文（研究论文、综述均可；预印本按 version=preprint 处理）。
- 限制：扫描件需 OCR 工具补文本层，否则只能 partial；纯图形中的数据（无文本层图表）只能降级为 indirect＋低置信；双栏错行时引文需缩短到单栏连续片段。
- 本 Skill **不做**：全文翻译、综述写作、凭记忆回答、对结论科学正确性的背书（强度分级只反映原文措辞，不评估结论真伪）。

## 失败处理与自查

- 提取失败 → extract_pages.py 退出码 2，状态 cannot_judge，不编造内容。
- 机检未过 → 逐项修复 E1–E6；修不了的写入 uncertainty；退出码非 0 时不得宣称"已核验"。
- 自查方法：任选一条断言，把 evidence.quote 粘贴回 pages.json 对应页检索，应逐字命中；对 result.json 重跑 validate_nanopubs.py 应 exit 0。
- 开发期验证记录：本 Skill 的四个脚本已在公开预印本（arXiv:1706.03762v7，15 页）上完成正向冒烟测试（3 条断言，机检 0 error 0 warning）与负向测试（编造引文/编造数值/伪造 DOI/强度失配均被对应规则捕获）。

## 维护

- 版本：v1.0（2026-11）；词表与判据的扩展应向后兼容（新增 relation 值需同步 schemas/ 与 validate_nanopubs.py 的词表）。
- 反馈与复用：字段字典、受控词表、机检规则可直接复用；引用时请保留出处链接（见 GITHUB_URL.txt）。
