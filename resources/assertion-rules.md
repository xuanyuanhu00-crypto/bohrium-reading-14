# 断言拆解规则（拆得细）

## 1. 原子性判据

一条断言必须能被一个"真/假/无法判断"的回答单独裁定。自检：把断言单独拿给不知道原文的人，能否做实验或查数据判定其真假？若答案依赖句内另一命题，则未拆够。

- 整段摘要塞进一个 statement → **不合格**。
- "催化剂 X 在 300 °C 下活性提高 40% 且稳定性保持 100 h" → **两条**断言（活性、稳定性），共享 conditions。
- "X 通过抑制 Y 提升了 Z" → **两条**：机制断言（X inhibits Y）＋结果断言（X improves Z），在机制断言的 qualifiers.method_context 注明因果关联由原文提出。

## 2. 并列与因果结构处理

| 原文结构 | 拆解 |
|---|---|
| A and B（并列谓语/宾语） | 每个并列成分一条，除非合并后仍只含一个可判命题（如"A 和 B 均为铜氧化物"中 A、B 各自一条更稳）。 |
| A because/through/via B（因果） | 结果断言＋机制断言两条；机制断言 strength 不得高于原文对机制的措辞。 |
| A, whereas B（对比） | A、B 各一条，对比关系可记入 qualifiers。 |
| 数值范围/多条件 | 一条断言内保留全部条件于 qualifiers；不同条件下的不同结果拆多条。 |

## 3. 条件与限定保留（防过宽）

断言过宽是主要失分点。凡证据中出现以下限定，必须进 qualifiers 或 statement：

- 实验条件：温度、压力、浓度、电位窗口、负载量、时间；
- 体系范围：材料组成、器件结构、数据集、样本量、患者队列；
- 方法前提：表征手段、计算方法（如 "DFT calculations suggest" 不得写成实验事实）；
- 统计限定：显著性、置信区间。

反例：原文"在 1 M KOH 中过电位为 320 mV"被写成"该催化剂过电位为 320 mV" → 过宽，机检 E3 抓不到但人工核会失分。

## 4. 强度分级（strength.level）

以原文措辞为准，不评估结论本身的科学可靠性：

| level | 原文措辞特征 | 例 |
|---|---|---|
| established | demonstrate, confirm, show（对实验事实的直陈）, 证实, 表明（实验结果直陈） | "XRD confirms the phase" |
| suggestive | suggest, indicate, likely, may, 初步表明, 提示 | "results suggest a synergistic effect" |
| speculative | propose, hypothesize, expect, 有望, 推测, 展望 | "we expect this strategy to generalize" |

机检 E4：statement 含强措辞而证据含对冲措辞 → error；established 断言自身含对冲词 → warning。

## 5. 不拆为断言的内容

- 纯背景常识、文献综述转述（除非任务就是抽取文献主张，此时 provenance 记被引文献信息于 note）；
- 实验步骤描述（"样品在 800 °C 煅烧 2 h"是方法不是结论）——除非任务是方法提取；
- 图表标题本身（信息在图内，不可提取时按 edge-cases.md 处理）。

## 6. 去重与合并

同一命题在不同章节重复（摘要＋结论）：保留**一条**断言，evidence 数组收录多处片段。机检 E5 检出疑似重复时：合并，或在 qualifiers 中区分两者实际不同的范围。
