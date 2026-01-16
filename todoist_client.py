"""
Клиент для работы с Todoist API (опциональная интеграция).
Если API токен не настроен, все функции возвращают None без ошибок.
"""

import requests
import logging

logger = logging.getLogger(__name__)

TODOIST_API_URL = "https://api.todoist.com/rest/v2"


class TodoistClient:
    """Клиент для взаимодействия с Todoist API."""
    
    def __init__(self, api_token: str = None):
        """
        Инициализация клиента.
        
        Args:
            api_token: API токен Todoist. Если None, клиент будет неактивен.
        """
        self.api_token = api_token
        self.is_enabled = bool(api_token and api_token.strip())
        
        if self.is_enabled:
            self.headers = {
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/json"
            }
            logger.info("Todoist клиент инициализирован (интеграция включена)")
        else:
            self.headers = None
            logger.debug("Todoist клиент не инициализирован (API токен не настроен)")
    
    def create_task(self, content: str, project_id: str = None, due_string: str = None, 
                   priority: int = 1, labels: list = None, parent_id: str = None) -> dict:
        """
        Создает задачу в Todoist.
        
        Args:
            content: Текст задачи
            project_id: ID проекта (опционально)
            due_string: Дата выполнения (например, "today", "tomorrow", "2024-01-15")
            priority: Приоритет (1-4, где 4 - самый высокий)
            labels: Список меток (опционально)
            parent_id: ID родительской задачи (для создания подзадачи)
        
        Returns:
            dict: Созданная задача или None при ошибке/отключении
        """
        if not self.is_enabled:
            logger.debug("Todoist: клиент не активен, задача не создана")
            return None
        
        url = f"{TODOIST_API_URL}/tasks"
        data = {
            "content": content,
            "priority": priority
        }
        
        if project_id:
            data["project_id"] = project_id
        if due_string:
            data["due_string"] = due_string
        if labels:
            data["label_ids"] = labels
        if parent_id:
            data["parent_id"] = parent_id
        
        try:
            response = requests.post(url, json=data, headers=self.headers, timeout=10)
            response.raise_for_status()
            task = response.json()
            logger.info(f"Todoist: задача создана успешно, ID: {task.get('id')}")
            return task
        except requests.exceptions.RequestException as e:
            logger.error(f"Todoist: ошибка при создании задачи: {e}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"Todoist: ответ сервера: {e.response.text}")
            return None
    
    def get_projects(self) -> list:
        """Получает список всех проектов."""
        if not self.is_enabled:
            return []
        
        url = f"{TODOIST_API_URL}/projects"
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Todoist: ошибка при получении проектов: {e}")
            return []
    
    def get_project_by_name(self, name: str) -> dict:
        """Находит проект по имени."""
        projects = self.get_projects()
        for project in projects:
            if project.get("name") == name:
                return project
        return None
    
    def create_project(self, name: str) -> dict:
        """
        Создает проект в Todoist.
        
        Args:
            name: Название проекта
        
        Returns:
            dict: Созданный проект или None при ошибке/отключении
        """
        if not self.is_enabled:
            logger.debug("Todoist: клиент не активен, проект не создан")
            return None
        
        url = f"{TODOIST_API_URL}/projects"
        data = {"name": name}
        
        try:
            response = requests.post(url, json=data, headers=self.headers, timeout=10)
            response.raise_for_status()
            project = response.json()
            logger.info(f"Todoist: проект создан успешно, ID: {project.get('id')}, название: {name}")
            return project
        except requests.exceptions.RequestException as e:
            logger.error(f"Todoist: ошибка при создании проекта: {e}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"Todoist: ответ сервера: {e.response.text}")
            return None
    
    def get_tasks(self, project_id: str = None) -> list:
        """
        Получает список задач.
        
        Args:
            project_id: ID проекта (опционально). Если указан, возвращает задачи только этого проекта.
        
        Returns:
            list: Список задач или пустой список при ошибке/отключении
        """
        if not self.is_enabled:
            return []
        
        url = f"{TODOIST_API_URL}/tasks"
        params = {}
        if project_id:
            params["project_id"] = project_id
        
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Todoist: ошибка при получении задач: {e}")
            return []
    
    def get_task_by_content(self, content: str, project_id: str = None) -> dict:
        """
        Находит задачу по содержимому (названию).
        
        Args:
            content: Текст задачи для поиска
            project_id: ID проекта (опционально, для ограничения поиска)
        
        Returns:
            dict: Найденная задача или None
        """
        if not self.is_enabled:
            return None
        
        tasks = self.get_tasks(project_id=project_id)
        for task in tasks:
            if task.get("content") == content:
                return task
        return None
    
    def get_task(self, task_id: str) -> dict:
        """
        Получает задачу по ID.
        
        Args:
            task_id: ID задачи
        
        Returns:
            dict: Задача или None при ошибке/отключении
        """
        if not self.is_enabled:
            return None
        
        url = f"{TODOIST_API_URL}/tasks/{task_id}"
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Todoist: ошибка при получении задачи: {e}")
            return None
    
    def update_task(self, task_id: str, content: str = None, priority: int = None,
                    due_string: str = None, completed: bool = None, labels: list = None) -> dict:
        """
        Обновляет задачу.
        
        Args:
            task_id: ID задачи
            content: Новый текст задачи (опционально)
            priority: Новый приоритет (опционально)
            due_string: Новая дата выполнения (опционально)
            completed: Завершена ли задача (опционально)
            labels: Новый список меток (опционально)
        
        Returns:
            dict: Обновленная задача или None при ошибке/отключении
        """
        if not self.is_enabled:
            return None
        
        url = f"{TODOIST_API_URL}/tasks/{task_id}"
        data = {}
        if content:
            data["content"] = content
        if priority:
            data["priority"] = priority
        if due_string:
            data["due_string"] = due_string
        if completed is not None:
            data["completed"] = completed
        if labels:
            data["label_ids"] = labels
        
        try:
            response = requests.post(url, json=data, headers=self.headers, timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Todoist: ошибка при обновлении задачи: {e}")
            return None
    
    def complete_task(self, task_id: str) -> bool:
        """
        Завершает задачу.
        
        Args:
            task_id: ID задачи
        
        Returns:
            bool: True если задача завершена успешно, False в противном случае
        """
        if not self.is_enabled:
            return False
        
        url = f"{TODOIST_API_URL}/tasks/{task_id}/close"
        try:
            response = requests.post(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            logger.info(f"Todoist: задача {task_id} завершена")
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"Todoist: ошибка при завершении задачи: {e}")
            return False
    
    def delete_task(self, task_id: str) -> bool:
        """
        Удаляет задачу.
        
        Args:
            task_id: ID задачи
        
        Returns:
            bool: True если задача удалена успешно, False в противном случае
        """
        if not self.is_enabled:
            return False
        
        url = f"{TODOIST_API_URL}/tasks/{task_id}"
        try:
            response = requests.delete(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            logger.info(f"Todoist: задача {task_id} удалена")
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"Todoist: ошибка при удалении задачи: {e}")
            return False
    
    def get_labels(self) -> list:
        """
        Получает список всех меток.
        
        Returns:
            list: Список меток или пустой список при ошибке/отключении
        """
        if not self.is_enabled:
            return []
        
        url = f"{TODOIST_API_URL}/labels"
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Todoist: ошибка при получении меток: {e}")
            return []
    
    def get_label_by_name(self, name: str) -> dict:
        """
        Находит метку по имени.
        
        Args:
            name: Название метки
        
        Returns:
            dict: Метка или None если не найдена
        """
        labels = self.get_labels()
        for label in labels:
            if label.get("name") == name:
                return label
        return None


def create_todoist_task_from_decision(todoist_client: TodoistClient, task_description: str, 
                                     decision: dict) -> bool:
    """
    Создает задачу в Todoist на основе решения бота.
    
    Args:
        todoist_client: Экземпляр TodoistClient (может быть None)
        task_description: Описание задачи пользователя
        decision: Результат принятия решения
        
    Returns:
        bool: True если задача создана успешно, False в противном случае
    """
    if not todoist_client or not todoist_client.is_enabled:
        return False
    
    # Не создаём задачи для решений "delete" или "emotion_work"
    if decision.get("decision") in {"delete", "emotion_work"}:
        logger.debug(f"Todoist: пропущено создание задачи для решения '{decision.get('decision')}'")
        return False
    
    # Формируем контент задачи с учетом решения
    decision_emoji = {
        "keep": "✅",
        "adjust": "🔧",
        "delete": "❌",
        "emotion_work": "🧘"
    }
    
    recommendation_text = {
        "simplify": " (Упростить)",
        "postpone": " (Перенести)",
        "delegate": " (Делегировать)"
    }
    
    emoji = decision_emoji.get(decision.get("decision"), "📋")
    recommendation = decision.get("recommendation")
    rec_text = recommendation_text.get(recommendation, "") if recommendation else ""
    
    content = f"{emoji} {task_description}{rec_text}"
    
    # Определяем приоритет на основе решения
    priority_map = {
        "keep": 3,  # Высокий приоритет
        "adjust": 2,  # Средний
        "delete": 1,  # Низкий (не создаётся)
        "emotion_work": 2  # Средний (не создаётся)
    }
    priority = priority_map.get(decision.get("decision"), 1)
    
    # Создаем задачу
    task = todoist_client.create_task(
        content=content,
        priority=priority
    )
    
    return task is not None
