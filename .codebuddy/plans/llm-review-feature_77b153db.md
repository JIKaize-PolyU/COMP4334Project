---
name: llm-review-feature
overview: 将 BERT 预留层替换为基于 OpenCode Go 的 LLM 人工评测：扩展悬浮卡片加 "Ask LLM" 按钮（手动触发），本地 FastAPI 服务新增 /api/v1/llm-review 端点（持有 key、构造 prompt、调用 LLM、解析二元判定+≤3行解释），后台 Dashboard 增加 LLM 状态与测试面板；key 经 .env 注入且 gitignore，全英文产物，配套测试与文档更新。
design:
  architecture:
    framework: html
  styleKeywords:
    - 沿用既有浅色后台与深色卡片体系
    - 操作型按钮与判定徽章
  fontSystem:
    fontFamily: Arial, sans-serif
    heading:
      size: 24px
      weight: 600
    subheading:
      size: 16px
      weight: 500
    body:
      size: 14px
      weight: 400
  colorSystem:
    primary:
      - "#2563EB"
      - "#3B82F6"
    background:
      - "#F1F5F9"
      - "#FFFFFF"
      - "#1E293B"
    text:
      - "#0F172A"
      - "#64748B"
      - "#F1F5F9"
    functional:
      - "#DC2626"
      - "#B45309"
      - "#15803D"
todos:
  - id: core-review-module
    content: 核心改造：config/models 去 BERT 加 LLM 字段，新建 review 模块（client/prompts/service），管线移除 ClassifierStage
    status: completed
  - id: service-review-api
    content: 服务端：新增 /api/v1/llm-review 端点，health 换 llm_configured，Dashboard 加 LLM 面板
    status: completed
    dependencies:
      - core-review-module
  - id: extension-llm-button
    content: 扩展：卡片 pointer-events 改造 + Ask LLM 按钮与判定渲染，service worker 转发
    status: completed
    dependencies:
      - service-review-api
  - id: tests-review
    content: 测试：review prompts/service 单测 + API 集成用例（mock），更新既有 bert 断言，全量回归
    status: completed
    dependencies:
      - core-review-module
      - service-review-api
  - id: docs-demo-sync
    content: 文档与 demo 同步：ARCHITECTURE/DEPLOYMENT/README/CHANGELOG、demo 站文案、.env 写入与一次真实连通性验证、提交
    status: completed
    dependencies:
      - extension-llm-button
      - tests-review
---

## User Requirements

将原先预留的 BERT 分类器层替换为基于 LLM API（OpenCode Go）的人工评测功能：

1. 供应商为 OpenCode Go（OpenAI 兼容端点 `https://opencode.ai/zen/go/v1`），调用方式参考同目录 MEMO 项目（浏览器 UA 绕 Cloudflare WAF、`x-opencode-session` 头、Bearer key、429 退避重试），但不得改动 MEMO 项目；用户提供的 API key 严禁提交进 git（本地 `.env` 注入，仓库只留 `.env.example`）。
2. 扩展悬浮卡片上为每个被高亮的字符串提供 "Ask LLM" 按钮，用户点击后才触发 LLM 判定，绝不自动批量请求。
3. Prompt 包含：完整原始字符串、网页上下文（页面 URL、标题、条目类型）、管线已发现的变种情况（findings/variants、风险等级、伪装目标）；LLM 输出二元判定（危险/安全）+ 不超过 3 行的简短英文解释。
4. 管理后台同步：Dashboard 增加 LLM 状态与手动测试面板；health 端点由 `bert_enabled` 改为 `llm_configured`。
5. LLM 判定仅作为卡片上的"第二意见"展示，不改变既有高亮与风险等级；服务未配置 key 或 LLM 不可用时给出友好降级提示。
6. 遵循开发规范：全英文产物、模块化、pytest 覆盖、文档同步。

## Product Overview

