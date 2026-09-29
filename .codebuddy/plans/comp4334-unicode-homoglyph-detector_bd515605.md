---
name: comp4334-unicode-homoglyph-detector
overview: COMP 4334 课程项目整体方案：基于 UTS 39 的 Unicode 同形字符钓鱼检测系统——Python 核心检测库 + FastAPI 本地服务（含后台管理页）+ Chrome MV3 轻量扩展 + CLI 评测工具 + 受控数据集与实验（方法对比/攻击强度/消融），conda 管理环境，本地 git 初始化，全英文代码与文档。
design:
  architecture:
    framework: html
  styleKeywords:
    - Security-tool dark theme
    - High-contrast alert colors
    - Minimal utilitarian
    - Readable on projector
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
      - "#3B82F6"
      - "#2563EB"
    background:
      - "#0F172A"
      - "#1E293B"
      - "#FFFFFF"
    text:
      - "#F1F5F9"
      - "#94A3B8"
      - "#000000"
    functional:
      - "#EF4444"
      - "#F59E0B"
      - "#22C55E"
      - "#64748B"
todos:
  - id: init-scaffold
    content: 初始化 git 仓库与项目骨架：conda environment.yml、目录结构、.gitignore、README 框架
    status: completed
  - id: core-detector
    content: 实现 unicode_detector 核心包：normalizer、script_analyzer、skeleton、watchlist、pipeline、risk、rules 及 BERT 插件接口
    status: completed
    dependencies:
      - init-scaffold
  - id: service-admin
    content: 实现 FastAPI 服务（analyze/watchlist/rules API）与 Jinja2 后台管理页
    status: completed
    dependencies:
      - core-detector
  - id: cli-tool
    content: 实现 Typer CLI 评测工具（check/batch/evaluate 命令）
    status: completed
    dependencies:
      - core-detector
  - id: dataset-experiments
    content: 构建约700条数据集生成器与实验套件：A/B/C/D 方法对比、攻击强度分组、消融实验
    status: completed
    dependencies:
      - core-detector
  - id: extension
    content: 实现 Chrome MV3 扩展：content collector、highlighter、service worker、popup、options
    status: completed
    dependencies:
      - service-admin
  - id: demo-docs-release
    content: 搭建 demo 站点，补全 ARCHITECTURE/CHANGELOG/DEPLOYMENT 文档，运行测试并提交首个 git commit
    status: completed
    dependencies:
      - service-admin
      - extension
      - dataset-experiments
---

## User Requirements

COMP 4334（大四课程项目，Group 8 四人）要求构建一个基于 Unicode UTS 39 的同形字符（homoglyph）钓鱼检测系统。已提交给 course leader 的 Proposal 中的承诺必须全部兑现；initial_plan 中的扩展性内容按用户确认进行裁剪：砍掉 RQ4 性能实验与深度阈值扫掠（保留 Low/Medium/High 三级风险）、简化 70/30 数据集划分、不训练 BERT 但预留插件接口、保留消融实验。

**用户补充硬性要求（2026-09-28）**：

1. `unicode_detector` 包内部结构：检测 pipeline 必须是独立 folder，每个 stage 一个脚本；`core/` 只放公用脚本（数据加载、模型、配置、存储等共享件）。
2. `docs/` 增加 `AGREEMENT.md`：写清项目开发规矩（全英文产物、模块化、注释规范、测试要求、提交规范等）。
3. 所有产物由 agent 先自行 implement 并测试，尽量达成设想效果；仅当难以达成或需大改方案时才向用户报告。
4. 所有产物（代码、注释、文档、页面、数据标签、commit message）必须为英文，严禁混入任何中文；仅与用户对话用中文。

## Product Overview

系统由同一套 Python 检测核心驱动三类入口：本地 FastAPI 服务（含简单后台管理页，可在线增改可信名单与 regex 规则）、Chrome MV3 轻量扩展（抓取页面链接/URL/用户名文本→POST 本地服务→高亮并说明触发规则）、CLI 评测工具。配套约 700 条受控数据集与三组实验（四层方法对比 A/B/C/D、攻击强度分组、消融），输出 precision/recall/FPR 指标；另建本地 demo 站点（合成品牌）用于 Week 13 课堂演示。所有代码、注释、文档、页面均为英文；模块化目录严禁平铺；README + docs/ARCHITECTURE.md + docs/CHANGELOG.md + docs/DEPLOYMENT.md + docs/AGREEMENT.md；conda（environment.yml）管理环境；本地 git init（远程仓库用户后续提供）。

