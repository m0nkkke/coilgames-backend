FROM python:3.13.1-bookworm

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

RUN pip install --upgrade pip wheel "poetry==2.3.2"

RUN poetry config virtualenvs.create false

COPY pyproject.toml poetry.lock ./

RUN poetry install

COPY app .

RUN chmod +x prestart.sh
# RUN chmod +x run

ENTRYPOINT ["./prestart.sh"]
CMD ["python", "main.py"]