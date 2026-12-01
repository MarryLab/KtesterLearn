# KTester 证据溯源型测试预期结果研究：第一阶段分析

日期：2026-11-29  
工作区：`E:\KTester-main`  
阶段状态：仅完成源码还原、文献核验、方案设计和实验设计，未修改 `code/` 下功能代码。

## 0. 结论先行

该方向可以继续，但必须收缩研究主张。

不建议把创新点表述为“用业务需求、Javadoc 或检索增强来生成断言”。截至本报告核验日期，已有工作分别覆盖了：

- Javadoc 对 LLM Oracle 生成的影响；
- 仅凭自然语言业务需求生成测试断言；
- 执行反馈修复导致的“Self-Repair Trap”；
- 多模型共识、后置条件检查和确定性断言路径校验；
- Oracle 正确性、变异检测和规格式测试之间的能力差异。

仍然可能形成研究贡献的部分是：

> 将每个确定性 Oracle 建模为可机器复核的“证据包 + 推导记录 + 验证状态”，并在 KTester 的三类场景和 Java 测试生成链路中保持该证据链不被合并、修复和执行反馈破坏；同时分别测量 Oracle 正确性、证据有效性和人工审查收益。

这个贡献更接近“可审计的 Oracle 中间表示与验证方法”，而不是一种全新的 Oracle 生成模型。它能否达到论文级贡献，取决于：

1. 是否能建立独立的 Oracle Gold Set；
2. 验证器是否真的独立于生成模型，而不是“LLM 检查 LLM”；
3. 人工审查实验是否能显示超出已有文档增强工作的收益；
4. 能否把“执行通过”与“预期正确”明确分开。

当前 KTester 数据集的最大技术风险是：它不是业务需求数据集。111 个目标方法中，静态统计只有 72 个带方法级 Javadoc，47 个能按常见命名定位到原开发者测试；没有任何受控业务需求文档。直接声称“业务需求验证”会缺少可靠 Gold Set。

因此第一阶段建议采用双轨设计：

- 真实 KTester 数据上研究“文档和契约证据 + 开发者测试参考 + 实现行为证据”的可追溯 Oracle；
- 另建一个小型、人工确认的 requirement-to-oracle benchmark，研究业务需求级正确性。

实现证据只能证明“当前程序如何运行”，不能自动标记为“业务上应该如何运行”。

## 1. 基线与环境确认

已执行：

```powershell
cd E:\KTester-main\code
..\.venv\Scripts\python.exe -m unittest discover -s tests -v
..\.venv\Scripts\python.exe -m compileall -q .
```

结果：

- 现有 8 个 Python 单元测试全部通过；
- Python `compileall` 通过；
- Java 17.0.12 路径存在：`D:\JDK_17\jdk-17.0.12_windows-x64_bin\jdk-17.0.12`；
- 使用 Java 17 时 Maven 3.9.16 正常运行。

当前工作区没有 Git 提交历史，所有文件均处于未跟踪状态。因此不能依赖本地 Git diff 判断哪些内容是原始 KTester。已将上游 `SYSUSELab/KTester` 浅克隆到临时目录进行对照，上游 HEAD 为：

```text
fce83f1a4b9aa3f1d54598b62027bc17bb585383
2026-04-03 12:16:06 +0800
Revise README
```

本地与上游在核心 Oracle 路径上的主要差异是：

- 本地增加了 `GenerationBudget` 自适应测试数量限制；
- 本地 `LLMCaller` 增加 `MAX_TOKENS`、thinking disabled 和 usage 记录；
- Oracle 数据格式、三类场景 Prompt 和修复策略没有证据机制。

因此，后续实验需要区分两个基线：

- `A_paper`：严格复现上游或论文配置；
- `A_matched`：与 B/C 使用相同本地模型、预算、并发和最大 Token 的 KTester。

因果关系比较应主要使用 `A_matched`，论文外部对照才使用 `A_paper`。

安全注意：`code/settings.py` 当前包含明文 API Key。该密钥不应出现在论文、截图、提交记录或公开仓库中，建议立即轮换并改为环境变量。本报告不记录密钥值。

## 2. 原始 KTester 真实执行流程

默认配置位于 `code/settings.py`：

- `CASE_THEN_CODE = True`；
- `PROMPT_LIST = ['condition', 'io', 'exception']`；
- `MODEL = 'deepseek-flash'`；
- `TEMPERATURE = 0.5`；
- `MAX_TOKENS = 8192`；
- `FIX_TRIES = 3`。

`generate_unit_test.py` 的真实流程如下：

```text
dataset_info.json
  |
  v
运行 generate_unit_test.run()
  |
  +-- 将 prompt 名称改写为 condition4case/io4case/exception4case
  |   同时追加 gencode
  |
  +-- generate_init_prompts()
  |     +-- CodeSearcher.collect_construct_context()
  |     +-- 合并类 Javadoc、构造器、依赖类、已有测试、调用例子
  |     +-- 渲染 init_structure.j2
  |
  +-- generate_test_case_prompts()
  |     +-- CodeSearcher.collect_usage_context()
  |     +-- 估算测试数量预算
  |     +-- 渲染 condition4case/io4case/exception4case
  |
  +-- generate_testclass_framework()
  |     +-- LLM 生成测试类骨架
  |     +-- TestClassUpdator 插入骨架
  |
  +-- generate_case_then_code()
  |     +-- 依次调用 condition4case、io4case、exception4case
  |     +-- 每轮把已有场景 repr 作为 <cases_json>
  |     +-- FormattedTestcase 合并场景
  |     +-- 写 cases.json
  |     +-- gencode_from_case.j2 生成 Java 测试方法
  |     +-- TestClassUpdator 插入测试方法
  |
  +-- verify_test_classes()
        +-- javac 编译
        +-- JUnit 执行
        +-- 规则修复
        +-- LLM 修复
        +-- 选择最高 test pass rate 版本
```

