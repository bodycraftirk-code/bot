"""
Юнит-тесты для функции make_decision.
Для запуска: pytest test_logic.py
"""

import pytest
from logic import make_decision


def test_emotion_work_strong_pressure_and_weak_reasons():
    """Тест: Сильное давление, мало последствий, не связано с целями → emotion_work."""
    answers = {
        "source": "must",
        "consequences": "low",
        "goals": "none",
        "energy": "ok",
        "time": "probably_no",
        "feeling": "strong_pressure"
    }
    result = make_decision(answers)
    
    assert result["decision"] == "emotion_work"
    assert "эмоциональном напряжении" in result["message"].lower()
    assert result["recommendation"] is None


def test_emotion_work_contradiction():
    """Тест: Противоречие - minimal_consequences, not_in_goals, must_source + strong_pressure."""
    answers = {
        "source": "norms",
        "consequences": "guilt_only",
        "goals": "none",
        "energy": "doubt",
        "time": "yes",
        "feeling": "strong_pressure"
    }
    result = make_decision(answers)
    
    assert result["decision"] == "emotion_work"
    assert result["recommendation"] is None


def test_keep_positive_case():
    """Тест: «Хочу», есть последствия, связано с фокусом, энергия ок → keep."""
    answers = {
        "source": "want",
        "consequences": "high",
        "goals": "direct",
        "energy": "ok",
        "time": "yes",
        "feeling": "calm"
    }
    result = make_decision(answers)
    
    assert result["decision"] == "keep"
    assert "стоит оставить" in result["message"].lower()
    assert result["recommendation"] is None


def test_keep_duty_with_consequences():
    """Тест: Добровольная обязанность с последствиями → keep."""
    answers = {
        "source": "duty",
        "consequences": "high",
        "goals": "indirect",
        "energy": "ok",
        "time": "yes",
        "feeling": "light_stress"
    }
    result = make_decision(answers)
    
    assert result["decision"] == "keep"
    assert "стоит оставить" in result["message"].lower()


def test_delete_multiple_conditions():
    """Тест: Источник «надо», почти нет последствий, не связано с целями, энергии не хватает → delete."""
    answers = {
        "source": "must",
        "consequences": "low",
        "goals": "none",
        "energy": "no",
        "time": "probably_no",
        "feeling": "light_stress"
    }
    result = make_decision(answers)
    
    assert result["decision"] == "delete"
    assert "удалить" in result["message"].lower()
    assert result["recommendation"] is None


def test_delete_cant_say_no():
    """Тест: Не смог отказать, нет последствий, не в целях → delete."""
    answers = {
        "source": "cant_say_no",
        "consequences": "guilt_only",
        "goals": "none",
        "energy": "doubt",
        "time": "probably_no",
        "feeling": "calm"
    }
    result = make_decision(answers)
    
    assert result["decision"] == "delete"


def test_adjust_simplify():
    """Тест: Полезное, но тяжёлое → adjust с рекомендацией simplify."""
    answers = {
        "source": "want",
        "consequences": "low",
        "goals": "direct",  # Полезное дело
        "energy": "no",      # Тяжёлое
        "time": "yes",
        "feeling": "calm"
    }
    result = make_decision(answers)
    
    assert result["decision"] == "adjust"
    assert result["recommendation"] == "simplify"
    assert "упростить" in result["message"].lower()


def test_adjust_postpone():
    """Тест: Полезное, но не важно в ближайшее время → adjust с рекомендацией postpone."""
    answers = {
        "source": "duty",
        "consequences": "low",
        "goals": "indirect",  # Полезное дело
        "energy": "ok",
        "time": "probably_no",  # Не важно в ближайшее время
        "feeling": "calm"
    }
    result = make_decision(answers)
    
    assert result["decision"] == "adjust"
    assert result["recommendation"] == "postpone"
    assert "перенести" in result["message"].lower()


def test_adjust_delegate():
    """Тест: Энергии не хватает, но есть последствия → adjust с рекомендацией delegate."""
    answers = {
        "source": "want",
        "consequences": "high",  # Есть последствия
        "goals": "none",
        "energy": "doubt",        # Не хватает энергии
        "time": "yes",
        "feeling": "calm"
    }
    result = make_decision(answers)
    
    assert result["decision"] == "adjust"
    assert result["recommendation"] == "delegate"
    assert "делегировать" in result["message"].lower()


def test_adjust_default():
    """Тест: Ни одно условие не выполнено → adjust без специфической рекомендации."""
    answers = {
        "source": "want",
        "consequences": "low",
        "goals": "none",
        "energy": "ok",
        "time": "yes",
        "feeling": "light_stress"
    }
    result = make_decision(answers)
    
    assert result["decision"] == "adjust"
    # Может быть любая рекомендация или None


def test_priority_emotion_over_delete():
    """Тест: Приоритет emotion_work над delete при сильном давлении."""
    answers = {
        "source": "must",
        "consequences": "low",
        "goals": "none",
        "energy": "no",
        "time": "probably_no",
        "feeling": "strong_pressure"  # Это должно триггерить emotion_work
    }
    result = make_decision(answers)
    
    assert result["decision"] == "emotion_work"


def test_priority_delete_over_keep():
    """Тест: Приоритет delete над keep при достаточных условиях."""
    answers = {
        "source": "norms",
        "consequences": "guilt_only",
        "goals": "none",
        "energy": "no",
        "time": "probably_no",
        "feeling": "calm"
    }
    result = make_decision(answers)
    
    # Должно быть delete (2+ условия выполнено), а не keep
    assert result["decision"] == "delete"


def test_keep_with_minimal_conditions():
    """Тест: Keep при минимальных 2 условиях."""
    answers = {
        "source": "want",        # +1
        "consequences": "high",   # +1
        "goals": "none",          # -1
        "energy": "no",           # -1
        "time": "yes",
        "feeling": "strong_pressure"  # -1
    }
    result = make_decision(answers)
    
    # is_source_want и has_real_consequences = 2 условия, должно быть keep
    assert result["decision"] == "keep"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
