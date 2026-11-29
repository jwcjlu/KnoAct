# 四则混合运算「拆括号」短视频 + 同屏练习 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付自包含内容包 `content/mixed-ops-paren/`：五集 Manim+旁白教学视频 + 单页 HTML 同屏练习（可换一组），专打括号/四则意义与拆括号错误；不改 KnoAct 业务代码。

**Architecture:** 运行时只有静态文件（`index.html` + ES modules + mp4）。出题/判分纯前端；制作期用本机 manim/TTS/ffmpeg（或 `render_service`）预渲染 `videos/epN.mp4`。实现分两阶段：先网页+出题器（占位视频可练），再五集成片。

**Tech Stack:** 原生 HTML/CSS/JS（ES modules）；Node.js 内置 `node --test` 测出题/判分；Manim Community + ffmpeg + TTS（制作期）；无后端。

**Spec:** `docs/superpowers/specs/2026-11-28-mixed-ops-paren-video-design.md`

**测试命令：** 在仓库根目录  
`node --test content/mixed-ops-paren/scripts/tests/*.test.mjs`  
本地预览：`cd content/mixed-ops-paren && python -m http.server 8769` → 打开 `http://127.0.0.1:8769/`

---

## 文件结构

| 文件 | 职责 |
|------|------|
| Create: `content/mixed-ops-paren/scripts/grade.mjs` | 答案规范化与等价判分 |
| Create: `content/mixed-ops-paren/scripts/generate.mjs` | 按集生成 3–5 题（角色/陷阱比例/数域） |
| Create: `content/mixed-ops-paren/scripts/feedback.mjs` | 按题角色生成反馈文案 |
| Create: `content/mixed-ops-paren/scripts/tests/grade.test.mjs` | 判分单测 |
| Create: `content/mixed-ops-paren/scripts/tests/generate.test.mjs` | 出题不变量单测 |
| Create: `content/mixed-ops-paren/scripts/tests/feedback.test.mjs` | 反馈分流单测 |
| Create: `content/mixed-ops-paren/app.js` | 选集、视频、练习区 UI、换一组、反馈 |
| Create: `content/mixed-ops-paren/styles.css` | 同屏布局（浅色、大字号） |
| Create: `content/mixed-ops-paren/index.html` | 入口页 |
| Create: `content/mixed-ops-paren/videos/.gitkeep` | 成片目录；缺文件时 UI 降级 |
| Create: `content/mixed-ops-paren/README.md` | 家长用法、http.server、线下换表征建议 |
| Create: `content/mixed-ops-paren/manim/helpers.py` | 点阵/圈块/拿走等共用动画积木 |
| Create: `content/mixed-ops-paren/manim/ep1.py` … `ep5.py` | 各集 Scene |
| Create: `content/mixed-ops-paren/manim/ep1_narration.md` … `ep5_narration.md` | 与镜头同源的旁白稿 |
| Create: `content/mixed-ops-paren/manim/render_notes.md` | 本机渲染与合轨命令 |

**不做：** `backend/`、`student-app/`、`parent-web/`；账号；AI 实时出题；积分。

### 题对象约定（全计划锁定）

```js
// generate.mjs 返回的单题
{
  episode: 1,                 // 1..5
  role: "trap" | "contrast" | "meaning",
  prompt: "计算：8-(3-1)",    // 展示给孩子
  answer: "6",                // 规范主答案（字符串）
  altAnswers: [],             // 可选等价，如 ["6.0"]
  distractorValue: "4",       // trap/contrast 才有；meaning 为 null
  distractorLabel: "拆括号版 8-3-1", // 反馈文案用
  stepsHint: "先算括号：3-1=2，再 8-2=6"
}
```

**对照式写死：**