在原六级管线基础上移除 BERT 插件层，新增独立的"手动 LLM 评测"链路：扩展卡片按钮 → service worker → 本地 FastAPI `/api/v1/llm-review` → 重跑管线取证 → 构造 prompt → OpenCode Go → 解析 JSON 判定 → 卡片展示 DANGEROUS/SAFE 徽章与简短解释。LLM 调用由服务端发起，key 不下发到扩展。

## Core Features

- 扩展卡片 "Ask LLM" 按钮：loading → DANGEROUS（红）/ SAFE（绿）+ ≤3 行解释；未配置 key 时显示配置指引
- 服务端 LLM 评测编排：取证重跑 + prompt 构造 + OpenCode Go 客户端（UA/session/重试/fence 剥离）
- 后台 Dashboard LLM 面板：配置状态、模型名、手动测试框
- `.env` 本地密钥管理与 `.env.example` 模板

## Tech Stack Selection

- 沿用现有栈：Python 3.11 + FastAPI + Pydantic v2 + httpx（服务端 LLM 调用）；扩展原生 JS（无构建）；pytest 测试；LLM 调用不打真实 API（mock client）
- 新增依赖：无（httpx/uuid/re 均已在环境内；不使用 tenacity，自实现一次 429 轻量重试即可，避免为单个端点引入新依赖）

## Implementation Approach

**链路设计**：LLM 密钥与调用全部留在服务端。扩展卡片按钮只发消息给 service worker，由它 POST 本地服务 `/api/v1/llm-review`；服务端用同一 `DetectionPipeline` 重跑取证（保证 prompt 里的变种情况与卡片展示一致），`review/prompts.py` 构造 system+user prompt（明确 JSON 输出契约），`review/client.py` 复刻 MEMO 验证过的 OpenCode Go 调用要点，`review/service.py` 编排并解析。

**移除 BERT**：删除 `classifiers/http_bert.py`、`local_bert.py`、`pipeline/stage_classifier.py`；默认管线 stages 变为 L1-L4 + L6（5 个 stage）；`classifiers/base.py` 同步删除（协议已无实现者）。这是用户明确的方向替换。

**性能与可靠性**：LLM 调用仅在手动点击时发生，单次请求 30s 超时 + 429 一次退避；服务端 fail-soft（网络错误/解析失败返回 502/503 友好信息，卡片显示"暂不可用"而非崩溃）。自动管线零 LLM 开销。

**安全**：`.env` 进 `.gitignore`；health/页面只暴露 `llm_configured` 布尔与模型名，永不回显 key；prompt 中页面上下文截断（URL/title ≤200 字符）防注入膨胀。

## Implementation Notes

- 改动落点均已定位：`core/config.py`、`core/models.py`、`pipeline/factory.py`、`service/api/`、`extension/content/highlighter.js`、`extension/background/service_worker.js`、`service/admin/templates/dashboard.html`、`docs/*`
- 现有引用 `bert` 的测试需同步更新（`test_service_api.py` health 断言、pipeline stage 数量相关断言、demo 站 architecture SVG 中 L5 行改为 manual review 说明）
- JS 冒烟验证沿用 /tmp 脚本（不进仓库）
- 真实连通性验证：写入 `.env` 后用 curl 打一次 `/api/v1/llm-review` 实测 OpenCode Go（用户已给 key，属一次性验证）

## Architecture Design

```mermaid
flowchart LR
    CARD[Hover card: Ask LLM button] -->|uhd:llm-review| SW[Service worker]
    SW -->|POST /api/v1/llm-review| API[FastAPI review router]
    API --> RS[review/service.py]
    RS -->|取证重跑| PIPE[DetectionPipeline L1-L4+L6]
    RS --> PR[review/prompts.py]
    RS --> CL[review/client.py]
    CL -->|OpenAI-compatible + UA + session header| GO[OpenCode Go]
    GO --> CL --> RS -->|dangerous + explanation| CARD
```

## Directory Structure

