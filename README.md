### 这是一个基于 FastAPI 的头条新闻系统后端

提供 JSON API，统一响应格式 `{ "code": 200, "message": "...", "data": ... }`。
分层 CRUD 结构，MySQL 存数据，Redis 缓存分类与列表，Bearer token 鉴权。

配置走环境变量：本地把 `.env.example` 复制成 `.env` 填密码即可，`.env` 不进版本库。

### 这个项目使用的技术栈

- FastAPI + uvicorn
- SQLAlchemy 2.0 异步 ORM（`DeclarativeBase`，aiomysql 驱动）
- MySQL 8（库名 `news_app`，8 张表）
- Redis（分类 2h / 列表 10min，失败静默降级）
- passlib + bcrypt 密码哈希，Bearer token 鉴权
- Pydantic v2

### 目录结构

```
头条后端/
├── main.py            入口，挂载静态 Swagger，根路径返回 {"message":"正常"}
├── config/
│   ├── db_conf.py     异步引擎 + 会话工厂（读 .env / 环境变量）
│   └── cache_conf.py  Redis 客户端
├── models/            news / news_category / user / user_token
│                      favorite / history
├── schemas/           出入参
├── crud/              news / users / favorite / history
├── routers/           news / users / favorite / history
├── cache/news_cache.py 分类与列表缓存
├── utils/
│   ├── auth.py             get_current_user，解析 Authorization: Bearer
│   ├── security.py         passlib bcrypt
│   ├── response.py         统一响应
│   └── exception_handers.py 全局异常
├── static/swagger-ui/ 本地 Swagger 资源（不依赖 CDN）
├── toutiao.sql        建库 + 8 张表 + 演示数据
├── deploy/            systemd / Nginx / 一键部署脚本
├── .env.example       配置模板（复制为 .env）
└── requirements.txt
```

### 使用方法

**1. 装依赖**

```bash
cd 头条后端
python -m venv .venv
.venv/Scripts/activate        # Windows；Linux/macOS 用 source .venv/bin/activate
pip install -r requirements.txt
```

**2. 建库与导数据**

仓库根目录的 `toutiao.sql` 自带建库语句和 8 张表结构，直接整份导入即可：

```bash
mysql -uroot -p --default-character-set=utf8mb4 < toutiao.sql
```

**注意：项目里没有 `create_all`，表必须靠 SQL 建。** `models/news.py` 和 `models/users.py` 各定义了一个 `Base`，是两个独立的 metadata，用代码建表会因跨表外键失败。

**3. 改配置**

把 `.env.example` 复制为 `.env`，只改 `DATABASE_URL` 一行：

```bash
cp .env.example .env
```

```ini
DATABASE_URL=mysql+aiomysql://root:你的密码@127.0.0.1:3306/news_app?charset=utf8mb4
SQL_ECHO=false
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20
REDIS_HOST=127.0.0.1
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=
ALLOW_ORIGINS=*
```

`SQL_ECHO` 默认 `false`，本地想看每条 SQL 就设 `true`，线上必须保持 `false`。
服务器上不建 `.env`，由 systemd 的 `EnvironmentFile` 注入同名变量。

**4. 启动**

```bash
uvicorn main:app --reload
```

- 服务地址 `http://127.0.0.1:8000`
- 接口文档 `http://127.0.0.1:8000/docs`（本地静态 UI）

### 接口

| 前缀 | 说明 |
|---|---|
| `/api/news` | `categories` 分类、`list` 新闻列表（`categoryId` 必填）、`detail` 详情 |
| `/api/users` | 注册、登录、当前用户信息 |
| `/api/favorite` | 收藏（check / add / delete / list / clear） |
| `/api/history` | 浏览历史（add / list / delete / clear） |

`/api/news/list` 的参数是 `categoryId`（必填）、`page`、`pageSize`，路径不是 `/api/news`。

### 部署

与博客系统同一台机器（腾讯云轻量 2核2G / Ubuntu 24.04），博客占 443，本项目用 8443：

```
浏览器 → Nginx :8443 ─┬─ /       → /var/www/toutiao（前端 dist）
                      ├─ /api/   → 127.0.0.1:8001（uvicorn，systemd 单元 toutiao）
                      └─ /docs   → 127.0.0.1:8001（Swagger）
                                    ├─ MySQL  news_app 库
                                    └─ Redis  缓存
```

一个公网 IP 只有一个 443，已被博客系统占用。Let's Encrypt 的 IP 证书只绑 IP、不绑端口，所以两个站点共用同一张证书文件。

`deploy/` 里的脚本：

| 文件 | 在哪跑 | 用途 |
|---|---|---|
| `setup-toutiao.sh` | 服务器 | 7 步一键：建库建账号 → 导 sql → venv → 装依赖 → 生成 env → systemd → Nginx → 自检 |
| `toutiao.service` | 服务器 | systemd 守护，单 worker + MemoryMax=500M |
| `nginx-toutiao.conf` | 服务器 | 8443 提供前端页面 + API 反代 |

数据库密码等敏感信息只存在 `/etc/toutiao/toutiao.env`（权限 600），由 systemd 的 `EnvironmentFile` 注入。

**两个部署时踩过的坑：**

1. 密码里不能有 `@`。`mysql+aiomysql://user:强密码@host` 这类连接串一旦密码本身带 `@`，会被解析成 password 只有前半段、host 变成后半段，报 `(2003, "Can't connect to MySQL server on ...")`。`setup-toutiao.sh` 已对密码做 URL 编码，绕开了这个问题。
2. 改完 `EnvironmentFile` 必须 `systemctl restart`。`systemctl enable --now` 对已运行的服务是空操作，环境变量只在进程启动时注入，不重启的话接口会一直用旧密码报错，而 `is-active` 仍显示 `active`。

常用运维：

```bash
systemctl status toutiao              # 服务状态
journalctl -u toutiao -f              # 实时日志
systemctl restart toutiao             # 重启（改 env 后必须执行）
```
