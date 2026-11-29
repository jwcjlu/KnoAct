# 语文与英语基础知识：最多一道简答 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 语文和英语每日基础知识最多留 1 道简答，其余改为单选或判断；模型负责写题，代码按知识点正文定额。

**Architecture:** 新模块 `knowledge_quota.py` 只放纯函数（分档、模板、降级、精确判分）。`generate_knowledge_questions` 增加 `form="quota"`，默认 `short` 原样保留。`_gen_knowledge` 只在语文/英语传入定额和教材年级档。判分在 `knowledge-review` 按 `qtype` / `grade_mode` 分流。学生端按题型画选项、对错或输入框。

**Tech Stack:** FastAPI、SQLAlchemy、pytest；Flutter / flutter_test。

**Spec:** `docs/superpowers/specs/2026-11-29-knowledge-objective-mix-design.md`

**测试命令：** 后端在 `backend/` 下用装了依赖的 Python（不要用未装 sqlalchemy 的 conda base）：

```bash
cd backend && python -m pytest tests/test_knowledge_quota.py tests/test_knowledge_quiz.py tests/test_tasks_router.py tests/test_task_gen.py -q
```

学生端：

```bash
cd student-app && flutter test test/features/knowledge_review/knowledge_answer_field_test.dart
```

---

## 文件结构

| 文件 | 职责 |
|------|------|
| Create: `backend/app/services/knowledge_quota.py` | 分档、模板、`apply_knowledge_quota`、`grade_quota_answer`。不访问数据库、不调用模型 |
| Create: `backend/tests/test_knowledge_quota.py` | 上述纯函数 |
| Modify: `backend/app/services/knowledge_quiz.py` | `form="quota"` 时调模型再交给定额；`form="short"` 保持现有函数体 |
| Modify: `backend/app/services/task_gen.py` | 语文/英语传 `form="quota"` 和 `grade_band`；`Question.extra` 写入题型与选项 |
| Modify: `backend/app/routers/tasks.py` | `knowledge-review` 按题型判分 |
| Modify: `backend/tests/test_knowledge_quiz.py` | 数学误传 quota 仍是简答；语文 fake 走定额 |
| Modify: `backend/tests/test_task_gen.py` | 语文 fake 任务带 `qtype`；1–2 年级不留第二档简答 |
| Modify: `backend/tests/test_tasks_router.py` | 单选、判断、第一档全词、旧题关键词 |
| Modify: `student-app/lib/features/knowledge_review/data/knowledge_repository.dart` | 解析 `qtype` / `options` |
| Modify: `student-app/lib/features/knowledge_review/ui/knowledge_page.dart` | 按题型作答 |
| Create: `student-app/test/features/knowledge_review/knowledge_answer_field_test.dart` | 三种控件 |

**不做：** 数学每日简答的行为、`knowledge_review.py` 间隔复习、讲义、拆课、`frontend/`、家长审核台、掌握度公式、任务标题与跨课选题。语文禁用词不含「比喻」（英语才禁「比喻」和「阅读策略」）。

## Task 1: 定额纯函数

**Files:**
- Create: `backend/app/services/knowledge_quota.py`
- Test: `backend/tests/test_knowledge_quota.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_knowledge_quota.py`：