关键源码位置：

| 阶段 | 文件 | 关键位置 |
|---|---|---|
| 主流程 | `code/generate_unit_test.py` | `run()`，48-94 |
| 初始化 Prompt | `code/procedure/generate_prompt.py` | `generate_init_prompts()`，10-48 |
| 场景 Prompt | `code/procedure/generate_prompt.py` | `generate_test_case_prompts()`，51-94 |
| 测试类骨架生成 | `code/procedure/generate_code.py` | `generate_testclass_framework()`，23-82 |
| 场景到代码主链路 | `code/procedure/generate_code.py` | `generate_case_then_code()`，248-336 |
| 场景容器与去重 | `code/procedure/generate_code.py` | `FormattedTestcase`，174-245 |
| 编译执行修复 | `code/procedure/post_process.py` | `check_test_class()`，214-276 |
| 上下文检索 | `code/tools/code_search.py` | `collect_construct_context()`，169-258；`collect_usage_context()`，261-351 |
| Javadoc 抽取 | `code/Java/project-info-process/src/extractor/JavaParserExtractor.java` | 97-114 |
| 信息落盘 | `code/Java/project-info-process/src/extractor/CodeInfoExtractor.java` | 97、180、303-319 |

## 3. Expected Result 的真实生成位置

Expected Result 不是独立阶段生成的。当前流程在测试场景 Prompt 中一次性要求 LLM 输出输入、描述和预期：

- Condition：`code/templates/condition4case_cov.j2`，15-18、33；
- IO：`code/templates/io4case_guide.j2`，16-19、34；
- Exception：`code/templates/exception4case_check.j2`，11-15、30。

三个模板都只要求：

```json
{
  "input": [
    {"parameter": "param name", "value": "param value"}
  ],
  "expected": "expected exception or behavior",
  "description": "test scenario description"
}
```

这里存在几个事实：

1. `expected` 是自由文本，不是带类型和比较器的结构；
2. 没有 `scenario_id`；
3. 没有证据 ID、文件、行号、引用；
4. 没有推导规则；
5. 没有验证状态；
6. 没有证据不足时的断言降级策略；
7. 没有判断 Expected Result 是否来自规格、契约、测试还是实现。

Java 代码生成阶段使用 `code/templates/gencode_from_case.j2`。它要求覆盖所有场景，但没有要求逐场景映射 Expected Result，也没有要求保留证据链或拒绝无依据断言。因此即使中间 JSON 增加了证据字段，如果不改这里，证据也可能在 Java 代码生成时丢失。

## 4. 已确认的问题与代码风险

### 4.1 证据地位没有建模

`collect_usage_context()` 会收集类和方法的 Javadoc，也会收集实现中的调用和字段依赖。但在后续数据结构中，这些信息只变成 Prompt 上下文，不会以来源类型、权威等级或可追溯位置记录下来。

结果是：

- 需求、Javadoc、旧测试和实现代码进入同一个上下文；
- LLM 可以混用这些信息；
- 最终 `cases.json` 无法区分“规格要求”与“当前实现行为”。

### 4.2 Javadoc 已有内容，但没有精确来源位置

`JavaParserExtractor` 只保存 `getContent()` 后的 Javadoc 文本。位置提取函数 `getPosition()` 主要用于字段、方法体等 AST 节点，但 Javadoc 本身没有独立的 `start_line/end_line` 元数据。

因此现有索引不能直接支撑：

- 精确页码范围；
- 引用原文的 span hash；
- 源文件变更后的失效检测；
- 人工点击跳转到证据。

MVP 必须从真实文件重新抽取证据 span，而不是让 LLM 自己填写行号。

### 4.3 `FormattedTestcase` 会静默丢弃冲突 Oracle

`merge_test_cases()` 的重复判断只比较输入参数和值，不比较 `expected`。同一输入在不同视角下产生不同 Expected Result 时，后一个用例会被当作“重复”丢弃。

这会把本应成为“证据冲突”的情况变成静默数据丢失，也会破坏后续统计。

### 4.4 场景 Prompt 传入 `context_dict`，但三个 4case 模板未消费它

`generate_test_case_prompts()` 创建了 `context_dict: usage_context`，但：

- `condition4case_cov.j2` 只渲染 `class_code`；
- `io4case_guide.j2` 只渲染 `class_code`；
- `exception4case_check.j2` 只渲染 `class_code`。

此外，`class_code` 是完整类代码，不是论文文字中所说的“只输入 focal method”。这会带来实现泄漏：LLM 可能直接从方法体学习当前行为，而不是从规格推断正确行为。

### 4.5 Python `repr` 被当作 JSON 传入 Prompt

`generate_case_then_code()` 使用：

```python
prompt.replace("<cases_json>", str(formatted_cases))
```

`FormattedTestcase.__str__()` 返回 Python 列表/字典的 `repr`，不是 `json.dumps()`。当出现 `None`、`True`、`False` 或复杂对象时，传给 Prompt 的内容不是合法 JSON。

这既影响可复现性，也会影响证据结构的稳定传递。

### 4.6 执行反馈修复会向当前实现漂移

`check_test_class()` 在测试失败时调用 LLM 修复，并根据 `passrates` 选择最高通过率版本。论文也明确将失败断言反馈给模型修复。

这会产生典型的回归 Oracle 漂移：

- 断言与当前实现冲突时，修复可能直接改断言值；
- 测试通过率上升，但 Oracle 可能失去发现缺陷的能力；
- 证据链在修复后没有保留或重新验证。

这不是说修复机制一定错误，而是说“修复后的通过率”不能替代 Oracle 正确性。

### 4.7 现有评价指标不能证明 Expected Result 正确

KTester 的评价包括编译率、执行通过率、覆盖率和人工可读性评分。执行通过率只说明断言与当前程序执行结果一致，不能说明业务预期正确。

