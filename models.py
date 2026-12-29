from typing import Annotated

from pydantic import AfterValidator, BaseModel


def is_correct_time(value: str | None) -> str | None:
    """
    Проверяет формат ограничения времени HH:MM:SS.

    Часы могут быть произвольной длины.
    Минуты и секунды должны находиться в диапазоне от 0 до 59.
    None означает отсутствие ограничения времени.
    """

    # Если ограничение времени не задано, возвращаем None.
    if value is None:
        return value

    # Разделяем строку на часы, минуты и секунды.
    value_list = value.split(":")

    if len(value_list) != 3:
        raise ValueError("Input time is not correct")

    h, m, s = value_list

    # Проверяем, что все три значения состоят из цифр.
    if not h.isdigit() or not m.isdigit() or not s.isdigit():
        raise ValueError("Input time is not correct")

    # Минуты и секунды не могут превышать 59.
    if int(m) > 59 or int(s) > 59:
        raise ValueError("Input time is not correct")

    return value


class JobRequest(BaseModel):
    """Модель входных данных для создания задания."""

    python_code: str
    # Python-код, который необходимо выполнить на вычислительном узле.

    time_limit: Annotated[
        str | None,
        AfterValidator(is_correct_time),
    ] = None
    # Ограничение времени в формате HH:MM:SS.
    # None означает отсутствие ограничения времени.


class JobResponse(BaseModel):
    """Модель ответа Backend с информацией о задании."""

    job_id: str
    # Обязательный идентификатор задания, полученный от Slurm.

    job_name: str
    # Обязательное имя задания.

    status: str
    # Обязательное состояние задания.

    time_limit: str
    # Обязательное ограничение времени выполнения.

    time_left: str | None = None
    # Оставшееся время выполнения. None, если задание не выполняется.

    reason_or_nodes: str | None = None
    # Причина ожидания задания или имя вычислительного узла.