| 正确式 | 干扰式 | 角色 |
|--------|--------|------|
| `a-(b-c)` | `a-b-c` | trap（通常不等） |
| `a+(b-c)` | `a+b-c` | contrast（常相等，证明「不是永远不能拆」） |
| `a÷(b÷c)` | `a÷b÷c` | trap |
| `a×(b÷c)` | `a×b÷c` | contrast（通常相等；禁止用 `a÷b÷c`） |
| `a+b×c` | `(a+b)×c` | trap（从左先加再乘） |
| `a×(b-c)+d` | 写死：先去括号得 `a×b-c+d` 的求值 | trap |
| `a÷(b+c)` | `a÷b+c` | trap |
| `a-(b×c)` | `a-b×c`（常相等→可作 contrast） | contrast 候选 |
| `(a-b)×c` | `a-b×c` | trap |

---

## Phase A — 同屏练习页（可无成片）

### Task 1: 判分模块（TDD）

**Files:**
- Create: `content/mixed-ops-paren/scripts/grade.mjs`
- Test: `content/mixed-ops-paren/scripts/tests/grade.test.mjs`

- [ ] **Step 1: 写失败测试**

```js
// content/mixed-ops-paren/scripts/tests/grade.test.mjs
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { normalizeAnswer, answersEqual } from "../grade.mjs";

describe("normalizeAnswer", () => {
  it("strips spaces and trailing equals", () => {
    assert.equal(normalizeAnswer("  6 = "), "6");
  });
});

describe("answersEqual", () => {
  it("matches integers", () => {
    assert.equal(answersEqual("6", "6"), true);
  });
  it("matches one-decimal", () => {
    assert.equal(answersEqual("4.0", "4"), true);
  });
  it("matches 1/2 and 0.5", () => {
    assert.equal(answersEqual("1/2", "0.5"), true);
  });
  it("rejects wrong", () => {
    assert.equal(answersEqual("4", "6"), false);
  });
});
```

- [ ] **Step 2: 跑测试确认失败**

Run: `node --test content/mixed-ops-paren/scripts/tests/grade.test.mjs`  
Expected: FAIL（找不到模块）

- [ ] **Step 3: 实现 grade.mjs**

```js
// content/mixed-ops-paren/scripts/grade.mjs
export function normalizeAnswer(raw) {
  let s = String(raw ?? "").trim().replace(/\s+/g, "");
  s = s.replace(/=+$/g, "");
  return s;
}

function toNumber(s) {
  s = normalizeAnswer(s);
  if (/^-?\d+\/\d+$/.test(s)) {
    const [a, b] = s.split("/").map(Number);
    if (b === 0) return NaN;
    return a / b;
  }
  return Number(s);
}

export function answersEqual(student, expected, alts = []) {
  const candidates = [expected, ...alts].map(normalizeAnswer);
  const sn = toNumber(student);
  if (!Number.isFinite(sn)) {
    return candidates.includes(normalizeAnswer(student));
  }
  return candidates.some((c) => {
    const en = toNumber(c);
    if (!Number.isFinite(en)) return normalizeAnswer(student) === c;
    return Math.abs(sn - en) < 1e-9;
  });
}
```

- [ ] **Step 4: 跑测试确认通过**

Run: `node --test content/mixed-ops-paren/scripts/tests/grade.test.mjs`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add content/mixed-ops-paren/scripts/grade.mjs content/mixed-ops-paren/scripts/tests/grade.test.mjs
git commit -m "feat(mixed-ops): 答案规范化与等价判分"
```

---

### Task 2: 出题器核心不变量（TDD）

**Files:**
- Create: `content/mixed-ops-paren/scripts/generate.mjs`
- Test: `content/mixed-ops-paren/scripts/tests/generate.test.mjs`

- [ ] **Step 1: 写失败测试**

```js
// content/mixed-ops-paren/scripts/tests/generate.test.mjs
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { generateSet } from "../generate.mjs";

function sampleMany(ep, n = 10) {
  return Array.from({ length: n }, (_, i) => generateSet(ep, i + 1));
}