如果没有独立 Gold Set、变异测试或故障版本测试，就不能把 EPR 提升解释为 Oracle 正确率提升。

### 4.8 本地基线已偏离上游

本地代码增加了生成数量预算和模型调用参数。它适合作为内部基线，但不应直接称为“论文原版 KTester”。论文初始表述中的 110 个任务与本地 `dataset_info.json` 的 111 个 focal methods 也需要在实验记录中明确版本和差异。

### 4.9 密钥管理不可复现

`settings.py` 含明文凭据。正式复现实验应使用 `settings.py.template`、环境变量和冻结配置哈希，不应提交 API Key。

## 5. 证据类型与可主张范围

不应给所有来源设置一个简单数值“可信度总分”。更合理的是同时记录 `authority_class` 和 `source_type`。

| source_type | authority_class | 可以支持的主张 | 不能直接支持的主张 |
|---|---|---|---|
| business_requirement | normative | 业务预期行为 | 方法级异常细节，除非文档明确 |
| external_standard | normative | 标准规定的行为 | 项目内部实现细节 |
| api_contract | normative | 接口返回类型、异常、前后条件 | 未写入契约的业务策略 |
| javadoc / developer_comment | documentary | 开发者声明的意图、参数和返回值 | 一定是最新业务真相 |
| developer_test | reference | 已有回归预期、使用示例 | 一定正确或完整 |
| issue_report / accepted_bug | contextual | 已确认缺陷和期望修复方向 | 所有边界条件 |
| implementation | descriptive | 当前实现行为、回归兼容性 | 业务正确性 |
| generated_explanation | model_claim | 模型解释线索 | 任何“已验证”结论 |

关键规则：

- 实现证据可以生成 `regression_supported` 状态，不得生成 `normatively_verified`；
- LLM 自然语言解释不能成为 `oracle_evidence`；
- Javadoc 和旧测试可以作为参考证据，但必须保留来源位置和快照；
- 证据冲突不能自动由 LLM 裁决，应进入 `conflict` 或人工审查；
- 证据不足时允许生成“观察性测试”或拒绝确定性断言，而不是强行补齐 Expected Result。

## 6. 建议的结构化中间表示

建议新增 `oracle-evidence/1.0`。它不直接替换原 `expected` 字符串，而是通过适配器兼容原 KTester 的 Java 生成链路。

### 6.1 合成示例

下面的数据仅用于展示字段，不代表 KTester 数据集中真实存在该业务规则。

```json
{
  "schema_version": "oracle-evidence/1.0",
  "scenario_id": "S_IO_7c4d... ",
  "perspective": "IO",
  "description": "测试一个带明确规格的数值转换行为",
  "input": [
    {
      "parameter": "price",
      "type": "int",
      "value": 100,
      "value_repr": "100"
    }
  ],
  "preconditions": [],
  "expected": {
    "kind": "return_value",
    "type": "int",
    "comparator": "equals",
    "value": 85,
    "value_repr": "85",
    "message_contains": null
  },
  "oracle_evidence": [
    {
      "evidence_id": "E001",
      "source_type": "business_requirement",
      "authority_class": "normative",
      "source_file": "requirements/pricing.md",
      "location": {
        "start_line": 12,
        "end_line": 12
      },
      "quote": "黄金会员享受八五折优惠",
      "span_sha256": "<sha256>",
      "file_sha256": "<sha256>",
      "source_revision": "<snapshot-id>",
      "supports": "expected_behavior"
    }
  ],
  "derivation": {
    "kind": "arithmetic",
    "rule_id": "price_times_rate",
    "operands": {
      "price": 100,
      "rate": 0.85
    },
    "expression": "price * rate",
    "result": 85,
    "assumptions": [
      "金额使用整数表示且结果按规则取整"
    ],
    "evidence_ids": ["E001"]
  },
  "validation": {
    "status": "verified",
    "checks": [
      {"check": "schema", "passed": true},
      {"check": "source_exists", "passed": true},
      {"check": "span_hash", "passed": true},
      {"check": "quote_exact", "passed": true},
      {"check": "scope_relevance", "passed": true},
      {"check": "derivation_recomputed", "passed": true},
      {"check": "type_compatible", "passed": true},
      {"check": "conflict_check", "passed": true}
    ],
    "conflicts": [],
    "review_required": false
  },
  "generation": {
    "model": "deepseek-flash",
    "prompt_version": "oracle-evidence-v1",
    "run_id": "run-001"
  },
  "legacy_expected": "85"
}
```

`model_confidence` 可以保留为模型元数据，但不能参与 `validation.status` 判定，也不能作为正确性证明。

### 6.2 字段定义

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `schema_version` | string | 是 | 固定版本号 |
| `scenario_id` | string | 是 | 由目标方法、视角和规范化输入计算的稳定 ID |
| `perspective` | enum | 是 | `CONDITION`、`IO`、`EXCEPTION` |
| `description` | string | 是 | 场景意图，不作为证据 |
| `input` | array | 是 | 空场景使用 `[]` |
| `preconditions` | array | 是 | 对象状态、mock、文件等前置条件 |
| `expected` | object | 是 | 结构化 Oracle |
| `oracle_evidence` | array | 是，可为空 | 只允许真实检索结果 |
| `derivation` | object/null | 是，可为 null | 从证据到 Expected Result 的推导 |
| `validation` | object | 是 | 程序校验结果 |
| `generation` | object | 是 | 模型、Prompt 和运行记录 |
| `legacy_expected` | string/null | 否 | 兼容旧 gencode 模板 |

`expected.kind` 建议支持：

- `return_value`；
- `exception`；
- `state_predicate`；
- `side_effect`；
- `no_exception`；
- `unspecified`。

`expected.comparator` 建议支持：

- `equals`；
- `same_elements`；
- `contains`；
- `matches`；
- `throws`；
- `custom`。

`oracle_evidence[].supports` 建议支持：

