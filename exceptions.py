
class APIRequestError(Exception):
    """Не удалось получить ответ от API."""


class TokensAbsenceError(Exception):
    """Отсутствуют обязательные переменные окружения."""


class UnknownStatusError(Exception):
    """Неожиданный статус домашней работы."""
