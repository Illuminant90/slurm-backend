# Slurm Backend

Backend-приложение на FastAPI для отправки Python-заданий в вычислительный кластер Slurm и получения результатов их выполнения.

## Архитектура

- **FastAPI** — HTTP API.
- **PostgreSQL 18** — хранение идентификаторов заданий и рабочих директорий.
- **SQLAlchemy 2** — взаимодействие с базой данных.
- **Paramiko** — SSH-подключение к хосту Slurm и передача файлов.
- **Slurm** — планирование и выполнение вычислений.

## Схема запуска задания

```mermaid
sequenceDiagram
    participant Client as Клиент
    participant API as FastAPI Backend
    participant DB as PostgreSQL
    participant Host as Slurm Host
    participant Slurm as Slurm Controller
    participant Node as Compute Node

    Client->>API: POST /jobs (Python code, time_limit)
    API->>Host: SSH: создать рабочую директорию
    API->>Host: SFTP: передать calculation.py и job.sh
    API->>Slurm: sbatch job.sh
    Slurm-->>API: job_id
    API->>DB: Сохранить job_id и work_dir
    API-->>Client: JobResponse

    Slurm->>Node: Запустить job.sh
    Node->>Node: Выполнить calculation.py
    Node->>Node: Записать output.txt и job.exit

    Client->>API: GET /jobs/{job_id}/result
    API->>DB: Получить work_dir
    API->>Host: Прочитать результат
    API-->>Client: Результат выполнения
```

## Требования

- Python 3.13
- uv
- Docker
- PostgreSQL 18
- SSH-доступ к хосту Slurm
- Slurm-кластер с общим каталогом для controller и compute

## Настройка Backend

Установить зависимости:

```bash
uv sync
```

Создать `.env` в корне проекта:

```dotenv
POSTGRES_USER=slurm_user
POSTGRES_PASSWORD=your_password
POSTGRES_DB=slurm_backend

SLURM_HOST=your-slurm-host
SLURM_USER=your-ssh-user
SLURM_SSH_KEY=/path/to/private/ssh/key
SLURM_JOBS_DIR=/path/to/slurm/jobs
SLURM_CONTAINER=slurm-controller
```

Запустить PostgreSQL 18:

```bash
docker volume create slurm-postgres-data

docker run -d \
  --name slurm-postgres \
  --env-file .env \
  -p 5432:5432 \
  -v slurm-postgres-data:/var/lib/postgresql \
  postgres:18
```

Запустить Backend:

```bash
uv run uvicorn main:app --reload
```

Документация API доступна по адресу:

`http://127.0.0.1:8000/docs`

## Настройка Slurm-хоста

На хосте с Docker должен быть запущен Slurm-кластер.

Для передачи заданий используется SSH-аутентификация по ключу. Пользователь SSH должен иметь возможность выполнять Docker-команды через `sudo` без интерактивного ввода пароля.

Каталог заданий должен быть общим для controller и compute. В текущей конфигурации каталог хоста монтируется в оба контейнера:

`/home/nobara-user/slurm-cluster/jobs` → `/shared/jobs`

Вычислительный образ должен содержать Python 3.

## API

### POST /jobs

Отправляет Python-код на выполнение в Slurm.

Пример запроса:

```json
{
  "python_code": "print('Hello from Slurm!')",
  "time_limit": "00:02:00"
}
```

`time_limit` — необязательный лимит времени в формате `HH:MM:SS`.

### GET /jobs

Возвращает активные задания, зарегистрированные этим Backend.

Для получения информации используется `squeue`. В списке сначала отображаются выполняющиеся задания, затем ожидающие запуска.

### GET /jobs/{job_id}/result

Возвращает содержимое `output.txt` для указанного задания.

Возможные ответы:

- `200` — результат доступен.
- `404` — задание не найдено или отсутствует файл результата.
- `409` — задание ещё не завершено.
- `500` — задание завершилось с ошибкой.
- `502` — ошибка взаимодействия со Slurm-хостом.

## Ограничения текущей реализации

- Используется Slurm 26.11.1 вместо версии 20.11, указанной в исходном задании.
- Slurm accounting storage не настроен. История завершённых заданий через `sacct` недоступна.
- Код завершения задания записывается в `job.exit` самим скриптом задания.
- Если задание принудительно завершено до записи `job.exit` (например, по лимиту времени), текущая реализация не всегда сможет определить его конечное состояние.
- Настройки SSH и Docker sudo предназначены для тестового окружения, а не для production.
- Общий каталог имеет упрощённые права доступа. Для production необходимо настроить отдельного пользователя и права на каталоги.
