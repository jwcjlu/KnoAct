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