```python
from app.services.knowledge_quota import apply_knowledge_quota, grade_quota_answer


def _point(pid, content, subject="语文"):
    return {"id": pid, "content": content, "category": "本课", "subject": subject}


def test_synonym_template_is_the_only_short_when_ai_empty():
    pts = [
        _point(1, "词语：近义词：欣赏—喜欢"),
        _point(2, "阅读基础：体会情感：怀念故乡"),
    ]
    out = apply_knowledge_quota(pts, [], "语文", "5-6")
    assert out[0]["qtype"] == "short_answer"
    assert out[0]["question"] == "欣赏的近义词是什么？"
    assert out[0]["answer"] == "喜欢"
    assert out[0]["grade_mode"] == "exact"
    assert "喜欢" not in out[0]["question"]
    assert out[1]["qtype"] == "true_false"
    assert out[1]["answer"] == "对"
    assert out[1]["question"].startswith("下面的说法对吗？")
    assert sum(1 for x in out if x["qtype"] == "short_answer") == 1


def test_tier1_wins_over_later_tier2_and_extra_shorts_demote():
    pts = [
        _point(1, "词语：近义词：欣赏—喜欢"),
        _point(2, "句子：双重否定句“没有不浸在桂花香里的”，强调范围很广。"),
    ]
    ai = [
        {"id": 1, "qtype": "short_answer", "question": "欣赏的近义词是什么？", "answer": "喜欢", "keywords": ["喜欢"]},
        {"id": 2, "qtype": "short_answer", "question": "为什么这是肯定？", "answer": "双重否定表示肯定。", "keywords": ["双重否定"]},
    ]
    out = apply_knowledge_quota(pts, ai, "语文", "5-6")
    assert out[0]["qtype"] == "short_answer"
    assert out[1]["qtype"] == "true_false"


def test_banned_effect_never_short_even_if_model_says_so():
    pts = [_point(1, "词语：语境中品味“浸”的表达效果：写出香气浓郁。")]
    ai = [{"id": 1, "qtype": "short_answer", "question": "浸写出了什么？", "answer": "香气浓郁", "keywords": ["香气"]}]
    out = apply_knowledge_quota(pts, ai, "语文", "5-6")
    assert out[0]["qtype"] == "true_false"


def test_grade_1_2_drops_why_short():
    pts = [_point(1, "句子：双重否定句“没有不”，强调肯定。")]
    ai = [{"id": 1, "qtype": "short_answer", "question": "为什么是肯定？", "answer": "双重否定表示肯定。", "keywords": ["肯定"]}]
    out = apply_knowledge_quota(pts, ai, "语文", "1-2")
    assert out[0]["qtype"] != "short_answer"


def test_tier2_without_ai_becomes_true_false():
    pts = [_point(1, "句子：双重否定句“没有不”，强调肯定。")]
    out = apply_knowledge_quota(pts, [], "语文", "5-6")
    assert out[0]["qtype"] == "true_false"


def test_valid_tier2_short_kept_when_no_tier1():
    pts = [_point(1, "句子：双重否定句“没有不”，强调肯定。")]
    ai = [{"id": "1", "qtype": "short_answer", "question": "为什么这是肯定？", "answer": "双重否定表示肯定。", "keywords": ["双重否定", "肯定"]}]
    out = apply_knowledge_quota(pts, ai, "语文", "3-4")
    assert out[0]["qtype"] == "short_answer"
    assert out[0]["grade_mode"] == "keywords"


def test_three_item_list_is_not_short():
    pts = [_point(1, "词语：近义词：冷—热、明—暗、大—小")]
    out = apply_knowledge_quota(pts, [], "语文", "5-6")
    assert out[0]["qtype"] == "true_false"


def test_leaking_or_long_or_multi_ask_short_is_dropped():
    pts = [_point(1, "词语：成语积累：姹紫嫣红")]
    ai = [
        {"id": 1, "qtype": "short_answer", "question": "写出成语姹紫嫣红。", "answer": "姹紫嫣红", "keywords": ["姹紫嫣红"]},
    ]
    out = apply_knowledge_quota(pts, ai, "语文", "5-6")
    assert out[0]["qtype"] == "true_false"

    pts2 = [_point(2, "词语：近义词：欣赏—喜欢")]
    ai2 = [{"id": 2, "qtype": "short_answer", "question": "近义词是什么？有什么作用？", "answer": "喜欢", "keywords": ["喜欢"]}]
    out2 = apply_knowledge_quota(pts2, ai2, "语文", "5-6")
    assert out2[0]["qtype"] == "short_answer"
    assert out2[0]["question"] == "欣赏的近义词是什么？"


def test_choice_kept_when_valid_else_true_false():
    pts = [
        _point(1, "阅读基础：借物抒情，寄托对故乡的怀念。"),
        _point(2, "阅读基础：首尾呼应。"),
    ]
    ai = [{
        "id": 1, "qtype": "single_choice",
        "question": "课文主要寄托什么？",
        "answer": "对故乡的怀念",
        "options": ["对故乡的怀念", "对台风的害怕", "对杭州的赞美"],
    }]
    out = apply_knowledge_quota(pts, ai, "语文", "5-6")
    assert out[0]["qtype"] == "single_choice"
    assert out[0]["options"] == ["对故乡的怀念", "对台风的害怕", "对杭州的赞美"]
    assert out[1]["qtype"] == "true_false"
    assert out[1]["answer"] == "对"


def test_english_abbreviation_template_and_metaphor_banned():
    pts = [
        {"id": 1, "content": "缩写形式：It'll = It will", "category": "本课"},
        {"id": 2, "content": "比喻表达：running down like the Milky Way", "category": "本课"},
    ]
    out = apply_knowledge_quota(pts, [], "英语", "5-6")
    assert out[0]["qtype"] == "short_answer"
    assert out[0]["answer"] == "It will"
    assert out[0]["grade_mode"] == "exact"
    assert "It will" not in out[0]["question"]
    assert out[1]["qtype"] == "true_false"


def test_chinese_metaphor_can_be_tier2_short():
    pts = [_point(1, "句子：比喻句用“像”，表示把桂花比作雨。")]
    ai = [{"id": 1, "qtype": "short_answer", "question": "为什么说这是比喻？", "answer": "因为用“像”把桂花比作雨。", "keywords": ["像", "比作"]}]
    out = apply_knowledge_quota(pts, ai, "语文", "5-6")
    assert out[0]["qtype"] == "short_answer"
    assert out[0]["grade_mode"] == "keywords"


def test_grade_exact_choice_tf_and_keyword_passthrough():
    choice = {"qtype": "single_choice", "grade_mode": "exact", "answer": "喜欢", "options": ["喜欢", "讨厌"]}
    assert grade_quota_answer("喜欢", choice) is True
    assert grade_quota_answer("讨厌", choice) is False
    tf = {"qtype": "true_false", "grade_mode": "exact", "answer": "对"}
    assert grade_quota_answer("true", tf) is True
    assert grade_quota_answer("错", tf) is False
    exact = {"qtype": "short_answer", "grade_mode": "exact", "answer": "Museums"}
    assert grade_quota_answer("museums", exact) is True
    assert grade_quota_answer("museum", exact) is False
    keywords = {"qtype": "short_answer", "grade_mode": "keywords", "answer": "双重否定表示肯定。"}
    assert grade_quota_answer("双重否定表示肯定。", keywords) is None
    assert grade_quota_answer("随便", {"qtype": "", "answer": "鸟"}) is None
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_knowledge_quota.py -q`

