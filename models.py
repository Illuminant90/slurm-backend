from typing import Annotated
from pydantic import AfterValidator, BaseModel


def is_correct_time(value: str | None) -> str | None:
    if value is None:
        return value
    value_list = value.split(':')
    if len(value_list) != 3:
        raise ValueError('Input time is not correct')
    h, m, s = value_list
    if not h.isdigit() or not m.isdigit() or not s.isdigit():
        raise ValueError('Input time is not correct')
    if int(m) > 59 or int(s) > 59:
        raise ValueError('Input time is not correct')
    return value  


class JobRequest(BaseModel):
    python_code: str
    time_limit: Annotated[str | None, AfterValidator(is_correct_time)] = None  # Если None, то передаем 0 - не ограниченное время выполнения


class JobResponse(BaseModel):
    job_id: str  #Обязательное Идентификатор Slurm
    job_name: str  #Обязательное Название задания
    status: str  #Обязательное Состояние
    time_limit: str  #Обязательное Ограничение времени
    time_left: str | None = None  #Необязательное Оставшееся время
    reason_or_nodes: str | None = None  #Необязательное Причина ожидания или вычислительный узел