```
COMP4334Project/
├── .env                              # [NEW][GITIGNORED] 本地密钥：UD_LLM_API_KEY 等
├── .env.example                      # [NEW] 模板（不含真 key）
├── .gitignore                        # [MODIFY] 增加 .env
├── src/unicode_detector/
│   ├── core/
│   │   ├── config.py                 # [MODIFY] 删 bert_*，加 llm_* 字段 + env_file=".env"
│   │   └── models.py                 # [MODIFY] 新增 ReviewRequest/ReviewResponse；RULE_LABELS 删 bert_malicious
│   ├── pipeline/
│   │   ├── factory.py                # [MODIFY] stages 移除 ClassifierStage；删 build_classifier
│   │   └── stage_classifier.py       # [DELETE] BERT 层移除
│   ├── classifiers/                  # [DELETE] 整个目录（base/http_bert/local_bert）
│   └── review/                       # [NEW] LLM 评测模块
│       ├── __init__.py
│       ├── client.py                 # OpenCode Go HTTP 客户端（UA、x-opencode-session、429 重试、fence 剥离）
│       ├── prompts.py                # system/user prompt 构造与 JSON 输出契约
│       └── service.py                # 编排：analyze 取证 → prompt → client → 解析 → ReviewResponse
├── service/
│   ├── main.py                       # [MODIFY] 挂载 review router；dashboard 传 llm 状态
│   ├── api/review.py                 # [NEW] POST /api/v1/llm-review；health 中 bert_enabled→llm_configured（改 analyze.py 的 health）
│   └── admin/templates/dashboard.html # [MODIFY] LLM 状态卡片 + 手动测试面板
├── extension/
│   ├── content/highlighter.js        # [MODIFY] 卡片 pointer-events:auto + Ask LLM 按钮 + 判定渲染；mouseout 兼容卡片
│   └── background/service_worker.js  # [MODIFY] 新增 llm-review 消息转发（超时/离线降级）
├── examples/demo_site/
│   ├── index.html                    # [MODIFY] 演示步骤加 Ask LLM 一步
│   └── spoofed.html                  # [MODIFY] 分区说明加一句 LLM 第二意见
├── tests/
│   ├── unit/test_review_prompts.py   # [NEW] prompt 内容契约测试
│   ├── unit/test_review_service.py   # [NEW] mock client：正常解析/坏 JSON/429/无 key
│   └── integration/test_service_api.py # [MODIFY] health 字段更新 + llm-review 端点用例（mock client）
└── docs/
    ├── ARCHITECTURE.md               # [MODIFY] stage 表删 L5，加 manual LLM review 小节
    ├── DEPLOYMENT.md                 # [MODIFY] .env 配置说明
    ├── README.md                     # [MODIFY] pipeline 表更新 + LLM 功能一句话
    └── CHANGELOG.md                  # [MODIFY] 记录本次变更
```

## Key Code Structures

```python
# src/unicode_detector/core/models.py（新增）
class ReviewRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    page_url: str = ""
    page_title: str = ""
    page_kind: str = ""          # link-target | visible-url | username

class ReviewResponse(BaseModel):
    dangerous: bool
    explanation: str             # <= 3 lines, enforced by prompt + truncation guard
    model: str
    configured: bool = True
```

两处 UI 增量均遵循既有设计体系，不引入新风格：

1. **扩展悬浮卡片**（深色安全风保持）：卡片 `pointer-events` 改为 auto，底部加 "Ask LLM" 次级按钮（描边样式，点击后变 loading 态）；返回后按钮位置替换为判定徽章——DANGEROUS 红色描边徽章 / SAFE 绿色描边徽章 + ≤3 行解释文字；key 未配置时显示一行灰色指引。mouseout 隐藏逻辑需容忍指针移入卡片本体。
2. **后台 Dashboard**（浅色主题保持）：状态卡片区中 "BERT layer" 卡替换为 "LLM review" 卡（on/off + 模型名）；Quick test 下方新增 LLM 面板：输入框 + "Ask LLM" 按钮 + 判定结果徽章与解释，复用现有 badge/result-block 样式。

demo 站仅文案微调（演示步骤与分区说明各加一句），无新页面。