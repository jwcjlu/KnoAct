"""知识点主动复习：知识点→简答题出题 + 混合判分（规则优先，AI 兜底）。"""
import json

from sqlalchemy.orm import Session

from .ai import get_provider

# 规则判分关键词命中阈值（与 mastery.grade_answer 的 open 题型一致）
_HIT_THRESHOLD = 0.6


def generate_knowledge_questions(db: Session, points: list[dict], subject: str,
                                 form: str = "short", grade_band: str = "3-4") -> list[dict]:
    """把知识点列表转成简答题，返回 [{id, content, category, question, answer, keywords}]。

    fake provider / 异常回退：question 为空字符串，answer 空，keywords 空。
    """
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

    provider = get_provider(db)
    if provider.name == "fake":
        return [{"id": p.get("id"), "content": p.get("content", ""),
                 "category": p.get("category", ""), "question": "",
                 "answer": "", "keywords": []} for p in points]
    prompt = (
        "针对下面每个知识点出一道简答题，让孩子凭记忆作答，检验是否真正掌握。\n"
        "知识点列表（JSON，含 id / content / category）：\n"
        f"{json.dumps(points, ensure_ascii=False)}\n"
        '只返回 JSON：{"questions":[{"id":知识点id,"question":"问题","answer":"标准答案",'
        '"keywords":["判分关键词1","关键词2"]}]}。keywords 是判断孩子答对所需的关键词，3~5 个。'
    )
    try:
        raw = provider.generate(prompt=prompt, system="你是出题老师。", json_mode=True)
        data = json.loads(raw)
        qmap = {q.get("id"): q for q in (data.get("questions") or [])}
    except Exception:
        qmap = {}
    out = []
    for p in points:
        q = qmap.get(p.get("id"), {})
        out.append({
            "id": p.get("id"), "content": p.get("content", ""),
            "category": p.get("category", ""),
            "question": (q.get("question") or "").strip(),
            "answer": (q.get("answer") or "").strip(),
            "keywords": [k.strip() for k in (q.get("keywords") or []) if k.strip()],
        })
    return out


def _hit_rate(user_answer: str, keywords: list[str]) -> float:
    if not keywords:
        return 0.0
    matched = sum(1 for kw in keywords if kw in user_answer)
    return matched / len(keywords)


def _ai_grade(db: Session, user_answer: str, answer: str) -> bool:
    provider = get_provider(db)
    if provider.name == "fake":
        return False
    try:
        raw = provider.generate(
            prompt=f"孩子的答案是「{user_answer}」，标准答案是「{answer}」。孩子答对了吗？只返回 true 或 false。",
            system="你是判分老师。", json_mode=False)
        return raw.strip().lower().startswith("true")
    except Exception:
        return False


def _norm_text(s: str) -> str:
    """归一化空白与中英文引号，便于标准答案原样比对。"""
    t = (s or "").strip()
    for a, b in (("\u201c", '"'), ("\u201d", '"'), ("\u2018", "'"), ("\u2019", "'"),
                 ("\u3000", " "), ("\r\n", "\n"), ("\r", "\n")):
        t = t.replace(a, b)
    return " ".join(t.split())


def grade_knowledge_answer(user_answer: str, keywords: list[str], answer: str,
                           db: Session | None = None) -> tuple[bool, bool]:
    """混合判分。返回 (is_correct, used_ai)。

    - 与标准答案归一化后完全一致 → 判对（避免关键词拼盘导致误杀）
    - 关键词命中 >= 阈值 → 判对（规则）
    - 空答案或关键词全不命中 → 判错（规则）
    - 中间态（0 < 命中 < 阈值）→ AI 兜底（db 提供时）
    """
    ua = (user_answer or "").strip()
    if not ua:
        return False, False
    std = (answer or "").strip()
    if std and _norm_text(ua) == _norm_text(std):
        return True, False
    rate = _hit_rate(ua, keywords)
    if rate >= _HIT_THRESHOLD:
        return True, False
    if rate == 0.0:
        return False, False
    if db is not None:
        return _ai_grade(db, ua, answer), True
    return False, False
