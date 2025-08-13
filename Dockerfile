# Используем официальный образ Python
FROM python:3.13-slim

# Устанавливаем uv (менеджер зависимостей)
RUN pip install uv

# Создаем рабочую директорию
WORKDIR /app

# Копируем зависимости
COPY pyproject.toml uv.lock ./

# Устанавливаем зависимости
RUN uv pip install --system .

# Копируем весь проект
COPY . .

# Создаем директорию для логов
RUN mkdir -p /app/logs

# Открываем порт для веб-сервера
EXPOSE 7000

# Запускаем приложение
CMD ["python", "main.py"]