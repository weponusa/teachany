---
name: teachany-interactive-engine
description: TeachAny 交互课件引擎架构 —— "共享引擎 + JSON 配置"制作交互课件。当用户要求"用引擎做 TeachAny 课件"、"做一个交互实验课件（函数图像/几何/电路/粒子…）"、"把 TeachAny 课件引擎化"、"function-lab 引擎"时使用。核心模式：引擎一份代码放中央，课件 = 瘦壳 index.html + courseware.config.json + manifest.json。
---

# TeachAny 交互课件引擎技能

本技能定义 TeachAny 的**引擎化课件架构**：把交互可视化的公共能力沉淀为**共享引擎**（中央维护、版本化），课件本身只保留**知识内容**（JSON 配置 + 瘦壳页面）。一次修复/升级引擎，所有使用该引擎的课件同步受益——根治"每个课件复制一份交互代码、批量同步困难"的问题。

> 已通过概念验证（POC）：`function-lab@v1` 引擎 + 一次函数课件，桌面/移动渲染、参数交互、生命周期清理全部实测通过。验证过程见 `references/poc-walkthrough.md`。

## 架构一句话

```
teachany-courseware/
├── assets/engines/<engine-id>/v<N>/engine.js ← 中央共享引擎（与 assets/scripts/ 共享模块同层）
└── community/<course-id>/
    ├── index.html                          ← 瘦壳：加载引擎 + fetch 配置 + 渲染知识区块
    ├── courseware.config.json              ← 课件全部内容：知识点/参数/教学点/挑战
    └── manifest.json                       ← TeachAny 标准清单（含 engine 字段）
```

**课件 = 配置，引擎 = 能力。** 新做一个同引擎课件只需写一份 JSON 和一个壳页面，不写一行交互代码。

## 核心契约

### 引擎契约（window.TeachAnyEngines）

```js
window.TeachAnyEngines['<engine-id>'] = {
  version: '1',
  mount(container, config) {
    // 在 container 内构建场景（Canvas/DOM），读 config 初始化
    // 必须返回实例：
    return {
      destroy(),            // 全量清理：RAF/定时器/事件/观察者/DOM
      getState(),           // 当前参数与视图状态（调试/AI tutor 联动用）
      setParam(key, value)  // 外部驱动参数（AI tutor、挑战自动判定用）
    };
  }
};
```

### 课件契约（index.html 瘦壳）

1. `<script src="../../assets/engines/<id>/v<N>/engine.js">` 引入引擎（生产环境用 GitHub Pages 绝对地址 `https://weponusa.github.io/teachany-courseware/assets/engines/...`）
2. `fetch('./courseware.config.json')` 读取配置
3. 用 `config.knowledge/teachingPoints/challenges` 渲染页面知识区块
4. `TeachAnyEngines[config.engine].mount(host, config)` 挂载，版本不匹配时 console.warn
5. 实例挂到 `window.__courseEngine`（调试与 AI tutor 联动入口）

### 配置契约（courseware.config.json）

```jsonc
{
  "engine": "function-lab",
  "engineVersion": "1",
  "knowledge": { "nodeId": "math-m-linear-function", "title": "...", "formula": "...", "grade": 8, "subject": "math" },
  "functionType": "linear",                 // ← 引擎自有字段（各引擎定义）
  "params":  { "k": { "label": "斜率 k", "min": -5, "max": 5, "step": 0.5, "default": 1 } },
  "features": { "keyPoints": true, "trace": true, "compare": true, "animate": true, "gridRange": 10 },
  "hint": "操作提示文案",
  "teachingPoints": [ { "title": "...", "body": "..." } ],
  "challenges":     [ { "id": "c1", "task": "...", "check": "..." } ]
}
```

完整 schema 见 `references/engine-config-schema.md`。

## 现有引擎

