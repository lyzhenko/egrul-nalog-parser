class InvalidInputError(Exception):
    """Входные данные не подходят по формату (некорректный ИНН, пустое название)"""


class NetworkError(Exception):
    """Сайт ФНС недоступен или истекло время ожидания."""


class EgrulApiUnavailableError(Exception):
    """Внутреннее API сайта недоступно, не обнаружено или вернуло неожиданный ответ"""


class CaptchaRequiredError(Exception):
    """Сайт запросил прохождение капчи"""


class ParseStructureError(Exception):
    """Структура страницы изменилась настолько, что автоматический разбор невозможен"""