## Core Features

- 分层检测管线：NFKC 标准化 → 文字系统混合分析（Script/Script Extensions，Common/Inherited 特殊处理）→ confusables.txt 骨架匹配可信名单（源自公开 top-domain 排名）→ 三级风险综合判定
- 可解释输出：指出具体可疑字符位置与触发的规则
- 用户自定义 regex 规则（后台页/CLI 均可管理）
- BERT 预留接口：抽象分类器协议作为 pipeline 最后一层，支持远程开源 API 与本地模型两种适配器，默认关闭
- 浏览器扩展高亮：link targets、visible URLs、usernames
- 数据集生成器：约 700 条（合成品牌攻击样本 + 合法多语言正常样本）
- 实验与指标：A/B/C/D 方法对比、攻击强度分组、消融实验，P/R/FPR/F1 对比非 ASCII 基线
- 本地 demo 站点（合成品牌）+ 后台管理页（watchlist/规则 CRUD，免鉴权，仅绑 127.0.0.1）

## Tech Stack Selection

- 语言：Python 3.11+ 为主（检测核心、服务、CLI、实验），Chrome 扩展仅少量原生 JavaScript（无构建步骤）
- Web 框架：FastAPI + Uvicorn + Pydantic v2（自带 OpenAPI 文档；后台页用 Jinja2 服务端渲染，免前端框架）
- CLI：Typer（自动生成帮助，适合课堂演示）
- Unicode 数据：标准库 unicodedata + 官方 confusables.txt / Scripts.txt（scripts/ 下载并记录版本）
- 测试与实验：pytest、CSV 数据格式、matplotlib（实验图表）
- 扩展：Chrome Manifest V3，原生 JS content/background/popup/options
- 环境管理：conda environment.yml（附 requirements.txt 供 pip 兜底）
- 版本控制：本地 git init + 首个 commit

## Implementation Approach

单语言核心策略：检测逻辑只在 `unicode_detector` Python 包实现一次，CLI 与 FastAPI 服务均调用它，扩展不含任何检测逻辑（采集 DOM 文本→POST `http://127.0.0.1:8000/api/v1/analyze`→按返回渲染高亮）。这直接兑现 Proposal 中 "the same core drives our command-line evaluation tool" 的承诺，避免双语言逻辑漂移。

管线为可开关的分层设计：`DetectionPipeline`（`pipeline/base.py`）顺序执行各 stage——L1 normalization → L2 script-mixing → L3 skeleton/watchlist → L4 risk aggregation → final classifier stage（BERT，默认 Null 直通）。每层产出结构化 `LayerFinding`（含字符位置、规则名、证据），最终聚合为 Low/Medium/High。BERT 层定义为 `BaseClassifier` 协议插件（`HttpBertClassifier`/`LocalBertClassifier` 两个适配器），默认 `NullClassifier`，通过配置启用。

性能：单字符串检测为 O(n) 字符扫描 + O(1) 哈希查表（confusables 映射与 watchlist 骨架集合均预加载为 dict/set），课程规模（约 700 样本、watchlist ≤ 数千）下毫秒级，无瓶颈；服务启动时一次性加载数据文件并缓存。

范围裁剪（用户已确认）：不做 RQ4 性能实验、不做深度阈值扫掠、不做 70/30 严格分组（固定测试集，Discussion 注明局限）、不训练 BERT；保留消融实验。

**自检义务**：每个模块完成后立即运行对应 pytest；服务与 CLI 做端到端冒烟测试；数据集生成后校验规模与标签分布；实验脚本一键复现并产出 CSV/图；扩展做 manifest 静态校验。全部通过后才提交首个 commit；遇到无法达成的设计点或大改需求时暂停并向用户报告。

## Implementation Notes

- 无现存代码，从零搭建；docs/ 下三个原始文档（pdf/docx）保留不动。
- 统一从 `data/unicode/` 加载 confusables.txt 与 Scripts.txt，下载脚本记录 Unicode 版本号并写入 VERSION 文件与 CHANGELOG（评分要求记录数据版本）。
- 服务仅绑定 127.0.0.1，无鉴权；DEPLOYMENT.md 明确标注"本地演示用途，禁止暴露到网络"。
- 扩展对本地服务做超时与降级处理（服务未启动时 popup 提示、页面不注入高亮），避免演示翻车。
- 所有文件头写模块 docstring，公共 API 写英文 docstring；数据与实验产物（results/、生成的大 CSV）进 .gitignore，脚本可复现。
- logging 用标准库 logging，服务侧 INFO 级访问日志，不含敏感信息；本地无 PII。
- **语言纪律**：仓库内一切文本（变量命名、注释、docstring、文档、页面文案、CSV 表头、commit message）一律英文，代码评审时 grep 检查无 CJK 字符残留。

