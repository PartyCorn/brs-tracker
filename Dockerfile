# Фронтенд собирается прямо здесь, поэтому собранную статику в репозитории держать не обязательно
FROM public.ecr.aws/docker/library/node:22-alpine AS web
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM public.ecr.aws/docker/library/python:3.12-slim
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./
# сборка упадёт здесь, а не на сервере, если в pymirea поменялось то, на что мы опираемся
RUN python -c "import app.pulse as p; g = p.MireaGrades; missing = [n for n in ('_UUID_RE', 'TERM_PLANS_URL', '_encode_string_fields', '_grpc_unary', '_fields', '_sub', '_text', '_number', '_unwrap_field_1', 'get_grades', 'close') if not hasattr(g, n)]; assert not missing, missing"
COPY --from=web /app/backend/static ./static
ENV DATABASE_URL=sqlite:////data/brs.db
VOLUME /data
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
