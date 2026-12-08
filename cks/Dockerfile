# The web app in a container: no Python needed on your computer.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY download_model.py .
RUN python download_model.py
COPY . .
ENV DATABASE_URL=postgresql://postgres:cks@db:5432/cks HOST=0.0.0.0 PORT=5000
EXPOSE 5000
CMD ["sh", "-c", "python setup_db.py --if-empty && python run.py"]
