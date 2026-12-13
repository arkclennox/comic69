# comic69's MCP server, run by the Worker in cloud/worker.ts as a Cloudflare Container.
# Built from this repository (build context = repo root), so the cloud always runs the code on main.
FROM python:3.12-slim

COPY pyproject.toml README.md LICENSE NOTICE /src/
COPY src /src/src
RUN pip install --no-cache-dir "/src[local]"

# The small balloon detector (~45 MB), so pages show numbered text boxes. comic69 still works without it.
ENV COMIC69_CACHE=/opt/comic69-cache COMIC69_HOME=/data
RUN python -c "from comic69.detector_local import ensure_ready; ensure_ready(print)" || echo "detector not downloaded"

EXPOSE 8080
CMD ["comic69", "mcp", "--http", "--host", "0.0.0.0", "--port", "8080", "--dir", "/data"]