## Architecture Design

```mermaid
flowchart LR
    subgraph Browser
        CS[Content Script] -->|POST texts| API
        POP[Popup / Options]
    end
    subgraph Local Service FastAPI
        API[/REST API/] --> PIPE
        ADMIN[Admin Page Jinja2] --> API
    end
    PIPE[DetectionPipeline stages L1-L4 + BERT plugin] --> CORE[(unicode_detector core: shared data/models)]
    CLI[Typer CLI] --> PIPE
    EXP[Experiments runner] --> PIPE
    CORE --> DATA[(data: confusables / Scripts / watchlist / rules)]
    DS[Demo Site static] --> Browser
```

## Directory Structure

```
COMP4334Project/
├── README.md                    # [NEW] Project overview, quickstart, demo guide (English)
├── environment.yml              # [NEW] conda env: python 3.11, fastapi, uvicorn, typer, pydantic, pytest, matplotlib
├── requirements.txt             # [NEW] pip fallback mirroring environment.yml
├── .gitignore                   # [NEW] conda, __pycache__, generated data/results, extension temp files
├── docs/                        # [KEEP] 3 original course docs untouched
│   ├── ARCHITECTURE.md          # [NEW] System design, pipeline stages, data flow, extension protocol
│   ├── CHANGELOG.md             # [NEW] Keep-a-Changelog format, versioned milestones
│   ├── DEPLOYMENT.md            # [NEW] conda setup, service launch, extension sideload, localhost-only warning
│   └── AGREEMENT.md             # [NEW] Team development rules: English-only artifacts, module layout, docstring/test/commit conventions
├── src/unicode_detector/        # [NEW] Core detection package (single source of truth)
│   ├── core/                    # Shared utilities used by all pipeline stages and entry points
│   │   ├── unicode_data.py      # [NEW] confusables.txt / Scripts.txt loading with version tracking
│   │   ├── char_info.py         # [NEW] code point / name / category / script lookup helpers
│   │   ├── watchlist.py         # [NEW] trusted-name store: load, CRUD, skeleton index
│   │   ├── rules.py             # [NEW] user regex rule storage and matching
│   │   ├── models.py            # [NEW] Pydantic models: AnalyzeRequest/Response, LayerFinding, RiskLevel
│   │   └── config.py            # [NEW] settings: data paths, thresholds, BERT endpoint toggle
│   ├── pipeline/                # Detection pipeline: one script per stage
│   │   ├── base.py              # [NEW] PipelineStage protocol + DetectionPipeline orchestrator
│   │   ├── stage_normalization.py   # [NEW] L1: case folding + NFKC, keeps original string for explanation
│   │   ├── stage_script_mixing.py   # [NEW] L2: script/script-extensions mixing, Common/Inherited handling
│   │   ├── stage_skeleton_match.py  # [NEW] L3: confusable skeleton generation + trusted-name matching
│   │   ├── stage_risk.py            # [NEW] L4: aggregate findings into Low/Medium/High
│   │   └── stage_classifier.py      # [NEW] final pluggable classifier stage (default Null passthrough)
│   └── classifiers/
│       ├── base.py              # [NEW] BaseClassifier protocol (final pipeline layer)
│       ├── http_bert.py         # [NEW] remote open-source guard BERT API adapter
│       └── local_bert.py        # [NEW] local transformers adapter (optional dependency)
├── service/
│   ├── main.py                  # [NEW] FastAPI app factory, startup data loading, 127.0.0.1 binding
│   ├── api/
│   │   ├── analyze.py           # [NEW] POST /api/v1/analyze (batch strings)
│   │   ├── watchlist.py         # [NEW] Watchlist CRUD endpoints
│   │   └── rules.py             # [NEW] Regex rules CRUD endpoints
│   └── admin/
│       ├── templates/           # [NEW] Jinja2 admin pages: dashboard, watchlist, rules
│       └── static/              # [NEW] Admin CSS/JS (vanilla fetch)
├── cli/
│   └── main.py                  # [NEW] Typer CLI: check / batch / evaluate commands sharing the core
├── extension/
│   ├── manifest.json            # [NEW] MV3 manifest, host permission 127.0.0.1
│   ├── content/
│   │   ├── collector.js         # [NEW] Extract link targets, visible URLs, usernames from DOM
│   │   └── highlighter.js       # [NEW] Highlight suspicious text, tooltip with chars + fired rule
│   ├── background/service_worker.js  # [NEW] Fetch to local API, batching, timeout fallback
│   ├── popup/                   # [NEW] popup.html/js: status, toggle, link to admin page
│   └── options/                 # [NEW] options.html/js: server URL, layer toggles
├── experiments/
│   ├── datasets/
│   │   ├── generator.py         # [NEW] Homoglyph attack generator + multilingual benign sampler (~700)
│   │   └── README.md            # [NEW] Dataset format and label schema
│   ├── evaluation/
│   │   ├── metrics.py           # [NEW] Precision/Recall/F1/FPR computation
│   │   ├── runner.py            # [NEW] Run methods A/B/C/D over dataset, CSV + figures
│   │   └── ablation.py          # [NEW] Ablation: remove script/skeleton features
│   └── results/                 # [NEW] Generated metrics CSVs and plots (gitignored)
├── examples/
│   └── demo_site/               # [NEW] Local static demo site with synthetic brands + phishing look-alikes
├── tests/
│   ├── unit/                    # [NEW] Per-module unit tests incl. edge cases (mixed scripts, invisible chars)
│   └── integration/             # [NEW] API end-to-end + CLI smoke tests
├── data/
│   ├── unicode/                 # [NEW] confusables.txt, Scripts.txt + VERSION file
│   ├── watchlist/trusted_names.csv  # [NEW] Seed trusted names from public top-domain rankings (synthetic brands)
│   └── samples/                 # [NEW] Generated dataset snapshots
└── scripts/
    ├── fetch_unicode_data.sh    # [NEW] Download Unicode data files, pin version
    ├── run_service.sh           # [NEW] conda activate + uvicorn launch
    └── run_experiments.sh       # [NEW] One-command experiment reproduction
```

