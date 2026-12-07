#!/usr/bin/env bash
# 头条项目 —— 服务器端一键部署
# 前置：代码已解压到 /opt/toutiao/backend，数据库导出文件在 /root/toutiao.sql
# 用法：bash /root/deploy/setup-toutiao.sh '数据库密码'
# 幂等，可重复执行。

set -euo pipefail

DB_PASS="${1:-}"
DB_NAME="news_app"
DB_USER="toutiao"
APP_DIR="/opt/toutiao/backend"
ENV_DIR="/etc/toutiao"
ENV_FILE="${ENV_DIR}/toutiao.env"
SQL_FILE="/root/toutiao.sql"
CERT="/etc/letsencrypt/live/82.157.165.171/fullchain.pem"
PORT=8001

# 密码里如果含 @ / # / ? / / 等字符，直接拼进连接串会被当成 URL 分隔符。
# 例：密码 Toutiao@2026db 会把 host 解析成 "2026db@127.0.0.1"，
# 报错 (2003, "Can't connect to MySQL server on '2026db@127.0.0...'").
# 所以写 env 之前先做 percent-encoding，MySQL 里的密码仍是原文。
DB_PASS_URL=$(python3 -c 'import sys,urllib.parse; print(urllib.parse.quote(sys.argv[1], safe=""))' "$DB_PASS")

echo "=============== 头条项目部署 ==============="

if [ "$(id -u)" -ne 0 ]; then
    echo "[错误] 请用 root 执行"; exit 1
fi

if [ -z "$DB_PASS" ]; then
    echo "[错误] 缺少参数：数据库密码"
    echo "用法: bash $0 '你的数据库密码'"
    exit 1
fi

if [ ! -f "${APP_DIR}/main.py" ]; then
    echo "[错误] 找不到 ${APP_DIR}/main.py，先把代码传上来解压"
    exit 1
fi

# ---------- 0 前置检查 ----------
echo
echo "==> 0/7 前置检查"
systemctl is-active --quiet mysql || { echo "[错误] mysql 未运行"; exit 1; }
systemctl is-active --quiet redis-server || { echo "[错误] redis-server 未运行"; exit 1; }
[ -f "$CERT" ] || { echo "[错误] 找不到证书 ${CERT}，博客系统的 HTTPS 要先配好"; exit 1; }
echo "    mysql / redis / 证书 均就绪"

# ---------- 1 建库建账号 ----------
echo
echo "==> 1/7 建库与专用账号"
mysql <<SQL
CREATE DATABASE IF NOT EXISTS \`${DB_NAME}\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '${DB_USER}'@'127.0.0.1' IDENTIFIED BY '${DB_PASS}';
ALTER USER '${DB_USER}'@'127.0.0.1' IDENTIFIED BY '${DB_PASS}';
GRANT ALL PRIVILEGES ON \`${DB_NAME}\`.* TO '${DB_USER}'@'127.0.0.1';
FLUSH PRIVILEGES;
SQL
echo "    库 ${DB_NAME} 与账号 ${DB_USER}@127.0.0.1 就绪"

# ---------- 2 导入数据 ----------
echo
echo "==> 2/7 导入数据"
if [ -f "$SQL_FILE" ]; then
    mysql --default-character-set=utf8mb4 "${DB_NAME}" < "$SQL_FILE"
    TABLES=$(mysql -N -B -e "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='${DB_NAME}'")
    NEWS=$(mysql -N -B -e "SELECT COUNT(*) FROM \`${DB_NAME}\`.news" 2>/dev/null || echo 0)
    echo "    导入完成：${TABLES} 张表，news ${NEWS} 行"
else
    echo "    [警告] 没有 ${SQL_FILE}，跳过导入（表不存在，接口会报错）"
fi

# ---------- 3 虚拟环境 ----------
echo
echo "==> 3/7 创建虚拟环境并安装依赖"
if [ ! -x "${APP_DIR}/.venv/bin/python" ]; then
    python3 -m venv "${APP_DIR}/.venv"
fi
"${APP_DIR}/.venv/bin/pip" install -q --upgrade pip
"${APP_DIR}/.venv/bin/pip" install -q -r "${APP_DIR}/requirements.txt" \
    -i https://pypi.tuna.tsinghua.edu.cn/simple
"${APP_DIR}/.venv/bin/python" -c "import fastapi, sqlalchemy, aiomysql, redis, passlib, cryptography; print('    依赖 OK')"

chown -R www-data:www-data /opt/toutiao

# ---------- 4 环境变量文件 ----------
echo
echo "==> 4/7 生成 ${ENV_FILE}"
mkdir -p "$ENV_DIR"
cat > "$ENV_FILE" <<ENVEOF
DATABASE_URL=mysql+aiomysql://${DB_USER}:${DB_PASS_URL}@127.0.0.1:3306/${DB_NAME}?charset=utf8mb4
SQL_ECHO=false
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=10
REDIS_HOST=127.0.0.1
REDIS_PORT=6379
REDIS_DB=0
ALLOW_ORIGINS=*
ENVEOF
chmod 600 "$ENV_FILE"
chown root:root "$ENV_FILE"
echo "    已写入（权限 600）"

# ---------- 5 systemd ----------
echo
echo "==> 5/7 安装 systemd 服务"
if [ ! -f /root/deploy/toutiao.service ]; then
    echo "[错误] 找不到 /root/deploy/toutiao.service"; exit 1
fi
cp /root/deploy/toutiao.service /etc/systemd/system/toutiao.service
systemctl daemon-reload
systemctl enable toutiao >/dev/null 2>&1
# 必须 restart 而不是 enable --now：
# 服务已在运行时 --now 是空操作，环境变量只在进程启动时注入，
# 不重启的话改了 env 也不生效，接口会一直用旧密码报 2003。
systemctl restart toutiao
sleep 2
systemctl is-active --quiet toutiao || {
    echo "[错误] 服务启动失败，最后 30 行日志："
    journalctl -u toutiao -n 30 --no-pager
    exit 1
}
echo "    boke + toutiao 都在运行"

# ---------- 6 Nginx ----------
echo
echo "==> 6/7 配置 Nginx 8443"
cp /root/deploy/nginx-toutiao.conf /etc/nginx/sites-available/toutiao
ln -sf /etc/nginx/sites-available/toutiao /etc/nginx/sites-enabled/toutiao
nginx -t
systemctl reload nginx
echo "    Nginx 已重载"

# ---------- 7 自检 ----------
echo
echo "==> 7/7 自检"
echo "--- 后端直连 ---"
curl -s "http://127.0.0.1:${PORT}/" || echo "    无响应"
echo
echo "--- 经 Nginx 8443 ---"
curl -sk -o /dev/null -w "    HTTP %{http_code}\n" "https://127.0.0.1:8443/docs"
echo "--- 分类接口 ---"
curl -sk "https://127.0.0.1:8443/api/news/categories" | head -c 200
echo

echo
echo "================ 完成 ================"
echo "内存占用："
free -h | sed 's/^/    /'
echo
echo "外网访问： https://82.157.165.171:8443"
echo "接口文档： https://82.157.165.171:8443/docs"
echo
echo "⚠️ 还需要在腾讯云【实例防火墙】放行 TCP 8443，否则外网访问不到"
echo "⚠️ 证书续期后两个站点都要 reload：博客系统的钩子已含 systemctl reload nginx，会一并生效"
