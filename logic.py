"""
Логика принятия решений для задач на основе ответов пользователя.
"""


def make_decision(answers: dict) -> dict:
    """
    Принимает решение на основе ответов пользователя.
    
    Args:
        answers: Словарь с ответами пользователя:
            - source: str - "want" | "duty" | "cant_say_no" | "norms" | "must" | "routine"
            - consequences: str - "high" | "low" | "guilt_only"
            - goals: str - "direct" | "indirect" | "none"
            - energy: str - "ok" | "doubt" | "no"
            - time: str - "yes" | "probably_no"
            - feeling: str - "calm" | "light_stress" | "strong_pressure"
            - rest_type: str - "rest" | "not_rest" (опционально)
            - rest_result: str - "rested" | "not_rested" (опционально)
    
    Returns:
        dict: {
            "decision": "keep" | "adjust" | "delete" | "emotion_work",
            "message": str - готовый текст для пользователя,
            "recommendation": None | "simplify" | "postpone" | "delegate"
        }
    """
    source = answers.get("source")
    consequences = answers.get("consequences")
    goals = answers.get("goals")
    energy = answers.get("energy")
    time = answers.get("time")
    feeling = answers.get("feeling")
    rest_type = answers.get("rest_type")
    rest_result = answers.get("rest_result")
    
    # Создание флагов (позитивные индикаторы)
    is_source_want = source in {"want", "duty"}
    has_real_consequences = consequences == "high"
    in_focus = goals == "direct"
    energy_ok = energy == "ok"
    no_strong_pressure = feeling != "strong_pressure"
    is_routine = source == "routine"
    is_restful = rest_type == "rest" and rest_result == "rested"
    
    # Создание флагов (негативные индикаторы)
    minimal_consequences = consequences in {"low", "guilt_only"}
    weak_goal_link = goals in {"indirect", "none"}
    energy_too_high = energy in {"doubt", "no"}
    low_3m_importance = time == "probably_no"
    light_tension = feeling == "light_stress"
    is_not_restful = rest_type == "rest" and rest_result == "not_rested"
    
    must_source = source in {"must", "norms", "cant_say_no"}
    almost_no_consequences = consequences in {"low", "guilt_only"}
    not_in_goals = goals == "none"
    strong_pressure = feeling == "strong_pressure"
    
    # Порядок принятия решения
    
    # 0️⃣ Качественный отдых (самый высокий приоритет)
    if is_restful:
        return {
            "decision": "keep",
            "message": "Это дело даёт тебе качественный отдых и восстановление. Это важная часть заботы о себе - оставь его в своей жизни.",
            "recommendation": None
        }
    
    # 0.5️⃣ Отдых, который не восстанавливает
    if is_not_restful:
        return {
            "decision": "adjust",
            "message": "Это дело позиционируется как отдых, но не даёт тебе восстановления. Возможно, стоит пересмотреть формат отдыха или найти альтернативу, которая действительно восстанавливает.",
            "recommendation": "simplify"
        }
    
    # 1️⃣ Бытовые дела / рутина
    if is_routine:
        # Рутина необходима, но можно оптимизировать частоту и формат
        if energy_too_high:
            return {
                "decision": "adjust",
                "message": "Это бытовое дело необходимо, но требует слишком много энергии. Рекомендуется упростить процесс или делать его реже, но регулярно.",
                "recommendation": "simplify"
            }
        elif low_3m_importance and minimal_consequences:
            return {
                "decision": "adjust",
                "message": "Это бытовое дело можно делать реже или перенести на более удобное время. Рутину стоит оптимизировать, чтобы она не отнимала слишком много ресурсов.",
                "recommendation": "postpone"
            }
        else:
            return {
                "decision": "keep",
                "message": "Это обычная бытовая рутина, необходимая для поддержания порядка. Оставь её в своей жизни, но старайся делать регулярно и без лишнего напряжения.",
                "recommendation": None
            }
    
    # 4️⃣ Работа с эмоциями (высший приоритет)
    if strong_pressure and (
        (minimal_consequences and weak_goal_link and low_3m_importance) or
        (minimal_consequences and not_in_goals and must_source)
    ):
        return {
            "decision": "emotion_work",
            "message": "Похоже, это дело держится не на необходимости, а на эмоциональном напряжении. Рекомендуется сначала прийти в спокойное состояние, и тогда появится ясность, что с ним делать дальше.",
            "recommendation": None
        }
    
    # 3️⃣ Удалить
    delete_conditions = [
        must_source,
        almost_no_consequences,
        not_in_goals,
        energy_too_high,
        low_3m_importance
    ]
    if sum(delete_conditions) >= 2:
        return {
            "decision": "delete",
            "message": "Это дело не даёт ценности и создаёт лишнюю нагрузку. Его можно спокойно удалить.",
            "recommendation": None
        }
    
    # 1️⃣ Оставить
    keep_conditions = [
        is_source_want,
        has_real_consequences,
        in_focus,
        energy_ok,
        no_strong_pressure
    ]
    if sum(keep_conditions) >= 2:
        return {
            "decision": "keep",
            "message": "Это дело поддерживает твою жизнь и текущий фокус. Его стоит оставить.",
            "recommendation": None
        }
    
    # 2️⃣ Упростить / снизить / перенести / делегировать (по умолчанию)
    base_message = "Это дело не критичное и не требует немедленного внимания. Его можно упростить, снизить приоритет, перенести или делегировать."
    
    # Определение рекомендации
    recommendation = None
    additional_message = ""
    
    # simplify - если дело полезное, но требует слишком много энергии
    is_useful = in_focus or goals == "indirect"
    if is_useful and energy_too_high:
        recommendation = "simplify"
        additional_message = " Рекомендуется упростить формат этого дела, чтобы результат был сопоставим усилиям."
    # postpone - если дело полезное, но не важно в ближайшее время
    elif is_useful and low_3m_importance:
        recommendation = "postpone"
        additional_message = " Рекомендуется перенести это дело на более подходящее время."
    # delegate - если энергии не хватает, но последствия есть (не только вина)
    elif energy_too_high and consequences != "guilt_only":
        recommendation = "delegate"
        additional_message = " Рекомендуется делегировать это дело тому, кому оно ближе по задачам."
    
    return {
        "decision": "adjust",
        "message": base_message + additional_message,
        "recommendation": recommendation
    }
