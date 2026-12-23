FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/ \
    UV_DEFAULT_INDEX=https://mirrors.aliyun.com/pypi/simple/ \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# 安装 uv（与 pyproject.toml / uv.lock 保持一致的依赖解析方式）
RUN pip install --no-cache-dir uv

# 先只拷贝依赖清单，利用 Docker 层缓存
COPY pyproject.toml uv.lock ./
# uv.lock 中记录的是清华源地址，容器内访问不稳定，构建时替换为阿里云镜像（哈希校验不变）
RUN sed -i 's#https://pypi.tuna.tsinghua.edu.cn/#https://mirrors.aliyun.com/pypi/#g' uv.lock \
    && uv sync --frozen --no-dev --no-install-project

# 拷贝应用代码（.env 由运行环境通过环境变量注入，不打进镜像）
COPY app ./app

# 数据库初始化脚本，容器启动时由 app.infra.db_init 执行（幂等）
COPY deploy/postgres/init ./deploy/postgres/init

EXPOSE 8001

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/health', timeout=3)"

# 启动流程：先执行数据库初始化脚本，成功后再启动 FastAPI
CMD ["sh", "-c", "python -m app.infra.db_init && exec uvicorn app.main:app --host 0.0.0.0 --port ${APP_PORT:-8001}"]