Expected: FAIL，`ModuleNotFoundError` 或 `ImportError`（没有 `knowledge_quota`）。

- [ ] **Step 3: 实现纯函数**

创建 `backend/app/services/knowledge_quota.py`：

```python
"""语文/英语每日基础知识定额。纯函数：不访问数据库，不调用模型。"""
import re

_CN_BAN = ("表达效果", "作用", "感情", "体会", "寄托", "抒情", "品味")
_EN_BAN = ("阅读策略", "比喻")
_CN_TIER1 = ("近义词", "反义词", "成语", "形近字")
_EN_TIER1 = ("复数", "缩写", "搭配", "动词短语", "介词短语")
_LIST_SPLIT = re.compile(r"[/、；;]")
_PAIR = re.compile(
    r"(近义词|反义词).*?([\u4e00-\u9fff]{1,8})\s*[—\-－]\s*([\u4e00-\u9fff]{1,8})"
)
_SHAPE = re.compile(r"形近字.*?([\u4e00-\u9fff]{1,2})\s*[/／]\s*([\u4e00-\u9fff]{1,2})")
_ABBR = re.compile(r"([A-Za-z][A-Za-z'’]*)\s*=\s*([A-Za-z][A-Za-z'’ ]*)")
_EN_FUNCTION = re.compile(r"表[\u4e00-\u9fff]{1,6}")
_TWO_WHAT = re.compile(r"什么.+什么")


def norm_text(s: str) -> str:
    t = (s or "").strip()
    for a, b in (
        ("\u201c", '"'), ("\u201d", '"'), ("\u2018", "'"), ("\u2019", "'"),
        ("\u3000", " "), ("\r\n", "\n"), ("\r", "\n"),
    ):
        t = t.replace(a, b)
    return " ".join(t.split()).casefold()


def norm_exact(s: str) -> str:
    return norm_text(s).strip("。.!！")


def map_tf(s: str) -> str:
    t = norm_text(s)
    if t in ("对", "正确", "true", "t", "yes"):
        return "对"
    if t in ("错", "错误", "false", "f", "no"):
        return "错"
    return ""


def _segments(content: str) -> list[str]:
    return [p.strip() for p in _LIST_SPLIT.split(content or "") if p.strip()]


def _banned(content: str, subject: str) -> bool:
    keys = _CN_BAN if subject == "语文" else _EN_BAN if subject == "英语" else ()
    return any(k in (content or "") for k in keys)


def _tier(content: str, subject: str) -> str:
    text = content or ""
    if _banned(text, subject) or len(_segments(text)) >= 3:
        return "none"
    if subject == "语文":
        if any(k in text for k in _CN_TIER1):
            return "tier1"
        if "为什么" in text or ("句子" in text and any(k in text for k in ("强调", "因为", "表示"))):
            return "tier2"
    elif subject == "英语":
        if any(k in text for k in _EN_TIER1):
            return "tier1"
        if any(k in text for k in ("为什么", "表示", "表能力", "表建议")) or _EN_FUNCTION.search(text):
            return "tier2"
    return "none"


def _answer_ok(answer: str, subject: str, tier: str) -> bool:
    folded = norm_text(answer)
    if not folded:
        return False
    if subject == "英语":
        words = folded.split()
        if tier == "tier1":
            return len(words) <= 5 and len(folded) <= 40
        return len(words) <= 25
    compact = folded.replace(" ", "")
    return len(compact) <= (12 if tier == "tier1" else 40)


def _leaks(question: str, answer: str) -> bool:
    q = norm_text(question)
    a = norm_text(answer)
    if not q or not a:
        return True
    if len(a) == 1 and a.isascii() and a.isalpha():
        return re.search(rf"(?<![a-z0-9]){re.escape(a)}(?![a-z0-9])", q) is not None
    return a in q


def _one_ask(question: str) -> bool:
    q = question or ""
    if q.count("？") + q.count("?") > 1:
        return False
    return _TWO_WHAT.search(q) is None


def _valid_short(question: str, answer: str, subject: str, tier: str) -> bool:
    if not (question or "").strip() or not (answer or "").strip():
        return False
    if not _one_ask(question) or not _answer_ok(answer, subject, tier):
        return False
    return not _leaks(question, answer)


def _template(content: str, subject: str) -> tuple[str, str] | None:
    if subject == "语文":
        m = _PAIR.search(content or "")
        if m:
            kind, left, right = m.group(1), m.group(2), m.group(3)
            question = f"{left}的{kind}是什么？"
            if _valid_short(question, right, subject, "tier1"):
                return question, right
        m = _SHAPE.search(content or "")
        if m:
            left, right = m.group(1), m.group(2)
            question = f"写出与「{left}」形近的字。"
            if _valid_short(question, right, subject, "tier1"):
                return question, right
    if subject == "英语":
        m = _ABBR.search(content or "")
        if m:
            lhs, rhs = m.group(1), m.group(2).strip()
            question = f"{lhs} 的完整形式是什么？"
            if _valid_short(question, rhs, subject, "tier1"):
                return question, rhs
    return None


def _tf(content: str) -> dict:
    return {
        "qtype": "true_false",
        "question": f"下面的说法对吗？{content}",
        "answer": "对",
        "options": [],
        "keywords": [],
        "grade_mode": "exact",
    }


def _valid_choice(item: dict) -> bool:
    options = item.get("options") or []
    if not isinstance(options, list) or not 2 <= len(options) <= 4:
        return False
    if any(not str(o).strip() for o in options):
        return False
    answer = norm_text(str(item.get("answer") or ""))
    hits = [o for o in options if norm_text(str(o)) == answer]
    if len(hits) != 1:
        return False
    question = str(item.get("question") or "")
    return bool(question.strip()) and _one_ask(question) and not _leaks(question, str(hits[0]))


def _valid_tf(item: dict) -> bool:
    return bool(str(item.get("question") or "").strip()) and map_tf(str(item.get("answer") or "")) in ("对", "错")


def _objective(ai: dict | None, content: str) -> dict:
    item = ai or {}
    if _valid_choice(item):
        answer = norm_text(str(item.get("answer") or ""))
        chosen = next(str(o) for o in item["options"] if norm_text(str(o)) == answer)
        return {
            "qtype": "single_choice",
            "question": str(item.get("question") or "").strip(),
            "answer": chosen,
            "options": [str(o) for o in item["options"]],
            "keywords": [],
            "grade_mode": "exact",
        }
    if _valid_tf(item):
        return {
            "qtype": "true_false",
            "question": str(item.get("question") or "").strip(),
            "answer": map_tf(str(item.get("answer") or "")),
            "options": [],
            "keywords": [],
            "grade_mode": "exact",
        }
    return _tf(content)


def _ai_by_id(ai_items) -> dict[int, dict]:
    out = {}
    for item in ai_items or []:
        if not isinstance(item, dict):
            continue
        try:
            out[int(item.get("id"))] = item
        except (TypeError, ValueError):
            continue
    return out


def _short_from(point: dict, ai: dict | None, subject: str, tier: str) -> dict | None:
    content = point.get("content") or ""
    if ai and str(ai.get("qtype") or "") == "short_answer":
        question = str(ai.get("question") or "").strip()
        answer = str(ai.get("answer") or "").strip()
        if _valid_short(question, answer, subject, tier):
            keywords = [str(k).strip() for k in (ai.get("keywords") or []) if str(k).strip()]
            return {
                "qtype": "short_answer",
                "question": question,
                "answer": answer,
                "options": [],
                "keywords": keywords,
                "grade_mode": "exact" if tier == "tier1" else "keywords",
            }
    if tier == "tier1":
        got = _template(content, subject)
        if got:
            question, answer = got
            return {
                "qtype": "short_answer",
                "question": question,
                "answer": answer,
                "options": [],
                "keywords": [answer],
                "grade_mode": "exact",
            }
    return None


def apply_knowledge_quota(points: list[dict], ai_items, subject: str, grade_band: str) -> list[dict]:
    """按卷面顺序最多留一道有效简答。grade_band 为 1-2 时不留第二档。"""
    by_id = _ai_by_id(ai_items)
    tiers = [_tier(p.get("content") or "", subject) for p in points]
    chosen = None
    payload = None
    for want in (["tier1"] if grade_band == "1-2" else ["tier1", "tier2"]):
        for i, tier in enumerate(tiers):
            if tier != want:
                continue
            pid = points[i].get("id")
            ai = by_id.get(int(pid)) if pid is not None else None
            got = _short_from(points[i], ai, subject, want)
            if got:
                chosen = i
                payload = got
                break
        if chosen is not None:
            break
    out = []
    for i, point in enumerate(points):
        pid = point.get("id")
        ai = by_id.get(int(pid)) if pid is not None else None
        body = payload if i == chosen and payload else _objective(ai, point.get("content") or "")
        out.append({
            "id": pid,
            "content": point.get("content") or "",
            "category": point.get("category") or "",
            **body,
        })
    return out


def grade_quota_answer(user_answer: str, item: dict) -> bool | None:
    """精确题返回对错。关键词简答和无 qtype 返回 None，交给 grade_knowledge_answer。"""
    qtype = str(item.get("qtype") or "").strip()
    mode = str(item.get("grade_mode") or "").strip()
    if qtype == "single_choice":
        got = norm_text(user_answer)
        return bool(got) and got == norm_text(str(item.get("answer") or ""))
    if qtype == "true_false":
        got = map_tf(user_answer)
        return bool(got) and got == str(item.get("answer") or "")
    if qtype == "short_answer" and mode == "exact":
        if not (user_answer or "").strip():
            return False
        return norm_exact(user_answer) == norm_exact(str(item.get("answer") or ""))
    return None
```

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_knowledge_quota.py -q`

Expected: PASS（12 passed）。

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/knowledge_quota.py backend/tests/test_knowledge_quota.py
git commit -m "feat(knowledge): 基础知识定额按正文最多留一道简答"
```

