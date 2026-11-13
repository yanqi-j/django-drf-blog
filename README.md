# MyDjangoBlog

基于 **Django 5.2 + DRF 3.18** 的个人博客系统，Web 页面与 REST API 双轨输出。在追梦人物教程基础上扩展了 JWT 认证、接口限流、响应缓存、API 版本控制、自动化文档与生产级部署配置。

## 技术栈

| 层 | 选型 |
|---|---|
| Web 框架 | Django 5.2 |
| API 框架 | Django REST Framework 3.18 |
| 认证 | SimpleJWT（access/refresh/黑名单）+ Session |
| 文档 | drf-spectacular（OpenAPI 3 + Swagger UI） |
| 缓存/限流 | django-redis + drf-extensions KeyConstructor + DRF Throttling（全局限流） |
| 过滤 | django-filter（按年/月归档过滤） |
| 测试 | DRF APITestCase（12 条用例，限流/缓存/JWT 全链路覆盖） |
| 部署 | Docker Compose（web + PostgreSQL + Redis）+ gunicorn 3 worker + whitenoise（指纹静态文件） |
| 数据库 | PostgreSQL 16（Docker + 命名卷持久化，psycopg 3） |

## 功能清单

- 文章 / 分类 / 标签 / 评论（支持嵌套回复）
- 双轨输出：Django 模板页面 + REST API
- API 版本控制：`/api/v1/`、`/api/v2/`（NamespaceVersioning）
- JWT 三端点：签发 / 刷新 / 黑名单登出
- 限流：匿名 10/min，匿名发评论 3/min（自定义 Throttle，登录用户豁免）
- 响应缓存：基于 UpdatedAt 时间戳的**软失效**（post_save 信号驱动）
- Swagger 文档：分组、自定义描述、JWT Authorize 按钮
- 部署就绪：环境变量配置、HTTPS 安全头、gunicorn 多进程、静态文件指纹缓存
- **一键容器化**：`docker compose up -d --build` 启动 web + PostgreSQL + Redis，PG 用 `pg_isready` healthcheck 控制启动顺序，容器间通过服务名 DNS 通信
- **可重复数据初始化**：`python manage.py seed_demo` 一键生成分类/标签/30 篇文章/100 条评论（`--fresh` 先清空，`--seed` 固定随机序列，不动用户账号）
- **API 自动化测试**：12 条用例覆盖限流分裂修复、JWT 黑名单、写接口缓存回归、权限边界、Swagger 访问控制，`2.1s` 全绿；CACHES 在测试中自动切换 LocMem，不污染本地 Redis

## 目录速览

```
mydjangoblog/          项目配置（settings / urls / wsgi）
blog/
  models.py            Post / Category / Tag（含 Markdown 渲染、views +1、软失效信号）
  views.py             DRF PostViewSet + Django 模板视图
  throttles.py         CommentPostThrottle（登录用户豁免）
  filters.py           PostFilter（归档按年/月）
  serializers.py       list / retrieve 两态序列化
  management/commands/
    seed_demo.py       一键生成演示数据
  tests.py             PostApiTest / JwtFlowTest（8 条）
comments/
  models.py            Comment（嵌套回复 father=self）
  views.py             CommentViewSet
  serializers.py
  tests.py             CommentApiTest（4 条）
scripts/
  md.sample            Markdown 示例正文（seed_demo 会读）
requirements.txt       生产依赖（django-redis / psycopg / gunicorn / whitenoise …）
.env.example           环境变量模板（DB_* + DJANGO_*）
Dockerfile             python:3.12-slim → 装依赖 → collectstatic → gunicorn 启动
compose.yml            web / postgres / redis 三服务编排（healthcheck 控制启动顺序）
.dockerignore          构建上下文排除 .venv / .env / db.sqlite3
```

## 本地运行

### 方式 A：Docker Compose（推荐，一条命令起全栈）

```bash
cp .env.example .env          # 填入 DJANGO_SECRET_KEY 和 DB_PASSWORD
docker volume create pg-data  # 已有同名卷可跳过
docker compose up -d --build

# 首次需初始化数据库
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py seed_demo   # 可选：演示数据

curl http://127.0.0.1:8000/api/v1/posts/
```

