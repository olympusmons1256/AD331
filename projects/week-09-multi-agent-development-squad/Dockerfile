FROM docker:27-cli AS docker_cli
FROM python:3.11-slim
WORKDIR /app
COPY --from=docker_cli /usr/local/bin/docker /usr/local/bin/docker
COPY pyproject.toml ./
COPY src ./src
RUN python -m pip install --no-cache-dir .
EXPOSE 8009
CMD ["uvicorn", "src.app:app", "--host", "0.0.0.0", "--port", "8009"]