- `expected_behavior`；
- `boundary_condition`；
- `exception_contract`；
- `type_contract`；
- `setup_constraint`；
- `regression_behavior`。

### 6.3 验证状态

| 状态 | 含义 | 是否允许确定性断言 |
|---|---|---:|
| `normatively_verified` | 证据存在、位置有效、引用精确、相关、推导可重算、无冲突，且来源具有规范权威 | 是 |
| `regression_supported` | 依据旧测试或实现行为，当前回归行为一致，但没有规范证据 | 是，但必须标注为回归 Oracle |
| `partially_verified` | 引用有效，但推导或相关性只部分成立 | 默认否，人工确认后可生成 |
| `conflict` | 不同有效证据支持不同 Expected Result | 否 |
| `insufficient_evidence` | 没有足够证据 | 否，或仅生成观察性测试 |
| `rejected` | 证据伪造、位置失效、引用不一致、推导错误或类型不兼容 | 否 |

状态不能简单由模型生成，必须由验证器写入。

### 6.4 兼容策略

原 KTester 流程只认识字符串 `expected`。建议使用一个显式适配器：

```text
OracleScenarioV2
  -> LegacyCaseAdapter
  -> legacy expected + description
  -> gencode_from_case.j2
```

这样：

- 原始 A 组仍走旧数据；
- B/C 可以使用新结构；
- gencode 不需要一次性重写；
- 后续可逐步让 gencode 直接消费结构化 Oracle。

## 7. 证据检索与验证模块

### 7.1 推荐插入位置

最合适的插入点是 `generate_test_case_prompts()` 之后、`generate_case_then_code()` 之前/之中，但建议拆成两个逻辑子阶段：

1. 场景输入设计：保留 Condition/IO/Exception 三类 Prompt；
2. Oracle 生成：基于场景输入和真实证据包生成 Expected Result。

MVP 可以先不增加 LLM 调用，而是在原 4case Prompt 中加入证据包；研究实验应使用拆分后的 Oracle-only 设置，以区分“生成了更好的输入”和“生成了更正确的 Oracle”。

### 7.2 新模块边界

建议新增以下模块，而不是把逻辑继续堆进 `generate_code.py`：

```text
code/evidence/
  models.py              # 数据结构与枚举
  index_builder.py       # 构建证据索引
  retriever.py           # 为目标方法检索证据
  packet_builder.py      # 生成不可伪造的证据包
  validator.py           # 独立证据和推导验证
  conflict.py            # 冲突聚合
  policy.py              # 断言/降级/放弃策略
  adapters.py            # 与旧 cases.json、gencode 兼容
```

### 7.3 证据索引

MVP 至少支持三类真实证据：

1. 方法或类 Javadoc；
2. 能定位到 focal method 的旧测试代码；
3. focal method 的实现方法体及相关分支。

后续再增加：

4. README、Markdown、AsciiDoc、API 文档；
5. issue、bug report、修复提交说明；
6. 人工维护的业务需求。

索引记录必须包括：

- 项目快照 ID；
- 相对路径；
- 1-based 起止行；
- 精确 quote；
- 文件 SHA-256；
- span SHA-256；
- enclosing symbol；
- source type；
- authority class；
- 抽取器和索引版本。

文件路径必须规范化，并拒绝绝对路径、`..` 越界和项目目录之外的文件。

### 7.4 独立验证算法

验证器不调用 LLM 作为最终裁判。建议顺序：

```text
1. 解析 schema，拒绝缺失必填字段和未知 expected.kind
2. 校验 evidence_id 是否来自本次检索候选包
3. 规范化 source_file，拒绝越界路径
4. 重读文件，验证文件 hash 和 source_revision
5. 验证行号范围，重新截取 span
6. 比较 quote 与原始 span，要求逐字符一致
7. 验证 span 所属 symbol、标题或上下文与 focal method 相关
8. 检查是否存在定义型、异常型或数值型证据冲突
9. 根据 derivation.kind 执行受限解释器
10. 比较 recomputed result 与 expected.value / expected.value_repr
11. 检查 Expected Result 的类型和 comparator 是否兼容
12. 写入最终状态和失败原因
```

“文件存在”只说明证据可定位，不等于证据相关；“引用存在”也不等于 Expected Result 可推导。

### 7.5 推导语言

不要对任意自然语言规则承诺自动证明。MVP 只验证可执行的受限推导类型：

- `direct_contract`：证据直接给出返回类型、异常类型或固定值；
- `arithmetic`：受控四则运算、类型和舍入规则；
- `branch_predicate`：输入满足某分支条件后的预期；
- `exception_contract`：明确的前置条件和异常约定；
- `collection_mapping`：长度、包含关系、元素映射等可计算关系；
- `state_assignment`：对象字段应被赋为何值；
- `custom_checked`：无法自动重算，只能进入人工审查。

无法形式化的需求应标记为 `partially_verified` 或 `review_required`，不能伪装为已经自动证明。

### 7.6 冲突处理

冲突至少分为：

- 两个规范证据给出不同 Expected Result；
- 规范证据和实现行为不一致；
- 旧测试与规范不一致；
- 同一证据的多个场景解释矛盾；
- 推导规则与 Expected Result 数值不一致。

建议策略：

- 规范证据之间的冲突：`conflict`，拒绝确定性断言；
- 规范与实现冲突：保留为“实现偏差”，不得用实现覆盖规范；
- Javadoc 与旧测试冲突：降低状态，要求人工审查；
- 只有实现证据：标记 `regression_supported`，不标记业务正确。

### 7.7 失败后的处理

验证失败时按配置执行：

- `repair_from_evidence`：只允许基于同一证据重新推导，最多一次；
- `downgrade`：改为较弱但可验证的断言，例如只断言返回类型；
- `abstain`：不生成确定性断言；
- `human_review`：保留场景和失败原因，进入审查队列。

禁止根据被测程序当前输出直接改写已验证的 Expected Result。

## 8. 文献核验与创新性分析