| 服务 | 容器名 | 端口 | 说明 |
|---|---|---|---|
| web | myblog-web | 8000 | gunicorn 3 worker，构建期已 collectstatic |
| postgres | myblog-postgres | 127.0.0.1:5432 | 命名卷 `pg-data` 持久化，`pg_isready` 健康检查 |
| redis | myblog-redis | 127.0.0.1:6379 | 缓存 + 限流计数，1 号库 |

常用命令：

```bash
docker compose ps                  # 状态（postgres 应显示 healthy）
docker compose logs -f web         # 追日志
docker compose exec web bash       # 进容器
docker compose down                # 停止，数据保留在卷里
docker compose build web && docker compose up -d web   # 改代码后只重建 web
```

### 方式 B：本机跑 Django，仅 PG/Redis 用 Docker

```bash
# 1. PostgreSQL（端口只绑本机）
docker run -d --name myblog-postgres \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=换成你自己的数据库密码 \
  -e POSTGRES_DB=myblog \
  -p 127.0.0.1:5432:5432 \
  -v pg-data:/var/lib/postgresql/data \
  postgres:16-alpine

# 2. Redis
docker run -d --name myblog-redis -p 6379:6379 redis:7-alpine
```

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # 填入 SECRET_KEY 与 DB_PASSWORD
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo    # 可选：生成演示文章/评论
python manage.py runserver
```

> 两种方式共用同一个 `pg-data` 卷，但**容器名会冲突**：从方式 B 切到 A 前，先 `docker rm -f myblog-postgres myblog-redis`。

`seed_demo` 管理命令支持 `--fresh`（先清空文章/评论/分类/标签）、`--posts N`、`--author 用户名`、`--seed N`；按标题去重可重复执行，不会改动用户账号。

环境变量（`.env`）：

```ini
DJANGO_SECRET_KEY=换成你自己的密钥
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
DJANGO_HTTPS=False
DB_NAME=myblog
DB_USER=postgres
DB_PASSWORD=换成你自己的数据库密码
DB_HOST=127.0.0.1
DB_PORT=5432
```

## 接口一览

| 端点 | 说明 |
|---|---|
| `GET /api/v1/posts/` | 文章列表（分页 + 过滤 + 缓存） |
| `GET /api/v1/posts/{id}/` | 文章详情（含 toc、body_html） |
| `GET /api/v1/posts/archive/dates/` | 归档年月列表 |
| `GET/POST /api/v1/posts/{id}/comments/` | 文章评论（POST 限流 3/min） |
| `GET /api/v1/posts/mine/` | 我的文章（需认证） |
| `POST /api/token/` | 签发 JWT（access 10min / refresh 7d） |
| `POST /api/token/refresh/` | 刷新并轮换 refresh token |
| `POST /api/token/blacklist/` | 登出，refresh 加入黑名单 |
| `/api/schema/swagger-ui/` | Swagger 文档（管理员可见） |
| `/api/schema/?version=v2` | v2 版本文档 |

## 容器化编排

`compose.yml` 三个服务的关系：

```yaml
services:
  postgres:
    image: postgres:16-alpine
    ports: ["127.0.0.1:5432:5432"]        # 只绑本机，不对局域网暴露
    volumes: [pg-data:/var/lib/postgresql/data]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d myblog"]
      interval: 3s
      retries: 10

  redis:
    image: redis:7-alpine
    ports: ["127.0.0.1:6379:6379"]

  web:
    build: .
    ports: ["8000:8000"]
    environment:
      DB_HOST: postgres                   # 服务名即容器间 DNS
      REDIS_URL: redis://redis:6379/1     # 不能写 127.0.0.1
      DJANGO_DEBUG: "False"
    depends_on:
      postgres: {condition: service_healthy}   # 等健康检查通过，而非仅进程启动
      redis: {condition: service_started}

volumes:
  pg-data:
    external: true                        # 复用已有卷，数据不丢