## Key Code Structures

```python
# src/unicode_detector/core/models.py
class RiskLevel(str, Enum):
    LOW = "low"; MEDIUM = "medium"; HIGH = "high"

class LayerFinding(BaseModel):
    layer: str            # e.g. "script_mixing" | "skeleton_match" | "regex_rule" | "bert"
    rule: str             # fired rule name, shown to the user
    positions: list[int]  # suspicious character offsets
    evidence: str         # human-readable explanation

class AnalyzeResponse(BaseModel):
    text: str
    risk: RiskLevel
    findings: list[LayerFinding]
    skeleton: str | None
    matched_trusted_name: str | None

# src/unicode_detector/pipeline/base.py
class PipelineStage(Protocol):
    name: str
    def run(self, ctx: PipelineContext) -> list[LayerFinding]: ...

# src/unicode_detector/classifiers/base.py
class BaseClassifier(Protocol):
    def classify(self, text: str) -> LayerFinding | None: ...
```

## 设计概述

本项目 UI 为三处轻量界面：扩展 popup/options、FastAPI 后台管理页、demo 演示站点。均为课程演示用途，采用原生 HTML/CSS/JS（无构建步骤），统一一套"安全工具"视觉语言。整体为深色安全终端风格：深色底 + 警示色高亮，传达"安全检测工具"的专业感，同时在课堂投影上清晰可读。页面文案全英文。

## 页面规划（3 屏）

1. **Admin 管理页**（服务端渲染）：顶部导航（Dashboard / Watchlist / Rules）→ 统计卡片块（样本数、名单规模、规则数、服务状态）→ Watchlist 表格块（搜索、增删、导入 CSV）→ Regex 规则块（规则列表 + 测试输入框实时校验）。
2. **扩展 Popup**：服务连接状态指示灯 → 当前页扫描摘要（可疑数量、最高风险等级）→ 逐条可疑项列表（风险色徽章 + 触发规则）→ 底部开关与"Open Admin"链接。
3. **Demo 站点**：合成品牌主页（仿银行/邮箱登录界面）→ 同形字符钓鱼对照页（视觉相同、URL 不同）→ 演示说明块（课堂讲解用，标注攻击点）。

## 页面内高亮规范

扩展在页面上的高亮按风险分级着色：High=红色描边+浅红底，Medium=琥珀色，Low=灰色虚线下划线；悬停 tooltip 显示可疑字符的码点（如 U+0430 CYRILLIC SMALL LETTER A）与触发规则名，对应 Proposal 的可解释承诺。