### 8.1 核心文献

以下状态按 2026-11-29 可核验到的 DOI、期刊信息或 arXiv 页面记录。无正式 DOI/会议信息的论文明确标为预印本。

| 工作 | 作者与年份 | 发表状态 | 与本研究的关系 |
|---|---|---|---|
| The Oracle Problem in Software Testing: A Survey | Earl T. Barr, Mark Harman, Phil McMinn, Muzammil Shahbaz, Shin Yoo, 2015 | IEEE TSE，DOI 10.1109/TSE.2014.2372785 | Oracle 问题的经典分类基础 |
| TOGA: A Neural Method for Test Oracle Generation | Elizabeth Dinella, Gabriel Ryan, Todd Mytkowicz, Shuvendu K. Lahiri, 2022 | ICSE 2022，DOI 10.1145/3510003.3510141 | 神经 Oracle 生成的重要前作 |
| TOGLL: Correct and Strong Test Oracle Generation with LLMs | Soneya Binta Hossain, Matthew Dwyer, 2025 | ICSE 2025，DOI 10.1109/ICSE55347.2025.00098 | 大规模 LLM Oracle 生成、正确性和故障发现 |
| Doc2OracLL: Investigating the Impact of Documentation on LLM-based Test Oracle Generation | Soneya Binta Hossain, Raygan Taylor, Matthew Dwyer, 2024/2025 | arXiv 预印本，`arXiv:2412.09360` | 已证明 Javadoc 显著提升 Oracle 正确率和故障发现，直接压缩“加入 Javadoc”创新空间 |
| Understanding LLM-Driven Test Oracle Generation | Adam Bodicoat, Gunel Jahangirova, Valerio Terragni, 2025 | AIware 2025，`arXiv:2601.05542` | 研究 Prompt 策略和上下文层级对 Oracle 的影响 |
| From Business Requirements to Test Assertions: Evaluating LLM-Generated Oracles on Real Bugs | Tiancheng Ma, Nasir U. Eisty, 2026 | arXiv 预印本，`arXiv:2607.10277` | 已有“仅凭业务需求生成断言 + REQ Gold Oracle”的直接工作 |
| DeCon: Detecting Incorrect Assertions via Postconditions Generated by a Large Language Model | Hao Yu 等, 2025 | arXiv 预印本，`arXiv:2501.02901` | 用后置条件检测错误断言，说明独立断言校验已有基础 |
| Escaping the Self-Repair Trap: Improving Test Oracle Generation via Dual-Context Awareness | Kefan Li, Hongyue Yu, Yuan Yuan, 2026 | ASE 2026，DOI 10.1145/3832783.3834421 | 明确指出执行反馈修复会降低故障发现能力，与 KTester 修复风险高度相关 |
| Hallucination to Consensus: Multi-Agent LLMs for End-to-End JUnit Test Generation | Qinghua Xu, Guancheng Wang, Lionel Briand, Kui Liu, 2026 | ACM TOSEM，DOI 10.1145/3803418 | 多 Agent 共识、正确/故障源码上的 Oracle 正确性、变异分数 |
| LLM-Based Test Oracles: Source-of-Authority Taxonomy, A Systematic Literature Review | Ali Hassaan Mughal, Muhammad Bilal, 2026 | IEEE Access，DOI 10.1109/ACCESS.2026.3729738 | 直接建立 Oracle 权威来源分类，并指出评价常重“像黄金 Oracle”而非故障检测 |
| Industrial Practice of LLM-Based Test Case Carving and Assertion Generation | Haozhen You, Zhen Dong, Jingjing Wang, Qiang Li, Xin Peng, 2026 | Proc. ACM Software Engineering，DOI 10.1145/3832099 | 业务意图与流量为证据，确定性校验断言路径，说明“确定性 guardrail”本身已有工业证据 |
| Correct Tests Are Not Enough: Measuring and Training Oracle Conversion in Specification-Based Test Generation | Yunhao Liang 等, 2026 | arXiv 预印本，`arXiv:2609.05879` | 强调正确输入与正确 Expected Output 可能不同步，提出 oracle conversion 测量 |
| Knowledge Matters: Injecting Project and Testing Knowledge into LLM-based Unit Test Generation | Anji Li, Mingwei Liu, Zhenxi Chen, Zheng Pei, Zike Li, Dekun Dai, Yanlin Wang, Zibin Zheng, 2026 | ICSE 2026，DOI 10.1145/3744916.3787769 | 本研究基础框架 |

可访问链接：

- KTester: https://doi.org/10.1145/3744916.3787769
- TOGA: https://doi.org/10.1145/3510003.3510141
- TOGLL: https://doi.org/10.1109/ICSE55347.2025.00098
- Doc2OracLL: https://arxiv.org/abs/2412.09360
- Understanding LLM-Driven Oracle Generation: https://arxiv.org/abs/2601.05542
- Business requirements to assertions: https://arxiv.org/abs/2607.10277
- DeCon: https://arxiv.org/abs/2501.02901
- DCAware: https://doi.org/10.1145/3832783.3834421
- CANDOR: https://doi.org/10.1145/3803418
- Source-of-Authority SLR: https://doi.org/10.1109/ACCESS.2026.3729738
- NL2Test: https://doi.org/10.1145/3832099
- Oracle conversion: https://arxiv.org/abs/2609.05879

### 8.2 已有工作已经回答了什么

1. “文档能否帮助 Oracle 生成”已经由 Doc2OracLL 系统研究。Javadoc 的描述和 `@return` 是关键部分。
2. “业务需求能否直接生成断言”已经由 2026 年的 requirement-to-oracle 预印本进行小规模实证研究。
3. “执行反馈是否一定改善 Oracle”已有明确反例。DCAware 将目标错位称为 Self-Repair Trap。
4. “多模型共识能否提升 Oracle”已由 CANDOR 覆盖。
5. “用独立机制检查断言”已有 DeCon 等后置条件方法。
6. “Oracle 权威来源分类”已由 2026 IEEE Access 系统综述建立。
7. “确定性校验断言路径”已经在 NL2Test 工业场景中实现。

