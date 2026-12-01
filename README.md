# 科研断言抽取 Skill（nanopub-extract）

把真实科研论文中的关键结论拆成**原子断言、逐字证据、来源可溯**的可机器读取结构，面向"拆得细、对得上、追得回、读得懂"四个 Nanopublication 高频难点。

## 设计原则

- **确定性脚本做结构与校验，模型只做语义判断。** 分页提取、证据定位（页码＋字符偏移）、六类机检（E1–E6）、契约组装全部由 Python 确定性完成（0 次模型请求）；模型只做读题、圈定结论区、拆解断言、定关系类型、判强度措辞、按机检修复、收口。
- **多 agent 兼容。** 智能在脚本里，不在某个 agent 的提示词格式里；SKILL.md 只写接口与契约，任何 agent 都能跑同一套脚本得到字节级一致的可核验结构。
- **机检兜底防编造。** 证据必须逐字命中所引页（E2）、断言数值必须出现在证据中（E3）、措辞强度必须与证据一致（E4）、DOI/年份/作者必须真实（E6）——机检未通过不得宣称已核验。

## 文件结构

```
SKILL.md                        # 薄接口：触发条件/输入输出/工作流/异常处理
README.md                       # 本说明
GITHUB_URL.txt                  # 作品 GitHub 公开链接（第一行）
scripts/
  extract_pages.py              # PDF → pages.json（分页文本 + 扫描件预警，pdftotext/pypdf 回退）
  locate_evidence.py            # 逐字引文 → 页码+字符偏移（连字/断行/空白归一化容错）
  validate_nanopubs.py          # 断言机检 E1–E6 + W1–W2 → report.json
  assemble_result.py            # 合并 → result.json（契约）+ nanopubs.json / nanopubs.md
resources/
  nanopublication.schema.json   # 断言条目 JSON Schema（draft 2020-12）
  nanopub-entry.template.json   # 断言条目模板
  field-dictionary.md           # 字段定义与填写规则
  assertion-rules.md            # 断言粒度判据、并列/因果拆解、强度分级、去重合并
  relation-vocabulary.md        # 关系类型受控词表（12 类）与方向约定
  evidence-criteria.md          # 证据最小充分性、direct/indirect、冲突处置
  output-contract.md            # result.json / nanopubs.json / nanopubs.md 契约
  edge-cases.md                 # 扫描件、加密、双栏、跨图表、元数据缺失等
examples/
  minimal_example.md            # 最小调用示例（含标注为"示例"的输出）
tests/
  run_tests.py                  # 自测（合成样例，含正/反两例）
```

## 依赖与安装

- Python 3.9+；标准库即可运行全部四个脚本（`locate_evidence` 被 `validate_nanopubs` 同目录引用）。
- PDF 输入优先用系统 `pdftotext`（`-layout`），缺失时自动回退 `pypdf`/`PyPDF2`；两者都不可用时按 SKILL.md 降级：用 harness `pdf-text-tool` 取文本落成 `.txt`，再构造同构的 `pages.json`。
- 运行环境工具：`pdf-text-tool`、`pdf-render-tool`、`ocr-tool`（评测沙箱提供）。

## 使用流程

```bash
# 1. 提取（0 次模型请求）
python scripts/extract_pages.py <material.pdf> /app/work/pages.json

# 2. 模型圈定 Abstract/Conclusions 等关键结论区，拆解断言并逐字绑定证据 → nanopubs.json

# 3. 每条证据定位（0 次模型请求）
python scripts/locate_evidence.py /app/work/pages.json "<quote>"

# 4. 机检（0 次模型请求）
python scripts/validate_nanopubs.py /app/work/nanopubs.json /app/work/pages.json /app/work/report.json

# 5. 模型按未通过项修复 nanopubs.json，重跑 4 至 errors=0

# 6. 组装契约 + 人读版
python scripts/assemble_result.py /input/case.json /app/work/nanopubs.json /app/work/report.json /app/output/result.json
```

## 输入要求

- `/input/case.json`：含 `case_id` 与材料路径；`/input/task.md`：含任务要求与 `output_contract` 字段名。
- 材料：论文 PDF（优先）或全文文本。**读实际文件内容**，不凭标签猜测。

## 断言条目格式

见 `resources/field-dictionary.md` 与 `resources/nanopublication.schema.json`。每条断言：`id`（`NP-<case>-A000`）、`statement`（单一可判真假命题）、`subject`/`relation`/`object`（12 类受控词表，方向不可颠倒）、`qualifiers`（条件与限定范围）、`strength`（established/suggestive/speculative ＋ 原文措辞）、`evidence[]`（逐字 `quote` + `page` + `locator` 偏移 + `direct`/`indirect`）、`provenance`（标题/作者/年份/DOI/版本）、`confidence`。

## 证据绑定约定

- `locator` 的 `start`/`end` 一律由 `locate_evidence.py` 生成，指回 `pages.json` 原始页文本，不手填；
- quote 保留 PDF 提取文本的原始断行与缩进，归一化（连字 `ﬁ/ﬂ`、断行连字符、空白折叠）只做匹配容错，**不得人工改写**；
- 一条断言可由多个 evidence 条目支撑（摘要主张＋正文数据），重复命题合并为一条、多处片段并列。

## 未绑定标注规则

- 找不到支撑片段：移出 `assertions`，列入 `not_reported`，不得充数；
- 证据仅在图形像素中：`support=indirect` + `confidence=low` + `figure_only_evidence`；
- 材料内部冲突：并置双方 + `conflict_with_<A00X>`，不调和。

## 限制（诚实声明）

开发期用含 PDF 连字、同页重复引文及带符号小数的样本核验。定位能回到第二次出现的原始位置，并能识别由负值改为正值、或以数字子串冒充原值。引文是否支持正确的主体、关系方向、适用条件和因果强度仍需语义复核。

- 断言拆解、关系类型选择、强度分级为模型语义判断，机检覆盖"逐字命中、数值一致、强度措辞、词表合法、去重、元数据格式"六类硬约束，**但语义忠实度（如 subtle 的限定丢失）仍需人工复核**；
- 双栏论文中夹入邻栏文字的引文可能定位失败，需缩短片段或拆多段绑定；
- 扫描件依赖 OCR 质量；纯图形数据无法逐字核验时一律降级，不当作 direct 证据。

## 维护

- 版本：v1.0（2026-12）；受控词表扩展须同步 `resources/relation-vocabulary.md`、`nanopublication.schema.json` 与 `validate_nanopubs.py`。
- 复用：`field-dictionary.md` / `relation-vocabulary.md` / `evidence-criteria.md` 可直接迁移到其它学科的断言抽取任务。
- 自测：`python tests/run_tests.py`（合成样例，含正/反两例）。
