# Its own small service:  gcloud run deploy geocrack-mcp --source mcp_server
FROM python:3.13-slim
WORKDIR /app
COPY . ./mcp_server
RUN pip install --no-cache-dir -r mcp_server/requirements.txt
USER nobody
CMD ["python", "-m", "mcp_server.server"]