### 8.3 仍未被这些工作完整覆盖的部分

当前最值得验证的空白是：

1. 每个测试场景的 Expected Result 是否具有逐字段、逐断言的机器可复核来源；
2. 证据位置和 quote 是否在生成后被程序重新校验；
3. 推导记录是否能被独立重算，而不是自然语言解释；
4. 证据不足、冲突、实现偏差是否有明确状态和拒绝策略；
5. 证据链能否跨 Condition、IO、Exception 三类场景保持一致；
6. 证据链能否经过 Java 测试生成和修复阶段而不被破坏；
7. 开发者在看到证据链后，审查时间和错误定位是否真正改善。

### 8.4 创新性判断

红色风险，不能作为主要创新：

- 在 Prompt 中增加 Javadoc；
- 用业务需求生成断言；
- 加入 evidence_id/quote 字段；
- 让另一个 LLM 检查断言；
- 使用执行结果或变异分数作为唯一正确性证明；
- 声称“实现代码可以验证业务需求”。

黄色区域，需要实验证明：

- 按来源权威区分的证据策略；
- 受限推导 DSL；
- 证据不足时拒绝确定性断言；
- 冲突检测和实现偏差报告。

可能的绿色区域：

- 面向 KTester 场景 IR 的“证据携带 Oracle”统一表示；
- 生成后独立重读源文件并验证 span、quote、hash、相关性、推导；
- 将验证状态和证据链作为 Java 生成与修复阶段的不可变契约；
- 同时测量 Oracle 正确率、证据有效性、Oracle conversion、变异分数和人工审查效率；
- 发布带证据标注的 benchmark 与失败案例集。

综合判断：这不是一个天然很强的“新算法”方向，更像可审计 Oracle 的表示、验证与实证研究。若只实现 Prompt 字段或简单检索，创新性不足；若能把“可机器复核的证据链”做成独立方法并证明审查收益，仍有研究价值。

建议备选英文题目：

> Proof-Carrying Test Oracles: Machine-Revalidable Evidence Chains for LLM-Based Unit Test Generation

中文可对应：

> 可证明测试预言：面向 LLM 单元测试生成的机器可复核证据链

## 9. 实验设计

### 9.1 实验组

| 组别 | 证据检索 | 证据约束生成 | 独立验证 | 修复策略 |
|---|---:|---:|---:|---|
| A: KTester matched | 否 | 否 | 否 | 原始执行反馈修复 |
| B: evidence-linked | 是 | 是，模型选择真实 evidence_id | 否 | 原始修复，但保留证据日志 |
| C: evidence-validated | 是 | 是 | 是 | 禁止 SUT 改写已验证 Oracle |

为避免 B 组证据天然全真，B 组只验证“ID 来自候选包”，不验证 quote/推导/冲突；C 组再增加完整机械验证和语义支撑检查。

### 9.2 两个互补实验

实验 I：Oracle-only 控制实验

- 冻结 A 组生成的测试前缀和输入；
- 只让 A/B/C 生成 Expected Result 和断言；
- 评价 Oracle 正确性、推导、故障发现和证据质量；
- 主要用于回答 Oracle 生成是否因证据和验证而改善。

实验 II：端到端实验

- 允许 B/C 共同影响场景输入；
- 评价编译、执行、覆盖、变异、Token、调用次数和人工审查；
- 主要用于回答整条 KTester 链路是否值得接入。

如果只做端到端实验，无法区分：

- 输入选择更好；
- Expected Result 更正确；
- 覆盖更高；
- 修复策略改变了失败分布。

### 9.3 数据与 Gold Set

当前数据实际统计：

| 项目 | Focal methods | 方法 Javadoc | 按常见路径关联到旧测试的方法 | `test-original` Java 文件 |
|---|---:|---:|---:|---:|
| batch-processing-gateway | 6 | 0 | 5 | 22 |
| commons-cli | 2 | 2 | 2 | 33 |
| commons-codec | 18 | 18 | 18 | 75 |
| commons-collections | 14 | 13 | 10 | 270 |
| commons-csv | 6 | 4 | 6 | 36 |
| datafaker | 6 | 3 | 5 | 277 |
| gson | 20 | 13 | 0 | 0 |
| jdom2 | 21 | 17 | 0 | 1 |
| ruler | 16 | 2 | 0 | 33 |
| windward | 2 | 0 | 1 | 4 |
| 合计 | 111 | 72 | 47 | 751 |

“旧测试文件数量”不是精确到方法的测试数量，只是可用性初筛。旧测试也可能过时或编码错误，不能自动成为 Gold Set。

建议 Gold Set 构建：

1. 按证据充分度分层：高、部分、无证据；
2. 首选方法级 Javadoc、API 契约、issue/bug report、已审核开发者测试；
3. 两个标注者独立给出输入、正确 Expected Result、证据位置和判定理由；
4. 分歧由第三人裁决；
5. 无法确定的场景标记为 `undetermined`，不能强行赋值；
6. 记录标注一致性，例如 Cohen's kappa；
7. Gold Set 在生成前冻结并版本化；
8. 不使用被测程序当前输出作为正确答案；
9. 对存在真实 bug 的方法，同时保存 buggy/fixed 版本。

没有业务需求的项目，不应在论文中把 Javadoc 自动称为 business requirement。可称为 documented contract evidence。

### 9.4 指标定义

设 `i` 为可控场景，`G_i` 为 Gold Oracle，`O_i` 为生成 Oracle，`D_i` 表示 Gold 是否已确定。

