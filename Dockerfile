FROM python:3.12.9-slim

WORKDIR /app

# Копируем файлы зависимостей
COPY requirements.txt .

# Устанавливаем зависимости
RUN pip install --no-cache-dir -r requirements.txt

# Копируем код приложения
COPY . .

# Создаем необходимые директории
RUN mkdir -p static/css static/js templates

# Копируем шаблоны и статические файлы
COPY templates/ templates/
COPY static/ static/

# Определяем порт (используем 8080 вместо 8000)
EXPOSE 1490

# Запускаем приложение
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "1490"]