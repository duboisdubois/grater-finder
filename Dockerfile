FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY grater_finder grater_finder
COPY reference reference
CMD ["python", "-m", "grater_finder.main"]