| 指标 | 定义 |
|---|---|
| Oracle Accuracy, determined | `sum(I(equiv(O_i, G_i)) for D_i) / sum(D_i)` |
| Oracle Accuracy, all generated | `sum(I(equiv(O_i, G_i)) for all i) / all_i` |
| Oracle Decision Coverage | `sum(D_i and O_i not abstained) / sum(D_i)` |
| Assertion Correctness | 非空、非恒真原子断言中，语义与 G 一致的断言数 / 全部原子断言数 |
| Requirement Consistency | 与指定规范证据一致且无冲突的 Oracle 数 / 已判定 Oracle 数 |
| Evidence Validity | 文件、范围、quote、hash、来源类型均通过机械检查的引用数 / 全部引用数 |
| Evidence Precision | 经人工确认确实支持当前 Oracle 的引用数 / 全部引用数 |
| Traceability Coverage | 至少有一条有效且相关证据和可重算推导的确定性 Oracle 数 / 全部确定性 Oracle 数 |
| Derivation Validity | 独立重算成功且结果与 expected 一致的推导数 / 全部可执行推导数 |
| Oracle Conversion | 发现了 Gold 故障输入的 Oracle 中，Expected Result 也正确的比例 |
| Mutation Score | `killed / (killed + survived)`，排除经确认的等价变异体 |
| Branch Coverage | JaCoCo 统计的 focal method 已覆盖分支 / 可覆盖分支 |
| Compilation Rate | 编译通过的测试类 / 全部测试类 |
| Execution Pass Rate | 执行无错误的测试方法或测试类 / 已生成测试；需同时报告断言存在率和 abstention 率 |
| Verified Assertion Rate | 带 `normatively_verified` 或明确 `regression_supported` 状态的断言数 / 全部断言数 |
| Human Review Time | 从呈现 Oracle 到审查者给出接受/拒绝决定的中位秒数 |
| Error Localization Time | 从呈现错误测试到定位错误 Expected Result/证据/推导的中位秒数 |
| Incorrect Oracle Detection Rate | 审查者正确标记错误 Oracle 数 / 全部错误 Oracle 数 |
| False Rejection Rate | 审查者错误拒绝正确 Oracle 数 / 全部正确 Oracle 数 |

必须分别报告：

- 可确定的 Gold 场景；
- `undetermined` 场景；
- 模型主动 abstain 的场景；
- 证据无效而拒绝断言的场景。

否则，通过丢弃困难场景可以人为提高 Accuracy。

### 9.5 公平性控制

- 所有组使用相同项目快照、目标方法和模型；
- 使用相同 temperature、max tokens、并发和重试策略；
- 每组至少 5 次重复，或使用固定随机种子（若 API 支持）；
- 同时报告固定总 Token 预算和固定输出场景预算；
- B/C 的额外检索与验证开销单独记录；
- 编译、执行、JaCoCo、PITest 或等价变异测试环境一致；
- A 组不得直接复用 B/C 的 Oracle；
- B/C 的 Prompt 模板版本和模型调用次数必须归档；
- 所有失败、超时、格式错误和 abstain 结果计入统计，不得静默删除。

### 9.6 人工审查实验

建议采用两条件、受试者内、交叉设计：

- 条件 R0：测试代码 + Expected Result；
- 条件 R1：测试代码 + Expected Result + 证据 + 推导 + 验证状态。

任务：

1. 判断 Oracle 是否正确；
2. 若错误，定位错误位置；
3. 给出接受/拒绝决定；
4. 评估证据是否足以支持断言；
5. 填写简短认知负荷或信心评分。

控制：

- 随机化条件顺序；
- 使用 Latin square 平衡任务与条件顺序；
- 预先匹配任务难度；
- 记录开发者经验分层；
- 隐藏 Gold 标签；
- 统一时间记录和超时；
- 至少双人复核错误分类；
- 先做小规模 pilot 估计方差，再计算样本量。

不建议预设“证据链一定减少时间”。可能出现证据阅读成本大于收益，或者审查者更慢但错误率更低。论文应同时报告时间和准确性。

### 9.7 统计方法

- Oracle 正确性：按目标方法聚合后使用混合效应 logistic 回归；
- Token、覆盖、变异分数和时间：使用混合效应模型或稳健回归；
- 条件比较：paired bootstrap、Wilcoxon signed-rank 或配对 t 检验，并报告效应量；
- 多重比较：Holm 或 Benjamini-Hochberg;
- 随机效应：project、focal method、repetition、reviewer、case；
- 报告置信区间，不只报告 p 值；
- 预注册主要终点和排除标准；
- 所有模型调用失败和格式失败保留为失败样本。

## 10. 最小可行实现路线

这一节是待确认方案，本轮没有实施。

### 阶段 0：冻结基线

- 记录上游 commit、配置、模型、Prompt hash、dataset hash；
- 保存 A_matched 的原始输出；
- 禁止 B/C 复用 A 的模型输出作为隐藏输入。

退出标准：可从相同输入重跑 A，且有完整 usage/time/日志。

### 阶段 1：Oracle Evidence Schema

- 新增 `code/evidence/models.py`；
- 定义 `EvidenceRecord`、`OracleScenario`、`DerivationRecord`、`ValidationResult`；
- 实现旧 `expected` 与 `legacy_expected` 适配；
- 新增 JSON Schema 和校验测试。

退出标准：

- 旧 `cases.json` 可无损读入；
- 新旧格式可双向导出；
- 非法字段、路径越界和未知状态被拒绝。

### 阶段 2：真实证据索引

- 先支持方法/类 Javadoc；
- 再支持旧测试和实现方法体；
- 从真实源码读取 1-based span；
- 生成 SHA-256 和 source revision；
- 构建证据候选包。

退出标准：

- 所有证据 quote 可从源文件逐字符恢复；
- 变更源文件后旧证据 hash 失败；
- 不产生不存在或越界的文件路径。

### 阶段 3：B 组证据关联生成