## Task 2: 出题开关

**Files:**
- Modify: `backend/app/services/knowledge_quiz.py`
- Modify: `backend/tests/test_knowledge_quiz.py`

- [ ] **Step 1: 写失败测试**

在 `backend/tests/test_knowledge_quiz.py` 末尾追加：

```python
def test_quota_on_math_keeps_short_fallback():
    db = SessionLocal()
    pts = [{"id": 1, "content": "圆的周长公式", "category": "公式"}]
    out = generate_knowledge_questions(db, pts, subject="数学", form="quota", grade_band="5-6")
    assert out[0]["question"] == ""
    assert "qtype" not in out[0]
    db.close()


def test_quota_chinese_fake_uses_template_or_true_false():
    db = SessionLocal()
    pts = [
        {"id": 1, "content": "词语：近义词：欣赏—喜欢", "category": "本课"},
        {"id": 2, "content": "阅读基础：体会情感：怀念故乡", "category": "本课"},
    ]
    out = generate_knowledge_questions(db, pts, subject="语文", form="quota", grade_band="5-6")
    assert out[0]["qtype"] == "short_answer" and out[0]["answer"] == "喜欢"
    assert out[1]["qtype"] == "true_false"
    assert sum(1 for x in out if x["qtype"] == "short_answer") == 1
    db.close()
```

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_knowledge_quiz.py::test_quota_on_math_keeps_short_fallback tests/test_knowledge_quiz.py::test_quota_chinese_fake_uses_template_or_true_false -q`

Expected: FAIL，`TypeError`（不认识 `form`）。

- [ ] **Step 3: 给生成函数加开关**

把 `generate_knowledge_questions` 的签名改为：

```python
def generate_knowledge_questions(db: Session, points: list[dict], subject: str,
                                 form: str = "short", grade_band: str = "3-4") -> list[dict]:
