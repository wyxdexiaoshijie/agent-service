# ========== 阶段一：构建前端静态资源 ==========
FROM node:20-alpine AS frontend-build

WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# ========== 阶段二：后端 + nginx 单镜像 ==========
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/ \
    UV_DEFAULT_INDEX=https://mirrors.aliyun.com/pypi/simple/ \
    PATH="/app/.venv/bin:$PATH" \
    GATEWAY_PORT=8000 \
    BACKEND_HOST=127.0.0.1 \
    BACKEND_PORT=8001

# 安装 nginx（提供前端页面 + 反向代理 /api）与 envsubst
RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx gettext-base \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /etc/nginx/sites-enabled/default

WORKDIR /app

# 安装 uv（与 pyproject.toml / uv.lock 保持一致的依赖解析方式）和 supervisord（进程管理）
RUN pip install --no-cache-dir uv supervisor

# 先只拷贝依赖清单，利用 Docker 层缓存
COPY pyproject.toml uv.lock ./
# uv.lock 中记录的是清华源地址，容器内访问不稳定，构建时替换为阿里云镜像（哈希校验不变）
RUN sed -i 's#https://pypi.tuna.tsinghua.edu.cn/#https://mirrors.aliyun.com/pypi/#g' uv.lock \
    && uv sync --frozen --no-dev --no-install-project

# 拷贝应用代码（.env 由运行环境通过环境变量注入，不打进镜像）
COPY app ./app

# 数据库初始化脚本，容器启动时由 app.infra.db_init 执行（幂等）
COPY deploy/postgres/init ./deploy/postgres/init

# nginx / supervisor / 启动脚本配置
COPY deploy/nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY deploy/supervisor/supervisord.conf /etc/supervisor/supervisord.conf
COPY deploy/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# 前端构建产物
COPY --from=frontend-build /web/dist /usr/share/nginx/html

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=5 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('GATEWAY_PORT', '8000') + '/health', timeout=3)"

# 启动流程：渲染 nginx 配置 -> 执行数据库初始化脚本 -> supervisord 同时启动后端与 nginx
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