- 在三个 4case Prompt 中加入候选证据包；
- 禁止模型编写新的 source_file/line；
- 模型只能选择 evidence_id 并给结构化 expected/derivation；
- 修改合并逻辑，保留输入相同但 Expected Result 不同的冲突。

退出标准：

- Condition/IO/Exception 均可输出新结构；
- 冲突案例不会被静默删除；
- Prompt 中传递合法 JSON，而非 Python repr。

### 阶段 4：C 组独立验证

- 新增 file/span/quote/hash 验证；
- 新增来源类型、scope relevance、derivation evaluator；
- 新增证据冲突；
- 新增 abstain/downgrade 策略；
- 生成验证报告。

退出标准：

- 伪造路径、错行号、错 quote、错推导和冲突证据均有单元测试；
- 验证失败不产生 `normatively_verified`；
- 验证器不依赖同一 LLM 自评。

### 阶段 5：接入 Java 生成与修复

- 修改 `gencode_from_case.j2`，要求逐场景使用验证后的 Oracle；
- 修复 `str(formatted_cases)` 为稳定 JSON 序列化；
- 在 `post_process.py` 中保护已验证断言；
- 只允许基于证据修复，或明确记录 SUT 驱动的断言变更。

退出标准：

- 证据链可从 `cases.json` 追踪到 Java 断言；
- 编译/执行修复不会无声改掉 verified Oracle；
- 被拒绝的 Oracle 不会进入 Java 测试代码。

### 阶段 6：小规模实验

- 选择 20 到 30 个证据充足方法做 pilot；
- 再选 10 到 20 个无证据或冲突方法验证 abstention；
- 先做 Oracle-only 对照；
- pilot 通过后再跑全量 111 方法和人工审查。

## 11. 具体改造映射

| 文件/函数 | 建议改造 | 原因 |
|---|---|---|
| `code/procedure/generate_prompt.py::generate_test_case_prompts` | 加入 EvidencePacket、scope 和 prompt version | 当前没有真实证据候选包 |
| `code/procedure/generate_code.py::FormattedTestcase` | 按稳定 JSON 序列化，比较完整场景，保留冲突 | 避免输入相同但 Oracle 不同被丢弃 |
| `code/procedure/generate_code.py::generate_case_then_code` | 写出 `cases_evidence.json`，经 Gate 后进入 gencode | 保留结构化证据 |
| `code/templates/condition4case_cov.j2` | 增加 evidence_id、结构化 expected、derivation 输出约束 | Condition 类场景证据化 |
| `code/templates/io4case_guide.j2` | 同上，强化输入、边界和返回契约 | IO 类场景证据化 |
| `code/templates/exception4case_check.j2` | 增加异常契约和前置条件证据 | Exception 类场景证据化 |
| `code/templates/gencode_from_case.j2` | 按场景 ID 保留 Oracle，不得自行改写 | 防止生成阶段再推断 |
| `code/procedure/post_process.py::check_test_class` | 增加 verified assertion 保护策略 | 防止执行反馈产生 Oracle 漂移 |
| `code/tools/code_search.py` | 抽出可复用的上下文证据接口 | 当前只是 Prompt 字符串 |
| Java 提取器 | 增加 Javadoc span、文件 hash、source revision | 支撑精确引用和失效检测 |
| `code/settings.py` | 增加 EvidenceMode、验证策略、从环境变量读取密钥 | A/B/C 可切换且安全 |
| `code/tests/` | 增加 schema、span、hash、路径、冲突、推导、兼容测试 | 保证新增模块独立可验证 |

建议配置：

```python
class EvidenceSettings:
    MODE = "OFF"              # OFF / LINK / VERIFY
    REQUIRE_NORMATIVE_EVIDENCE = True
    ALLOW_REGRESSION_EVIDENCE = True
    ALLOW_ABSTAIN = True
    LOCK_VERIFIED_ORACLES_IN_REPAIR = True
    MAX_EVIDENCE_ITEMS = 12
```

不应把这个配置和原始 KTester 设置硬绑定，应通过显式实验配置选择 A/B/C。

## 12. 当前不建议走的路线

1. 不要直接把业务需求示例写进 Prompt 后就宣告“证据驱动”；
2. 不要让 LLM 自行填写文件路径、行号和 quote 后再让同一个 LLM 检查；
3. 不要把实现行为当作规范 Gold；
4. 不要只报告 test pass rate、coverage 或 compile rate；
5. 不要在无独立 Gold Set 的情况下报告 Oracle Accuracy；
6. 不要为了提升指标删除困难场景、冲突场景或 abstain 结果；
7. 不要一次性重构整个 KTester；
8. 不要忽略执行修复对断言的破坏；
9. 不要把 Javadoc 描述自动等同于业务需求；
10. 不要让证据字段只在 `cases.json` 中存在，却在 Java 代码中消失。

## 13. 待确认事项

进入实现前，需要确认以下研究选择：

1. 主研究证据源是否接受“Javadoc/API 契约 + 开发者测试 + 实现证据”为主，另建小规模业务需求 benchmark；
2. 是否采用“输入场景设计”和“Oracle 生成”拆分的研究实验模式，即使 MVP 仍保留一次 Prompt 调用；
3. 是否接受 C 组在证据不足时 abstain，从而可能降低测试数量和 pass rate；
4. 是否将“修复阶段不得改写 verified Oracle”作为 C 组处理的一部分；
5. Gold Set 的人工标注规模和标注者可用性；
6. 之后是否允许开始阶段 1 的数据结构和测试实现。

## 14. 本阶段验证记录

| 项目 | 结果 |
|---|---|
| 原项目 Python 单元测试 | 8/8 通过 |
| Python 编译检查 | 通过 |
| Java 17 可用性 | 通过 |
| Maven 3.9.16 可用性 | 通过 |
| 上游 KTester 对照 | 已完成 |
| 论文正文阅读 | 已完成 |
| 核心文献元数据核验 | 已完成 |
| 代码修改 | 无 |
| 新 LLM 调用 | 无 |