| 引擎 | 版本 | 覆盖知识点 | 线上路径（`teachany-courseware/assets/engines/`） | 验证状态 |
|:---|:---|:---|:---|:---|
| function-lab | v1 | 一次函数、正比例函数、二次函数（顶点式）、反比例函数；可扩展指数/对数/三角 | `function-lab/v1/engine.js` | ✅ 浏览器实测 & 已部署 |
| circuit-lab | v1 | 欧姆定律探究（控制变量法）；可扩展串并联、电功率、焦耳定律 | `circuit-lab/v1/engine.js` | ✅ 浏览器实测 & 已部署 |
| equilibrium-lab | v1 | 化学平衡/可逆反应/勒夏特列原理；可扩展反应速率、平衡常数计算 | `equilibrium-lab/v1/engine.js` | ✅ 浏览器实测 & 已部署 |
| canvas-lab | v1 | 生物/科学多场景交互画布（细胞、生态、生理等场景驱动） | `canvas-lab/v1/lab.js` + `scenes.js` | ✅ 线上运行中（多门社区课件在用） |
| model-lab | v1 | 高中生物/科学机理模型交互演示 | `model-lab/v1/engine.js` | ✅ 线上运行中（多门社区课件在用） |

`function-lab` / `circuit-lab` / `equilibrium-lab` 技能内均存引擎副本；全部 5 套引擎均已部署于 `teachany-courseware/assets/engines/` 目录（与共享模块同层，课件用 `../../assets/engines/` 相对路径引用，符合 #18 / #31a 规则）。

**规划中的引擎**（按需新建，规范见 `references/creating-engines.md`）：
- `geometry-lab` 几何变换/全等相似模型
- `particle-lab` 粒子/抛体/布朗运动
- `comic-lab` 翻页绘本（图片序列 + 每页问答，小学科学/语文通用）
- `number-line-lab` 数轴与有理数运算

## 设计体系（与 TeachAny 主站一致）

浅色主题：`--bg:#f8fafc`、`--primary:#3b82f6`、`--secondary:#06b6d4`、`--accent:#f59e0b`、白卡 `radius:14px`、hero 蓝青渐变、字体 PingFang SC/Microsoft YaHei。引擎样式全部作用域隔离（`.ta-<engine>-` 前缀 + 单例 `<style>` 注入），不得污染课件页面。

## 工作流（做一个引擎课件）

1. **查引擎**：知识点能被哪个现有引擎覆盖？（没有 → 按 `references/creating-engines.md` 新写引擎并版本化）
2. **写配置**：`courseware.config.json`（知识点 + 参数范围 + 教学点 + 挑战）
3. **套壳**：复制 `templates/courseware-shell.html`，改 meta 与 hero 文案
4. **写 manifest**：按 TeachAny 规范补 `engine` 字段
5. **本地验证**：`python3 -m http.server` 起在 courseware 根，按 `references/acceptance-checklist.md` 过一遍
6. **发布**：走 TeachAny 基础版 Phase 3–4 发布流程（`finalize-courseware.py` → `validate-courseware.cjs` → `preflight-publish.py` → `hang_tree.py publish`）

## 参考文件

| 文件 | 内容 |
|:---|:---|
| `references/architecture.md` | 架构详解：为什么这样设计、与 TeachAny 现有体系的关系 |
| `references/engine-config-schema.md` | courseware.config.json 全字段 schema |
| `references/creating-engines.md` | 新引擎开发规范（契约/生命周期/性能/移动端） |
| `references/acceptance-checklist.md` | 课件+引擎验收清单 |
| `references/poc-walkthrough.md` | function-lab POC 验证记录（含实测数据） |
| `engines/` | function-lab / circuit-lab / equilibrium-lab 三个已验证引擎源码副本 |
| `templates/courseware-shell.html` | 瘦壳课件页面模板 |
| `templates/engine-template.js` | 新引擎骨架模板 |
| `templates/courseware.config.example.json` | 配置实例（一次函数） |

## 铁律

1. **契约不破**：引擎 id/版本/mount 签名变更必须升主版本并存留旧版本目录（v1/v2 共存），老课件不受影响
2. **destroy 必须干净**：RAF、定时器、ResizeObserver、window 事件全清理；反复进出 10 次无残留
3. **配置即内容**：知识点文案只进 config，不写死在引擎里；引擎不认识"一次函数"四个字，只认识 `functionType`
4. **本地 vendor**：不引 CDN；引擎单文件无依赖
5. **数学正确性第一**：所有标记点（截距/顶点/渐近线）必须与解析式严格一致，上线前用三组参数验算