```

`Dockerfile` 三个设计点：

```dockerfile
COPY requirements.txt .          # 依赖先拷：改代码不会触发重装依赖
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN DJANGO_SECRET_KEY=build-only ... python manage.py collectstatic --noinput
CMD ["gunicorn", "mydjangoblog.wsgi:application", "--workers", "3", "--bind", "0.0.0.0:8000"]
```

- **依赖层前置**：只有 `requirements.txt` 变化才重建 pip 层，日常改代码走缓存
- **构建期 collectstatic**：静态文件打进镜像，运行时不依赖挂载目录（`collectstatic` 不连库/Redis，故给占位 `SECRET_KEY`）
- **不自动 migrate**：迁移手动执行，避免多副本同时启动抢迁移锁

## 部署

```bash
# 容器化（推荐）
docker compose up -d --build

# 或裸机 gunicorn
python manage.py collectstatic --no-input
DJANGO_DEBUG=False DJANGO_HTTPS=True \
gunicorn mydjangoblog.wsgi:application --workers 3 --bind 0.0.0.0:8000
```

- PostgreSQL：生产环境改 `DB_HOST/DB_PASSWORD` 指向托管实例即可，代码无需改动；本地用命名卷 `pg-data` 持久化，删容器不丢数据。
- Redis：生产环境同样需要 `redis://host:6379/1`，gunicorn 多 worker 下限流/缓存计数全局共享。
- 静态文件：`collectstatic` 汇总到 `staticfiles/`，whitenoise 中间件托管，`CompressedManifestStaticFilesStorage` 生成内容指纹（如 `base.96c479cedf7a.css`），带指纹文件自动获得 `max-age=315360000, immutable`。
- HTTPS：设 `DJANGO_HTTPS=True` 自动开启 `SECURE_SSL_REDIRECT`、安全 Cookie、HSTS 与反向代理头识别。
- 部署体检：`python manage.py check --deploy` 应为 0 警告。

## 测试

```bash
python manage.py test -v 2
# Ran 12 tests in 2.117s  OK
```

覆盖 7 个核心场景：

| 用例 | 测什么 |
|---|---|
| `test_anonymous_throttled_after_three` | 匿名发评论 3/min，第 4 次 429（**Redis 修复的核心回归用例**） |
| `test_authenticated_user_not_throttled` | 登录用户豁免限流（`get_cache_key` 返回 None 的分支） |
| `test_post_then_get_sees_new_comment` | POST 后 GET 立即可读（防写接口误挂 `@cache_response`） |
| `test_cache_invalidated_after_new_post` | 新增文章后列表 count 自动 +1（`post_save` 信号驱动的软失效链路） |
| `test_mine_requires_auth` / `test_mine_returns_only_own_posts` | `/mine/` 权限边界 + 数据隔离 |
| `test_detail_renders_markdown` / `test_list_shape` / `test_archive_dates` | 文章接口契约 |
| `test_swagger_requires_admin` | Swagger `SERVE_PERMISSIONS = IsAdminUser` |
| `JwtFlowTest.test_blacklist_invalidates_refresh` | 签发 → 访问 → 登出 → refresh 失效 全链路 |

设计要点：

- 每条 `setUp` 第一行 `cache.clear()`，测试类顶部 `@override_settings(CACHES=LocMemCache)`，彻底隔离、无串行污染
- 测试数据库由 Django 自动创建/销毁，命名 `test_<NAME>`，生产数据零影响
- 跑测试**不需要 Redis 服务**（LocMem 单进程足够验证限流计数逻辑）

## 踩坑记录（开发中实际遇到并修复的问题）

