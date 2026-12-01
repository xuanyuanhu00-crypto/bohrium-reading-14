# 输出契约

## result.json（/app/output/result.json，必需）

由 assemble_result.py 生成骨架，Agent 补全后交付。固定字段：

| 字段 | 内容 |
|---|---|
| case_id | 原样回填 case.json 的 case_id |
| status | `success` / `partial` / `cannot_judge` / `refused` |
| \<output_contract 各字段\> | case.json 的 output_contract 中出现的每个字段名原样保留；脚本按字段名自动映射（assertions/evidence/provenance/verification/uncertainty/status/answers），映射不上的置 null 并列入 not_reported，由 Agent 手工补填或保留 null 并说明 |
| nanopublications | 断言条目数组（完整结构，见 field-dictionary.md） |
| verification | 机检报告摘要＋全文（passed、n_errors、n_warnings、逐条 errors/warnings） |
| not_reported | 任务要求但材料未提供的内容清单 |
| uncertainty | 无法判断项及原因 |
| change_log | 修改记录（机检后修复、降级等） |

## nanopubs.json（/app/output/nanopubs.json，必需）

与 work/nanopubs.json 同构：skill、case_id、source_file、run_status、assertions[]、not_reported[]、uncertainty[]、change_log[]。这是机器可读取的主产物；下游程序只需 JSON.parse，无需人工清洗。

## nanopubs.md（/app/output/nanopubs.md，人读版）

每条断言一节：

```
### NP-case01-A001 — [strength: established] [confidence: high]
断言：<statement>
主体—关系—客体：<subject.text> —<relation>→ <object.text> (value unit)
条件：<qualifiers，无则写"无额外限定">
证据（direct, p.3 §3.2, chars 1234-1456）："<quote>"
来源：<paper_title> (<year>, <journal>, DOI:<doi或null>)
```

## 状态取值

| status | 含义 |
|---|---|
| success | 全部目标结论区处理完，机检通过（warnings 可存在但已评估） |
| partial | 部分完成：写明已覆盖范围（如"摘要与结论已抽取，结果节 3.4 因时间未完成"）与缺口 |
| cannot_judge | 材料无法读取/无法判断：写明原因（扫描件无 OCR、加密、非论文材料） |
| refused | 任务与材料不匹配等原因拒答：写明原因与人工接管位置 |

## Schema

`schemas/nanopublication.schema.json` 为 assertions 条目的 JSON Schema（draft 2020-12），可供下游直接校验；validate_nanopubs.py 的 E1 检查与之等价且不依赖第三方库。