```

在读取 provider 之前插入。`form != "quota"` 或学科不是语文/英语时，继续走现在的函数体，返回值不要加 `qtype`：

```python
    if form == "quota" and subject in ("语文", "英语"):
        from .knowledge_quota import apply_knowledge_quota
        provider = get_provider(db)
        ai_items = []
        if provider.name != "fake":
            band_line = "1–2 年级不要出「为什么」简答。" if grade_band == "1-2" else "可以有一道一句「为什么」。"
            prompt = (
                "针对下面每个知识点出题。整卷最多一道 short_answer，其余用 single_choice 或 true_false。\n"
                "简答优先：能写出一个词或短语（近义词、反义词、成语、形近字、复数、缩写、一个搭配）。\n"
                "没有这种点，才允许一道用一句话回答的「为什么」。\n"
                f"{band_line}\n"
                "这些内容不要出成简答：作用、感情、表达效果、体会、寄托、抒情、品味；"
                "英语的阅读策略和比喻也不要出成简答。一题只问一件事。题干不要包含答案。\n"
                "单选 2 到 4 个选项，answer 必须等于其中一个选项的原文。判断题 answer 只能是「对」或「错」。\n"
                "只依据给定知识点，不要编造别的课文里的事实。\n"
                f"知识点列表：\n{json.dumps(points, ensure_ascii=False)}\n"
                '只返回 JSON：{"questions":[{"id":知识点id,"qtype":"single_choice|true_false|short_answer",'
                '"question":"题干","answer":"标准答案","options":["选项"],"keywords":["简答关键词"]}]}'
            )
            try:
                raw = provider.generate(prompt=prompt, system="你是出题老师。", json_mode=True)
                data = json.loads(raw)
                ai_items = data.get("questions") or []
            except Exception:
                ai_items = []
        return apply_knowledge_quota(points, ai_items, subject, grade_band)