1. **多进程限流分裂（已修复）**：`LocMemCache` 是进程内内存，gunicorn 3 worker 下匿名评论限额从 3/min 膨胀到 ~7/min（修复前实测 `201×7 + 429×1`），缓存失效信号同样只作用于单个进程。**修复**：CACHES 后端切 `django-redis`（`redis://127.0.0.1:6379/1`），3 worker 共享 Redis 计数，修复后实测 `201×3 + 429×5`，严格回归 3/min。Redis key 全覆盖：`throttle_anon_127.0.0.1`（节流计数）、`post_updated_at`（缓存软失效时间戳）。教训：**多进程部署的状态数据绝不放本地内存**。
2. **`filter_backends=None` 导致 500**：DRF 对列表型配置直接 `list()` 迭代，不做 None 判断——关闭过滤必须写 `[]`（而 `pagination_class=None` 是合法的，单值配置才有 None 分支）。
3. **写接口误挂缓存装饰器**：`@cache_response` 不区分 HTTP 方法，POST 201 会被缓存并与 GET 共用 key，导致评论静默丢失——写接口绝不缓存。
4. **限流器抽象方法未实现**：`SimpleRateThrottle` 必须实现 `get_cache_key`，否则 500；返回 None 表示该请求不限流（用于“登录用户豁免”）。
5. **权限抢跑 405**：DRF dispatch 顺序是 认证 → 权限 → 限流 → 方法分发，权限拒绝（403）会先于方法不允许（405）出现——排查状态码时先看顺序。
6. **SECRET_KEY 轮换即全站下线**：JWT 默认以 SECRET_KEY 为签名密钥，换 key 后所有 session 与已签发 token 立即失效——泄露止血手段，也是变更前必须评估的影响面。
7. **SQLite → PostgreSQL 迁移（已完成）**：三个坑。① `POSTGRES_PASSWORD` 传空字符串时官方镜像判定为「未设密码」并直接退出，本地要么给真实密码，要么 `POSTGRES_HOST_AUTH_METHOD=trust`（等同无密码，必须配合 `-p 127.0.0.1:5432:5432` 不对外暴露）；② `POSTGRES_DB`/`POSTGRES_USER` 只在数据目录为空时生效，卷里已有数据后再改环境变量无效，重置要 `docker volume rm`；③ macOS 下用绑定挂载 `./data:/var/lib/postgresql/data` 会因容器内 uid 与本地目录 owner 不匹配报 `Permission denied`，改用命名卷 `pg-data` 由 Docker 托管权限。代码层只需把 `DATABASES` 的 engine 换成 `django.db.backends.postgresql` 并装 `psycopg[binary]`，SQLite 的迁移记录不会带过来，需从零 `migrate`。
8. **Compose 上手的三个坑**：① 从手动 `docker run` 切到 Compose 报 `Conflict. The container name "/myblog-redis" is already in use`——`docker stop` 只停容器不释放名字，必须先 `docker rm -f`；② 容器里 `DB_HOST`/`REDIS_URL` 写 `127.0.0.1` 会指向容器自身，必须用服务名（`postgres` / `redis`）；③ 别给 `web` 挂 `.:/app`，本地空目录会盖住镜像里 `collectstatic` 的产物导致静态文件 404——已在 Dockerfile 构建期生成静态文件，运行时不挂载。
9. **端口映射后客户端 IP 失真**：压测时 Redis 里的 key 是 `throttle_comment_post_192.168.65.1`（Docker Desktop 网关），而非访客真实 IP。原因是请求经 `-p 8000:8000` 转发后 `REMOTE_ADDR` 变成网关地址，**所有访客共用同一个限流桶**。生产需由 Nginx 透传 `X-Forwarded-For` 并设置 `NUM_PROXIES`，否则匿名限流会互相影响。
10. **Docker Hub 拉取极慢**：`python:3.12-slim` 基础镜像层耗时 800s+。解法是 Docker Desktop → Settings → Docker Engine 配 `registry-mirrors`（如 `https://docker.m.daocloud.io`），或先 `docker pull` 再 tag；同理 pip 可在 Dockerfile 里加 `-i https://pypi.tuna.tsinghua.edu.cn/simple`。

## 已知限制与后续计划

- [x] 缓存/限流后端迁移 Redis（已实测修复，见踩坑记录 1）
- [x] SQLite → PostgreSQL（psycopg 3 + 命名卷持久化，见踩坑记录 7）
- [x] Docker Compose 一键启动（见「容器化编排」，实测 31 篇文章数据经卷完整复用）
- [x] API 自动化测试（DRF APITestCase，12 条全绿，见「测试」章节）
- [ ] CI（GitHub Actions：测试 + check --deploy）
