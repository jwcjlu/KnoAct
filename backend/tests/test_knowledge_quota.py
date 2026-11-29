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