```

fake provider 不调用 `generate`。解析失败当作空列表，仍返回定额结果。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_knowledge_quiz.py tests/test_knowledge_quota.py -q`

Expected: PASS。原有 fake 简答测试仍是空 `question`。

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/knowledge_quiz.py backend/tests/test_knowledge_quiz.py
git commit -m "feat(knowledge): 语文英语出题可按定额生成选择和判断"
```

## Task 3: 每日任务接线

**Files:**
- Modify: `backend/app/services/task_gen.py`（`_gen_knowledge` 里调用 `generate_knowledge_questions` 的那一段，约 303–316 行）
- Modify: `backend/tests/test_task_gen.py`（`test_gen_knowledge_content_has_question_fields`，并新增一个 1–2 年级用例）

- [ ] **Step 1: 写失败测试**

`test_gen_knowledge_content_has_question_fields` 里没有 `assert question == ""`，只有注释「fake provider 下 question 为空字符串」。保留现有的字段存在断言，删掉这句过时注释，并在它旁边加上：

```python
    assert p["qtype"] == "true_false"
    assert p["question"].startswith("下面的说法对吗？")
    assert p["grade_mode"] == "exact"
    assert sum(1 for x in content if x.get("qtype") == "short_answer") <= 1
```

`_setup` 里的知识点是「形近字辨析」，没有「妨/防」这种成对字形，fake 下应变成判断题，不能再期望空题干。

再追加。不要用「内容变成判断题」来证明年级传进去了：没配模型时第二档本来就没有模板，1–2 和 5–6 都会落成判断题。用补丁记下实参：

```python
def test_gen_knowledge_chinese_passes_quota_and_grade(monkeypatch):
    db = SessionLocal()
    uid, l1_id = _setup(db)
    lesson = db.get(Lesson, l1_id)
    doc = db.get(PdfDocument, lesson.document_id)
    doc.grade = 1
    db.commit()
    captured = {}

    def fake_gen(db, points, subject, form="short", grade_band="3-4"):
        captured["form"] = form
        captured["subject"] = subject
        captured["grade_band"] = grade_band
        return [{
            "id": p["id"], "content": p["content"], "category": p.get("category", ""),
            "question": "下面的说法对吗？", "answer": "对", "keywords": [],
            "qtype": "true_false", "options": [], "grade_mode": "exact",
        } for p in points]

    monkeypatch.setattr("app.services.knowledge_quiz.generate_knowledge_questions", fake_gen)
    generate_tasks_for_user(db, uid, date.today())
    assert captured["subject"] == "语文"
    assert captured["form"] == "quota"
    assert captured["grade_band"] == "1-2"
    db.close()
```

`_gen_knowledge` 在函数内部才 import `generate_knowledge_questions`，所以补丁打在 `app.services.knowledge_quiz.generate_knowledge_questions` 上。实现前这个测试会得到 `form="short"`、`grade_band="3-4"`。

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_task_gen.py::test_gen_knowledge_content_has_question_fields tests/test_task_gen.py::test_gen_knowledge_chinese_passes_quota_and_grade -q`

Expected: FAIL。前者缺 `qtype`；后者拿到的 `form` 仍是 `short`。

- [ ] **Step 3: 传入定额和年级**

在 `_gen_knowledge` 中，把

```python
    qs = generate_knowledge_questions(db, raw, subject)
```

换成：

```python
    from .lesson_extract import grade_band
    from ..models import PdfDocument
    doc = db.get(PdfDocument, lesson.document_id) if lesson.document_id else None
    band = grade_band(doc.grade if doc else None)
    form = "quota" if subject in ("语文", "英语") else "short"
    qs = generate_knowledge_questions(db, raw, subject, form=form, grade_band=band)
```

写 `Question` 时，`qtype` 列仍为 `"knowledge"`。`extra` 在原有 `keywords`、`content` 上追加（短答旧路径没有这些键时写空值也可以，但数学短答不要因此丢掉原字段）：

```python
            extra=json.dumps({
                "keywords": item.get("keywords") or [],
                "content": item.get("content") or "",
                "qtype_form": item.get("qtype") or "",
                "options": item.get("options") or [],
                "grade_mode": item.get("grade_mode") or "",
            }, ensure_ascii=False),
```

Step 1 的两处测试都在实现前写好。`test_gen_knowledge_chinese_passes_quota_and_grade` 会在未传参时失败，不要挪到实现之后。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_task_gen.py::test_gen_knowledge_content_has_question_fields tests/test_task_gen.py::test_gen_knowledge_chinese_passes_quota_and_grade tests/test_task_gen.py::test_generate_tasks_creates_dictation_and_knowledge_and_is_idempotent -q`

Expected: PASS。

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/task_gen.py backend/tests/test_task_gen.py
git commit -m "feat(tasks): 语文英语每日基础知识走定额出题"
```

