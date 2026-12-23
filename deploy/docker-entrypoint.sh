#!/bin/sh
set -e

# 根据环境变量渲染 nginx 配置（GATEWAY_PORT / BACKEND_HOST / BACKEND_PORT）
envsubst '${GATEWAY_PORT} ${BACKEND_HOST} ${BACKEND_PORT}' \
    < /etc/nginx/templates/default.conf.template \
    > /etc/nginx/conf.d/default.conf

# 启动前执行数据库初始化脚本（幂等）
python -m app.infra.db_init

# 同时托管后端（uvicorn）与前端（nginx）
exec supervisord -n -c /etc/supervisor/supervisord.conf
