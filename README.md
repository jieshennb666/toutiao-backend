# 头条新闻系统后端

仿今日头条的信息流后端，FastAPI + MySQL + Redis，含 403 条新闻数据与 8 张业务表，线上真实运行。

- **在线演示**：https://82.157.165.171:8443
- **接口文档**：https://82.157.165.171:8443/docs

统一响应格式 `{ "code": 200, "message": "...", "data": ... }`；分层 CRUD 结构，Bearer token 鉴权。

## 项目亮点

| 亮点 | 实现方式 |
|---|---|
| 完整业务闭环 | 新闻分类 / 列表 / 详情 / 收藏 / 浏览历史 / 用户注册登录，8 张表带外键约束 |
| 缓存分级 | 分类列表 2h、新闻列表 10min；Redis 异常时静默降级，不阻塞业务 |
| 单 IP 双站点共存 | 一个公网 IP 只有一个 443，本项目用 8443 + IP 证书，与另一站点共用同一张证书 |
| 小内存稳定运行 | systemd 单 worker + `MemoryMax=500M`，2 核 2G 机器上与另一服务并行 |
| 一键部署 | `deploy/setup-toutiao.sh` 七阶段：建库建账号 → 导数据 → venv → 装依赖 → 生成 env → systemd → Nginx → 自检，可重复执行 |

## 工程难点

1. **两个独立 metadata 无法自动建表**：`models/news.py` 与 `models/users.py` 各自定义了一个 `DeclarativeBase`，用 `create_all` 建表会因为跨表外键（news 引用 user）找不到目标表而失败。最终把建表收敛成一份 `toutiao.sql`，明确表顺序与约束，避免 ORM 自动建表的不确定性。
2. **密码里的 `@` 会把连接串解析错位**：`mysql+aiomysql://user:Pass@word@host` 会被 SQLAlchemy 解析成 password=`Pass`、host=`word@host`，报 `(2003, "Can't connect to MySQL server on 'word@...'")`。部署脚本里对密码做 `urllib.parse.quote` 编码，同时约定数据库账号使用无特殊字符的密码。
3. **`systemctl enable --now` 对运行中的服务是空操作**：改了 `EnvironmentFile` 后执行它会直接返回成功，但进程不会重启，环境变量仍是旧的，接口持续报错而 `is-active` 依然显示 `active`。改成 `enable` + `restart` 两步。
4. **本机 Redis 不支持 RESP3**：Windows 版 Redis 5.0 不认 `HELLO` 握手，redis-py 8.x 默认 `protocol=3` 会让所有缓存命令静默失败（异常被吞掉，表现为缓存永远不命中）。显式指定 `protocol=2`。

## 技术栈

- FastAPI + uvicorn
- SQLAlchemy 2.0 异步 ORM（`DeclarativeBase`，aiomysql 驱动）
- MySQL 8（库名 `news_app`，8 张表）
- Redis（分类 2h / 列表 10min，失败静默降级）
- passlib + bcrypt 密码哈希，Bearer token 鉴权
- Pydantic v2

## 目录结构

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
├── toutiao.sql        建库 + 8 张表 + 403 条演示数据
├── deploy/            systemd / Nginx / 一键部署脚本
├── .env.example       配置模板（复制为 .env）
└── requirements.txt
```

## 本地运行

**1. 装依赖**

```bash
python -m venv .venv
.venv/Scripts/activate        # Windows；Linux/macOS 用 source .venv/bin/activate
pip install -r requirements.txt
```

**2. 建库与导数据**

仓库根目录的 `toutiao.sql` 自带建库语句和 8 张表结构，直接整份导入：

```bash
mysql -uroot -p --default-character-set=utf8mb4 < toutiao.sql
```

**注意：项目里没有 `create_all`，表必须靠 SQL 建。** 原因见上面「工程难点」第 1 条。

**3. 改配置**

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

## 接口

| 前缀 | 说明 |
|---|---|
| `/api/news` | `categories` 分类、`list` 新闻列表（`categoryId` 必填）、`detail` 详情 |
| `/api/users` | 注册、登录、当前用户信息 |
| `/api/favorite` | 收藏（check / add / delete / list / clear） |
| `/api/history` | 浏览历史（add / list / delete / clear） |

`/api/news/list` 的参数是 `categoryId`（必填）、`page`、`pageSize`，路径不是 `/api/news`。

## 部署

与另一个站点同一台机器（腾讯云轻量 2 核 2G / Ubuntu 24.04），另一个站点占 443，本项目用 8443：

```
浏览器 → Nginx :8443 ─┬─ /       → /var/www/toutiao（前端 dist）
                      ├─ /api/   → 127.0.0.1:8001（uvicorn，systemd 单元 toutiao）
                      └─ /docs   → 127.0.0.1:8001（Swagger）
                                    ├─ MySQL  news_app 库
                                    └─ Redis  缓存
```

一个公网 IP 只有一个 443，已被另一站点占用。Let's Encrypt 的 IP 证书只绑 IP、不绑端口，所以两个站点共用同一张证书文件。

`deploy/` 里的脚本：

| 文件 | 在哪跑 | 用途 |
|---|---|---|
| `setup-toutiao.sh` | 服务器 | 七步一键：建库建账号 → 导 sql → venv → 装依赖 → 生成 env → systemd → Nginx → 自检 |
| `toutiao.service` | 服务器 | systemd 守护，单 worker + MemoryMax=500M |
| `nginx-toutiao.conf` | 服务器 | 8443 提供前端页面 + API 反代 |

数据库密码等敏感信息只存在 `/etc/toutiao/toutiao.env`（权限 600），由 systemd 的 `EnvironmentFile` 注入。

常用运维：

```bash
systemctl status toutiao              # 服务状态
journalctl -u toutiao -f              # 实时日志
systemctl restart toutiao             # 重启（改 env 后必须执行）
```
