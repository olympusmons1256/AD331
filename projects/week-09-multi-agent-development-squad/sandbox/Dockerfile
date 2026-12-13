FROM python:3.11-slim
RUN python -m pip install --no-cache-dir 'pytest>=8,<9'
COPY runner.py /opt/runner.py
WORKDIR /work
USER 65534:65534
ENTRYPOINT ["python", "-I", "/opt/runner.py"]
