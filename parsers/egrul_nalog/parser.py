from parsers.base import BaseParser, InputType
from parsers.egrul_nalog.exceptions import InvalidInputError


class EgrulNalogParser(BaseParser):
    KEY = "egrul_nalog"
    DESCRIPTION = "Парсер сведений ЕГРЮЛ с сайта egrul.nalog.ru"
    SUPPORTED_INPUT_TYPES = [InputType.INN, InputType.COMPANY_NAME]

    def __init__(self, exact_search: bool = True, region: list[str] | None = None):
        self.exact_search = exact_search
        self.region = region

    def can_handle(self, input_type: InputType, value: str) -> bool:
        if input_type not in self.SUPPORTED_INPUT_TYPES:
            return False

        if input_type == InputType.INN:
            if not (value.isdigit() and len(value) in (10, 12)):
                raise InvalidInputError(f"Некорректный ИНН: {value!r}")
            return True

        if input_type == InputType.COMPANY_NAME:
            if not value or not value.strip():
                raise InvalidInputError("Название компании не может быть пустым")
            return True

        return True

    def parse(self, input_data):
        # TODO: проставить статус TaskStatus.PROCESSING в Celery (через оркестратор или колбэк).
        pass

    def _save_result(self, task_id, input_data, data, from_cache):
        # TODO: работа с БД и этап сохранения данных
        pass