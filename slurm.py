import os
import shlex
import uuid

import paramiko
from dotenv import load_dotenv


# Загружаем настройки подключения из файла .env.
load_dotenv()

SLURM_HOST = os.getenv("SLURM_HOST")
SLURM_USER = os.getenv("SLURM_USER")
SLURM_SSH_KEY = os.getenv("SLURM_SSH_KEY")
SLURM_JOBS_DIR = os.getenv("SLURM_JOBS_DIR")
SLURM_CONTAINER = os.getenv("SLURM_CONTAINER")


def connect_ssh() -> paramiko.SSHClient:
    """Создаёт SSH-подключение к компьютеру, на котором работает Slurm."""

    ssh = paramiko.SSHClient()

    # Автоматически принимаем ключ SSH-сервера при первом подключении.
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    ssh.connect(
        hostname=SLURM_HOST,
        username=SLURM_USER,
        key_filename=SLURM_SSH_KEY,
        look_for_keys=False,
        allow_agent=False,
        timeout=10,
    )

    return ssh


def run_remote_command(ssh: paramiko.SSHClient, command: str) -> str:
    """Выполняет команду на удалённом компьютере и возвращает её вывод."""

    stdin, stdout, stderr = ssh.exec_command(command)

    # Получаем код завершения удалённой команды.
    exit_code = stdout.channel.recv_exit_status()

    output = stdout.read().decode().strip()
    error = stderr.read().decode().strip()

    # Ненулевой код завершения означает, что команда выполнилась с ошибкой.
    if exit_code != 0:
        raise RuntimeError(
            error or output or f"Remote command failed: {exit_code}"
        )

    return output


def submit_job(
    python_code: str,
    time_limit: str | None = None,
) -> dict[str, str]:
    """
    Создаёт рабочую директорию, загружает файлы задания
    и отправляет его на выполнение в Slurm.
    """

    # UUID обеспечивает уникальность рабочей директории каждого задания.
    job_dir = str(uuid.uuid4())

    # Путь к директории на компьютере с Slurm.
    remote_dir = f"{SLURM_JOBS_DIR}/{job_dir}"

    # Тот же каталог внутри Docker-контейнеров Slurm.
    container_dir = f"/shared/jobs/{job_dir}"

    ssh = connect_ssh()

    try:
        # Создаём рабочую директорию на удалённом компьютере.
        run_remote_command(
            ssh,
            f"mkdir -p {shlex.quote(remote_dir)}",
        )

        # Формируем содержимое Python-файла с заданием.
        python_file = f"{remote_dir}/calculation.py"

        # Формируем Slurm-скрипт, который будет запускать Python-код.
        script_lines = [
            "#!/bin/bash",
            "#SBATCH --job-name=calculation",
            f"#SBATCH --output={container_dir}/output.txt",
        ]

        # Если пользователь указал ограничение времени,
        # добавляем соответствующую директиву Slurm.
        if time_limit:
            script_lines.append(f"#SBATCH --time={time_limit}")

        script_lines.extend([
            "",
            f"cd {container_dir}",
            "python3 calculation.py",
            "EXIT_CODE=$?",
            f"echo $EXIT_CODE > {container_dir}/job.exit",
            "exit $EXIT_CODE",
        ])

        script = "\n".join(script_lines) + "\n"

        # Передаём Python-файл и Slurm-скрипт через SFTP.
        sftp = ssh.open_sftp()

        try:
            with sftp.file(python_file, "w") as remote_file:
                remote_file.write(python_code)

            with sftp.file(f"{remote_dir}/job.sh", "w") as remote_file:
                remote_file.write(script)

        finally:
            # Закрываем SFTP-соединение после передачи файлов.
            sftp.close()

        # Отправляем задание в Slurm через команду sbatch.
        command = (
            f"sudo -n docker exec {shlex.quote(SLURM_CONTAINER)} "
            f"sbatch --parsable {shlex.quote(container_dir + '/job.sh')}"
        )

        # Slurm возвращает идентификатор созданного задания.
        job_id = run_remote_command(ssh, command)

        return {
            "job_id": job_id,
            "job_name": "calculation",
            "work_dir": container_dir,
            "status": "PENDING",
        }

    finally:
        # Закрываем SSH-соединение даже в случае ошибки.
        ssh.close()


def get_active_jobs() -> list[dict]:
    """Получает активные задания пользователя root из Slurm."""

    ssh = connect_ssh()

    try:
        # squeue возвращает информацию о заданиях в заданном формате.
        # Поля разделяются символом |, чтобы их было удобно разбирать.
        command = (
            f"sudo -n docker exec {shlex.quote(SLURM_CONTAINER)} "
            "squeue -h -u root "
            "--format='%i|%j|%T|%l|%L|%R|%Q'"
        )

        output = run_remote_command(ssh, command)

        jobs = []

        # Разбираем каждую строку ответа Slurm.
        for line in output.splitlines():
            parts = line.split("|")

            # Пропускаем строки, которые не соответствуют ожидаемому формату.
            if len(parts) != 7:
                continue

            (
                job_id,
                job_name,
                status,
                time_limit,
                time_left,
                reason_or_nodes,
                priority,
            ) = parts

            jobs.append({
                "job_id": job_id,
                "job_name": job_name,
                "status": status,
                "time_limit": time_limit,
                "time_left": time_left if status == "RUNNING" else None,
                "reason_or_nodes": reason_or_nodes,
                "priority": int(priority) if priority.isdigit() else 0,
            })

        # Сначала показываем выполняющиеся задания.
        # Ожидающие задания сортируем по убыванию приоритета.
        jobs.sort(
            key=lambda job: (
                0 if job["status"] == "RUNNING" else 1,
                -job["priority"],
            )
        )

        return jobs

    finally:
        ssh.close()


def get_job_result(work_dir: str) -> str:
    """Проверяет завершение задания и возвращает содержимое output.txt."""

    ssh = connect_ssh()

    try:
        # Проверяем наличие файла job.exit.
        # Если его нет, задание ещё не записало код завершения.
        inner_command = (
            f"if [ ! -f {shlex.quote(work_dir + '/job.exit')} ]; then "
            "echo NOT_FINISHED; "
            f"elif [ \"$(cat {shlex.quote(work_dir + '/job.exit')})\" != \"0\" ]; then "
            f"echo FAILED:$(cat {shlex.quote(work_dir + '/job.exit')}); "
            f"elif [ ! -f {shlex.quote(work_dir + '/output.txt')} ]; then "
            "echo NO_OUTPUT; "
            f"else cat {shlex.quote(work_dir + '/output.txt')}; "
            "fi"
        )

        # Выполняем проверку внутри Slurm-контейнера.
        # shlex.quote защищает команду от проблем с пробелами и спецсимволами.
        command = (
            f"sudo -n docker exec {shlex.quote(SLURM_CONTAINER)} "
            f"bash -c {shlex.quote(inner_command)}"
        )

        return run_remote_command(ssh, command)

    finally:
        ssh.close()