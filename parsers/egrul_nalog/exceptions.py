class InvalidInputError(Exception):
    """Входные данные не подходят по формату (некорректный ИНН, пустое название и т.д.)."""


class EgrulApiUnavailableError(Exception):
    """Внутреннее API сайта недоступно, не обнаружено или вернуло неожиданный ответ."""


class CaptchaRequiredError(Exception):
    """Сайт запросил прохождение капчи."""


class ParseStructureError(Exception):
    """Структура страницы/ответа изменилась настолько, что автоматический разбор невозможен."""
