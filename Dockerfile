FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python manage.py migrate --noinput
EXPOSE 8080
CMD ["gunicorn", "hotel_site.wsgi:application", "--bind", "0.0.0.0:8080", "--workers", "3"]