describe("generateSet episode ratios", () => {
  it("ep2 has only meaning roles", () => {
    for (const set of sampleMany(2)) {
      assert.ok(set.length >= 3 && set.length <= 5);
      assert.ok(set.every((q) => q.role === "meaning"));
      assert.ok(set.every((q) => q.distractorValue == null));
    }
  });

  it("ep1 has >=1 trap and <=1 contrast per set", () => {
    for (const set of sampleMany(1)) {
      const traps = set.filter((q) => q.role === "trap");
      const contrasts = set.filter((q) => q.role === "contrast");
      assert.ok(traps.length >= 1);
      assert.ok(contrasts.length <= 1);
    }
  });

  it("ep3-5 have >=1 trap and <=1 contrast", () => {
    for (const ep of [3, 4, 5]) {
      for (const set of sampleMany(ep)) {
        assert.ok(set.filter((q) => q.role === "trap").length >= 1);
        assert.ok(set.filter((q) => q.role === "contrast").length <= 1);
      }
    }
  });
});

describe("generateSet safety", () => {
  it("never produces paren-inner negative for a-(b-c)", () => {
    for (const set of sampleMany(1, 20).concat(sampleMany(3, 20))) {
      for (const q of set) {
        if (!q.prompt.includes("-(")) continue;
        // 解析粗检：prompt 形如 计算：a-(b-c)
        const m = q.prompt.match(/(\d+(?:\.\d+)?)-\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\)/);
        if (!m) continue;
        const b = Number(m[2]), c = Number(m[3]);
        assert.ok(b >= c, q.prompt);
      }
    }
  });

  it("ep3 forces at least one one-decimal in each set", () => {
    for (const set of sampleMany(3, 15)) {
      const hasDec = set.some((q) => /\d+\.\d/.test(q.prompt));
      assert.ok(hasDec, JSON.stringify(set.map((q) => q.prompt)));
    }
  });

  it("ep3 has no meaning-only items", () => {
    for (const set of sampleMany(3, 15)) {
      assert.ok(set.every((q) => q.role === "trap" || q.role === "contrast"));
    }
  });

  it("division traps use a÷(b÷c) not mul distractor mismatch", () => {
    for (const set of sampleMany(4, 15)) {
      for (const q of set) {
        if (q.role === "contrast" && q.prompt.includes("×")) {
          assert.ok(!String(q.distractorLabel).includes("÷"), q.distractorLabel);
        }
      }
    }
  });
});
```

- [ ] **Step 2: 跑测试确认失败**

Run: `node --test content/mixed-ops-paren/scripts/tests/generate.test.mjs`  
Expected: FAIL（`generateSet` 未定义）

- [ ] **Step 3: 实现 generate.mjs（最小可通过测试）**

实现要点（完整代码在实现时写入文件，此处锁定行为）：

- `generateSet(episode, seed)`：用可复现 PRNG（如 mulberry32(seed)）。
- 整数范围优先 1–12；一位小数用 `n/2` 且保证 `b≥c`、除法整除或一位小数。
- 求值用有理运算或浮点后 `round` 到合理位，写入 `answer` 字符串。
- Ep1：混 `trap a-(b-c)`、可选 `contrast a+(b-c)`、`meaning a±b`。
- Ep2：仅 `a×b`、`a÷b`、`(a±b)×c`、`a×(b±c)`。
- Ep3：仅加减拆括号模板 + 强制一题含 `.`。
- Ep4：`÷(÷)` trap + 可选 `×(÷)` contrast。
- Ep5：从封闭集合抽样，保证 ≥1 trap。

导出：`export function generateSet(episode, seed = Date.now()) { ... }`

- [ ] **Step 4: 跑测试确认通过**

Run: `node --test content/mixed-ops-paren/scripts/tests/*.test.mjs`  
Expected: 全部 PASS

- [ ] **Step 5: Commit**

```bash
git add content/mixed-ops-paren/scripts/generate.mjs content/mixed-ops-paren/scripts/tests/generate.test.mjs
git commit -m "feat(mixed-ops): 按集出题器与不变量测试"
```

---

### Task 3: 反馈文案辅助函数

**Files:**
- Modify: `content/mixed-ops-paren/scripts/grade.mjs`（或新建 `feedback.mjs`）
- Test: `content/mixed-ops-paren/scripts/tests/feedback.test.mjs`

- [ ] **Step 1: 写失败测试**

```js
import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { buildFeedback } from "../feedback.mjs";
import { answersEqual } from "../grade.mjs";

it("meaning wrong: no paren jargon", () => {
  const fb = buildFeedback({
    role: "meaning",
    correct: false,
    student: "3",
    question: { answer: "4", stepsHint: "3+1=4", distractorValue: null },
  });
  assert.ok(!fb.includes("拆括号"));
  assert.ok(fb.includes("4"));
});

it("trap wrong matching distractor: name the error", () => {
  const fb = buildFeedback({
    role: "trap",
    correct: false,
    student: "4",
    question: {
      answer: "6",
      distractorValue: "4",
      distractorLabel: "拆括号版 8-3-1",
      stepsHint: "先算括号…",
    },
  });
  assert.ok(fb.includes("拆括号"));
});
```

- [ ] **Step 2: 跑测失败 → 实现 `feedback.mjs` → 跑测通过 → Commit**

```bash
git add content/mixed-ops-paren/scripts/feedback.mjs content/mixed-ops-paren/scripts/tests/feedback.test.mjs
git commit -m "feat(mixed-ops): 按题角色分流练习反馈文案"
```

---

### Task 4: 单页 UI（HTML/CSS/JS）

**Files:**
- Create: `content/mixed-ops-paren/index.html`
- Create: `content/mixed-ops-paren/styles.css`
- Create: `content/mixed-ops-paren/app.js`
- Create: `content/mixed-ops-paren/videos/.gitkeep`

- [ ] **Step 1: 写 index.html 骨架**

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>四则混合运算 · 括号一块算</title>
  <link rel="stylesheet" href="styles.css" />
</head>
<body>
  <header>
    <h1>括号里是一整块</h1>
    <p class="sub">五年级 · 加减退乘除意义 + 拆括号陷阱</p>
  </header>
  <nav id="episode-nav" aria-label="选集"></nav>
  <main class="layout">
    <section class="video-pane">
      <video id="player" controls playsinline></video>
      <p id="video-fallback" class="fallback" hidden>本集视频尚未放入 videos/，仍可直接练习。</p>
      <button type="button" id="btn-practice">开始练习</button>
    </section>
    <section class="practice-pane" id="practice" hidden>
      <div id="questions"></div>
      <button type="button" id="btn-submit">提交</button>
      <button type="button" id="btn-reshuffle">换一组</button>
      <div id="feedback" aria-live="polite"></div>
    </section>
  </main>
  <script type="module" src="app.js"></script>
</body>
</html>
```

- [ ] **Step 2: styles.css** — 浅色背景、大输入框、桌面两栏 / 窄屏上下叠；避免花哨卡片堆叠。

- [ ] **Step 3: app.js 行为**

- 用 ES module 导入：`import { generateSet } from "./scripts/generate.mjs"`；`import { answersEqual } from "./scripts/grade.mjs"`；`import { buildFeedback } from "./scripts/feedback.mjs"`（路径相对 `index.html` 所在目录）
- 常量 `EPISODES = [{id:1,title:"加与减"}, … {id:5,title:"四则混排"}]`
- 选集：设 `video.src = ./videos/ep${id}.mp4`；`error`/`loadeddata` 切换 `#video-fallback`
- `ended` 或点「开始练习」→ 显示练习区并 `generateSet(ep)`
- 渲染填空；第 5 集可选先出「两式是否一样」再填空（可第二迭代；首版可只填空）
- 提交：对每题 `answersEqual` + `buildFeedback`；换一组换 seed

- [ ] **Step 4: 手工走查**

Run: `cd content/mixed-ops-paren && python -m http.server 8769`  
打开 `http://127.0.0.1:8769/`：五集切换、无视频降级、换一组 ≥3 次、故意答拆括号版看反馈。

- [ ] **Step 5: Commit**

```bash
git add content/mixed-ops-paren/index.html content/mixed-ops-paren/styles.css content/mixed-ops-paren/app.js content/mixed-ops-paren/videos/.gitkeep
git commit -m "feat(mixed-ops): 同屏选集视频与练习页"
```

---

### Task 5: README（家长用法）

**Files:**
- Create: `content/mixed-ops-paren/README.md`

- [ ] **Step 1: 写入 README**

必含：

1. 启动：`cd content/mixed-ops-paren && python -m http.server 8769`
2. 五集学什么（各一行）
3. 建议：先看再练；卡住时线下用糖/硬币换表征（产品内只换数）
4. 视频文件放 `videos/ep1.mp4`…`ep5.mp4`；缺失仍可练

- [ ] **Step 2: Commit**

```bash
git add content/mixed-ops-paren/README.md
git commit -m "docs(mixed-ops): 家长使用说明"
```

---

## Phase B — Manim 五集成片

### Task 6: Manim 共用积木 + 渲染说明

**Files:**
- Create: `content/mixed-ops-paren/manim/helpers.py`
- Create: `content/mixed-ops-paren/manim/render_notes.md`

- [ ] **Step 1: helpers.py**

提供可复用函数（示意）：

```python
# content/mixed-ops-paren/manim/helpers.py
from manim import *

def make_dots(n, color=BLUE):
    """Return VGroup of n Dot, arranged in a row/grid (n<=12)."""
    ...

def circle_group(mobs, color=YELLOW):
    """SurroundingRectangle / Circle as 'one bag'."""
    ...

def narrate_wait(scene, seconds=2.5):
    """Pause for child prediction; caller pairs with narration cue."""
    scene.wait(seconds)
```

- [ ] **Step 2: render_notes.md**

写明：

```bash
# 示例（质量 -ql 草稿 / -qh 成片）
cd content/mixed-ops-paren/manim
manim render -ql ep1.py Ep1AddSub
# TTS 按 epN_narration.md 合成 wav → ffmpeg 合轨 → 复制到 ../videos/epN.mp4
```

可选：调用仓库 `render_service`；失败则无旁白画面也可先交。

- [ ] **Step 3: Commit**

```bash
git add content/mixed-ops-paren/manim/helpers.py content/mixed-ops-paren/manim/render_notes.md
git commit -m "feat(mixed-ops): Manim 共用积木与渲染说明"
```

---

### Task 7: 第 1 集 — 加与减 + 括号（脚本 + 旁白稿）

**Files:**
- Create: `content/mixed-ops-paren/manim/ep1.py`
- Create: `content/mixed-ops-paren/manim/ep1_narration.md`

- [ ] **Step 1: 写旁白稿镜头表**（`ep1_narration.md`）

分段：`[意义-合拢]` `[意义-拿走]` `[预测 8-(3-1) vs 8-3-1]` `[揭晓 6 vs 4 动作对比]` `[加对照 5+(3-1)]` `[请孩子口头说：括号是一块]`

- [ ] **Step 2: 实现 `Ep1AddSub(Scene)`**

镜头顺序对齐旁白；预测段 `narrate_wait`；禁止只闪公式。

- [ ] **Step 3: 本地渲草稿**

Run: `manim render -ql content/mixed-ops-paren/manim/ep1.py Ep1AddSub`  
Expected: 产出 mp4；肉眼可见合拢/拿走/圈块。

- [ ] **Step 4: Commit 脚本与旁白（草稿 mp4 可不入库，成片后入 `videos/`）**

```bash
git add content/mixed-ops-paren/manim/ep1.py content/mixed-ops-paren/manim/ep1_narration.md
git commit -m "feat(mixed-ops): 第1集加减与括号 Manim 脚本"
```

---

### Task 8: 第 2 集 — 乘与除意义

**Files:**
- Create: `content/mixed-ops-paren/manim/ep2.py`
- Create: `content/mixed-ops-paren/manim/ep2_narration.md`

- [ ] **Step 1–4:** 同 Task 7 模式  

锁定内容：`3×4` 四份；`12÷3` **等分与包含各一次且旁白点明**；轻带 `(2+1)×4`；不挖拆括号陷阱。

```bash
git commit -m "feat(mixed-ops): 第2集乘除意义 Manim 脚本"
```

---

### Task 9: 第 3 集 — 拆括号加减（含小数）

**Files:**
- Create: `content/mixed-ops-paren/manim/ep3.py`
- Create: `content/mixed-ops-paren/manim/ep3_narration.md`

- [ ] **Step 1–4:** 刻度条/数轴演示 `5.5-(2.5-1)` vs 拆括号；巩固拿走剩余段。

```bash
git commit -m "feat(mixed-ops): 第3集拆括号加减 Manim 脚本"
```

---

### Task 10: 第 4 集 — 拆括号乘除（锚定 `8÷(4÷2)`）

**Files:**
- Create: `content/mixed-ops-paren/manim/ep4.py`
- Create: `content/mixed-ops-paren/manim/ep4_narration.md`

- [ ] **Step 1–4:** 严格按 spec 锚定例 B 四步；乘法对照 `a×(b÷c)`「几份同样大」；锚定例后加一小段小数或简单分数变式（与大纲一致）。

```bash
git commit -m "feat(mixed-ops): 第4集拆括号乘除锚定例"
```

---

### Task 11: 第 5 集 — 四则混排

**Files:**
- Create: `content/mixed-ops-paren/manim/ep5.py`
- Create: `content/mixed-ops-paren/manim/ep5_narration.md`

- [ ] **Step 1–4:** 锚定例 C `2+3×4`（14 vs 错法 20）+ 固定三例 `6×(5-2)+1`、`12÷(3+1)`、`(8-3)×2`。

```bash
git commit -m "feat(mixed-ops): 第5集四则混排 Manim 脚本"
```

---

### Task 12: 合轨成片落入 videos/ + 验收

**Files:**
- Create/Update: `content/mixed-ops-paren/videos/ep1.mp4` … `ep5.mp4`（或 LFS；若体积过大则文档说明本机生成命令、仓库只留脚本）
- Modify: `content/mixed-ops-paren/README.md`（成片状态）

- [ ] **Step 1: 按 render_notes 为每集 TTS + ffmpeg 合轨**（无 TTS 时先交无旁白画面并在 README 标明）

- [ ] **Step 2: 验收清单（对照 spec）**

| # | 检查 | 结果 |
|---|------|------|
| 1 | 五集可在页面播放；+/-/×/÷/括号皆有意义镜头；ep4 锚定例；ep5 无括号+有括号 | ☐ |
| 2 | 每集换一组 ≥10 次无烂题（跑 generate 测试即可） | ☐ |
| 3 | 陷阱题故意答干扰值 → 反馈点名错法 | ☐ |
| 4 | 按 README 5 分钟走通一集 | ☐ |

- [ ] **Step 3: 全量测试**

Run: `node --test content/mixed-ops-paren/scripts/tests/*.test.mjs`  
Expected: PASS

- [ ] **Step 4: Commit 成片或「仅脚本+占位」状态说明**

```bash
git add content/mixed-ops-paren/videos content/mixed-ops-paren/README.md
git commit -m "feat(mixed-ops): 五集成片入库（或占位与生成说明）"
```

---

## 执行备注

- Windows：用 Bash 的 `python` / 已装 manim 的环境；PowerShell conda base 可能缺依赖。
- mp4 很大时优先 Git LFS 或本机生成不强制推远程；**脚本与网页必须进库**。
- 第 5 集「两式是否一样」选择题为可选增强；首版填空即可满足 spec。