## Task 4: 提交判分

**Files:**
- Modify: `backend/app/routers/tasks.py`（`knowledge_review` 循环内现在调用 `grade_knowledge_answer` 的那两行）
- Modify: `backend/tests/test_tasks_router.py`

- [ ] **Step 1: 写失败测试**

在 `test_tasks_router.py` 追加。`_make_knowledge_task` 已支持 `content_extra`：

```python
def test_knowledge_review_choice_is_exact():
    uid = _seed()
    db = SessionLocal()
    kp_id = db.query(KnowledgePoint).first().id
    db.close()
    tid = _make_knowledge_task(uid, kp_id, {
        "qtype": "single_choice",
        "grade_mode": "exact",
        "question": "欣赏的近义词是什么？",
        "answer": "喜欢",
        "options": ["喜欢", "讨厌", "害怕"],
        "keywords": ["喜欢"],
    })
    ok = client.post(f"/api/tasks/{tid}/knowledge-review",
                     json={"user_id": uid, "answers": [{"id": kp_id, "user_answer": "喜欢"}]},
                     headers=_h(uid)).json()
    assert ok["results"][0]["is_correct"] is True


def test_knowledge_review_choice_rejects_partial():
    uid = _seed()
    db = SessionLocal()
    kp_id = db.query(KnowledgePoint).first().id
    db.close()
    tid = _make_knowledge_task(uid, kp_id, {
        "qtype": "single_choice", "grade_mode": "exact",
        "answer": "喜欢", "options": ["喜欢", "讨厌"],
        "keywords": ["喜欢"],
    })
    bad = client.post(f"/api/tasks/{tid}/knowledge-review",
                      json={"user_id": uid, "answers": [{"id": kp_id, "user_answer": "喜"}]},
                      headers=_h(uid)).json()
    assert bad["results"][0]["is_correct"] is False


def test_knowledge_review_true_false_accepts_true():
    uid = _seed()
    db = SessionLocal()
    kp_id = db.query(KnowledgePoint).first().id
    db.close()
    tid = _make_knowledge_task(uid, kp_id, {
        "qtype": "true_false", "grade_mode": "exact", "answer": "对", "keywords": [],
    })
    d = client.post(f"/api/tasks/{tid}/knowledge-review",
                    json={"user_id": uid, "answers": [{"id": kp_id, "user_answer": "true"}]},
                    headers=_h(uid)).json()
    assert d["results"][0]["is_correct"] is True


def test_knowledge_review_exact_short_rejects_partial_english():
    uid = _seed()
    db = SessionLocal()
    kp_id = db.query(KnowledgePoint).first().id
    db.close()
    tid = _make_knowledge_task(uid, kp_id, {
        "qtype": "short_answer", "grade_mode": "exact", "answer": "Museums", "keywords": ["museum"],
    })
    d = client.post(f"/api/tasks/{tid}/knowledge-review",
                    json={"user_id": uid, "answers": [{"id": kp_id, "user_answer": "museum"}]},
                    headers=_h(uid)).json()
    assert d["results"][0]["is_correct"] is False
```

无 `qtype` 的 `test_knowledge_review_grade_records_mastery` 必须继续通过，证明旧题仍走关键词。

- [ ] **Step 2: 运行确认失败**

Run: `cd backend && python -m pytest tests/test_tasks_router.py::test_knowledge_review_exact_short_rejects_partial_english -q`

Expected: FAIL。`museum` 会因关键词 `museum` 被现有判分判对。

- [ ] **Step 3: 按题型分流**

在 `knowledge_review` 里现有 `grade_knowledge_answer` 调用处改为：

```python
        from ..services.knowledge_quota import grade_quota_answer
        graded = grade_quota_answer(user_answer, p)
        if graded is None:
            is_correct, _ = grade_knowledge_answer(
                user_answer, p.get("keywords") or [], p.get("answer") or "", db=db)
        else:
            is_correct = graded
```

`record_attempt` 与 `record_answer` 不动。不要为客观题调用判分模型。

- [ ] **Step 4: 运行确认通过**

Run: `cd backend && python -m pytest tests/test_tasks_router.py -q`

Expected: PASS。旧的关键词用例仍然判对完整答案、判错「不知道」。

- [ ] **Step 5: Commit**

```bash
git add backend/app/routers/tasks.py backend/tests/test_tasks_router.py
git commit -m "feat(tasks): 基础知识按单选判断和全词简答判分"
```

## Task 5: 学生端作答控件

**Files:**
- Modify: `student-app/lib/features/knowledge_review/data/knowledge_repository.dart`
- Modify: `student-app/lib/features/knowledge_review/ui/knowledge_page.dart`
- Create: `student-app/test/features/knowledge_review/knowledge_answer_field_test.dart`

