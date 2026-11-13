FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 先只拷依赖清单：代码改动不会触发重装依赖（利用构建缓存）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 构建期生成指纹静态文件；collectstatic 不连数据库/Redis，给个占位 SECRET_KEY 即可
RUN DJANGO_SECRET_KEY=build-only \
    DJANGO_DEBUG=False \
    DJANGO_ALLOWED_HOSTS='*' \
    DJANGO_HTTPS=False \
    python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["gunicorn", "mydjangoblog.wsgi:application", "--workers", "3", "--bind", "0.0.0.0:8000"]