- [ ] **Step 1: 写失败测试**

创建 `student-app/test/features/knowledge_review/knowledge_answer_field_test.dart`：

```dart
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:student_app/features/knowledge_review/ui/knowledge_page.dart';

void main() {
  testWidgets('choice shows options and reports the selected text', (tester) async {
    String picked = '';
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: KnowledgeAnswerField(
          qtype: 'single_choice',
          options: const ['喜欢', '讨厌'],
          value: '',
          onChanged: (v) => picked = v,
        ),
      ),
    ));
    expect(find.text('喜欢'), findsOneWidget);
    await tester.tap(find.text('喜欢'));
    await tester.pump();
    expect(picked, '喜欢');
    expect(find.byType(TextField), findsNothing);
  });

  testWidgets('true false offers two labels', (tester) async {
    String picked = '';
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: KnowledgeAnswerField(
          qtype: 'true_false',
          options: const [],
          value: '',
          onChanged: (v) => picked = v,
        ),
      ),
    ));
    await tester.tap(find.text('对'));
    await tester.pump();
    expect(picked, '对');
  });

  testWidgets('short answer and missing qtype use a text field', (tester) async {
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: KnowledgeAnswerField(
          qtype: '',
          options: const [],
          value: '',
          onChanged: (_) {},
        ),
      ),
    ));
    expect(find.byType(TextField), findsOneWidget);
  });
}
```

- [ ] **Step 2: 运行确认失败**

Run: `cd student-app && flutter test test/features/knowledge_review/knowledge_answer_field_test.dart`

Expected: FAIL，`KnowledgeAnswerField` 未定义。

- [ ] **Step 3: 解析题型并换成控件**

`KnowledgePoint` 增加字段：

```dart
  final String qtype;
  final List<String> options;
```

`fromJson`：

```dart
        qtype: '${j['qtype'] ?? ''}',
        options: [
          if (j['options'] is List)
            for (final o in (j['options'] as List)) '$o',
        ],
```

构造函数补上这两个必填参数。`display` 不变。

在 `knowledge_page.dart` 增加公开控件，替换 `_KnowledgeCard` 里的 `TextField`（仅 `res == null` 时）：

```dart
class KnowledgeAnswerField extends StatelessWidget {
  const KnowledgeAnswerField({
    super.key,
    required this.qtype,
    required this.options,
    required this.value,
    required this.onChanged,
  });

  final String qtype;
  final List<String> options;
  final String value;
  final ValueChanged<String> onChanged;

  @override
  Widget build(BuildContext context) {
    if (qtype == 'single_choice' && options.isNotEmpty) {
      return Column(
        children: [
          for (final opt in options)
            RadioListTile<String>(
              value: opt,
              groupValue: value.isEmpty ? null : value,
              title: Text(opt),
              onChanged: (v) {
                if (v != null) onChanged(v);
              },
            ),
        ],
      );
    }
    if (qtype == 'true_false') {
      return Row(
        children: [
          for (final label in const ['对', '错'])
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: ChoiceChip(
                label: Text(label),
                selected: value == label,
                onSelected: (_) => onChanged(label),
              ),
            ),
        ],
      );
    }
    return TextField(
      decoration: const InputDecoration(hintText: '写下你的回答…', isDense: true, border: OutlineInputBorder()),
      onChanged: onChanged,
    );
  }
}
```

`_KnowledgeCard` 在未判分时改为：

```dart
          KnowledgeAnswerField(
            qtype: point.qtype,
            options: point.options,
            value: input,
            onChanged: onChanged,
          ),
```

提交载荷仍是 `user_answer` 字符串。没有 `qtype` 或单选却没有选项时用输入框。

仓库里若还有手写的 `KnowledgePoint(...)` 构造，补上 `qtype: ''` 和 `options: const []`，让 `flutter test` 能编译。

- [ ] **Step 4: 运行确认通过**

Run: `cd student-app && flutter test test/features/knowledge_review/knowledge_answer_field_test.dart`

Expected: PASS（3 tests）。

- [ ] **Step 5: Commit**

```bash
git add student-app/lib/features/knowledge_review/data/knowledge_repository.dart student-app/lib/features/knowledge_review/ui/knowledge_page.dart student-app/test/features/knowledge_review/knowledge_answer_field_test.dart
git commit -m "feat(student): 基础知识按题型显示选择、判断和简答"
```

## 完成前核对

- [ ] 后端四套测试一起再跑一次（见文首命令），Expected: PASS
- [ ] `flutter test test/features/knowledge_review/knowledge_answer_field_test.dart` PASS
- [ ] 间隔复习 `knowledge_review.py` 仍调用不带 `form` 的 `generate_knowledge_questions`
- [ ] 家长审核页没有被修改
