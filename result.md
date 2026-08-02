# Quiz Master 项目代码分析报告

> 分析对象：题库练习网站（Vue 3 + FastAPI + PostgreSQL）
> 分析日期：2026-08-02
> 分析方式：纯源码静态阅读，未运行、未修改任何业务文件

---

## 目录

1. [项目概览与技术栈](#1-项目概览与技术栈)
2. [配置一致性核对（README / init.sql / Docker）](#2-配置一致性核对readme--initsql--docker)
3. [完整调用链梳理](#3-完整调用链梳理)
4. [数据模型与状态变化](#4-数据模型与状态变化)
5. [事务范围与信任边界](#5-事务范围与信任边界)
6. [重点安全与正确性分析](#6-重点安全与正确性分析)
7. [统计口径与性能分析](#7-统计口径与性能分析)
8. [最值得补测的场景](#8-最值得补测的场景)
9. [适合扩展功能的模块位置](#9-适合扩展功能的模块位置)
10. [新人推荐阅读顺序](#10-新人推荐阅读顺序)

---

## 1. 项目概览与技术栈

| 层级 | 技术 | 入口文件 |
|------|------|----------|
| 前端 | Vue 3 + Vite + TypeScript + Pinia + Vue Router + TailwindCSS + Radix Vue + Chart.js | [main.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/main.ts) |
| 后端 | Python FastAPI + SQLAlchemy 2.0 + Pydantic v2 + python-jose + passlib/bcrypt | [main.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/main.py) |
| 数据库 | PostgreSQL 15（本地开发默认回退 SQLite） | [init.sql](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/database/init.sql) |
| 部署 | Docker + Docker Compose + Nginx 反代 | [docker-compose.yml](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/docker-compose.yml) |

**已确认事实**：后端使用 `Base.metadata.create_all(bind=engine)`（[main.py:7](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/main.py#L7)）在启动时自动建表，无 Alembic 迁移脚本。前端通过 Nginx 的 `/api` 反代到后端容器（[nginx.conf:11-17](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/nginx.conf#L11-L17)）。

---

## 2. 配置一致性核对（README / init.sql / Docker）

### 2.1 端口与服务——一致

| 项目 | README | docker-compose | 实际配置 |
|------|--------|----------------|----------|
| 前端 | 3000 | `"3000:80"` | Nginx 容器监听 80，映射 3000 ✓ |
| 后端 | 8000 | `"8000:8000"` | uvicorn 监听 8000 ✓ |
| 数据库 | PostgreSQL 15 | `postgres:15-alpine` | ✓ |

### 2.2 严重不一致：init.sql 在 Docker 中根本不会执行【已确认事实】

[docker-compose.yml:4-19](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/docker-compose.yml#L4-L19) 的 `db` 服务只挂载了命名卷 `postgres_data:/var/lib/postgresql/data`，**没有**把 `./database/init.sql` 挂载到 `/docker-entrypoint-initdb.d/`。

**后果（已确认）**：
- Docker 部署时，`init.sql` 中的建表语句、admin 用户、示例科目与 3 道示例题**全部不会创建**。
- 表结构实际由 SQLAlchemy 的 `create_all()` 生成，与 `init.sql` 手写的 DDL 存在差异（见 2.3）。
- 首次 `docker compose up` 后，数据库里**没有任何科目和题目**，注册新用户后看到的是空页面。

### 2.3 init.sql 与 SQLAlchemy 模型的 Schema 差异【已确认事实】

| 对比项 | init.sql | models.py | 差异影响 |
|--------|----------|-----------|----------|
| `options` / `answer` 类型 | `JSONB`（[init.sql:28-29](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/database/init.sql#L28-L29)） | `JSON`（[models.py:54-55](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/models.py#L54-L55)） | SQLAlchemy 在 PostgreSQL 上生成 `JSON` 而非 `JSONB`，缺少二进制存储、索引和高效查询能力 |
| ENUM 类型名 | `question_type`（[init.sql:2](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/database/init.sql#L2)） | SQLAlchemy 默认生成 `questiontype` | 若两者同时执行会产生两个不同的枚举类型 |
| 初始数据 | admin 用户 + 示例科目 + 3 题 | 无 | Docker 环境无种子数据 |
| 索引 | 仅主键 | `id` 列额外加了 `index=True` | 无本质区别，均缺少外键索引 |

### 2.4 admin 用户密码哈希是占位符【已确认事实】

[init.sql:45-48](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/database/init.sql#L45-L48) 注释明确写道："This is a placeholder"，哈希值 `$2b$12$LQv3c1yqBWVHxkd0L9X8...9Yy9` 呈现明显的重复模式，不是 `admin123` 的真实 bcrypt 哈希。**即使 init.sql 被执行，admin 用户也无法登录。**

### 2.5 三道种子题与 QuestionOption 数据格式逐项核对【已确认事实】

应用期望的选项格式由 [schemas.py:70-72](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/schemas.py#L70-L72) 定义：

```python
class QuestionOption(BaseModel):
    id: str      # 选项标识，如 "A"/"B"/"C"/"D"
    text: str    # 选项文本
```

后端创建题目时将选项序列化为 `[{id, text}, ...]`（[questions.py:62](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/questions.py#L62)）；前端 [QuestionRenderer.vue:78](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/components/QuestionRenderer.vue#L78) 在 `v-for` 中访问 `option.id` 和 `option.text`，点击时 emit 的是 `option.id`（[QuestionRenderer.vue:43](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/components/QuestionRenderer.vue#L43)）。即**标准答案存的是选项 id（如 `"C"`），而非选项文本**。

而 [init.sql:55-57](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/database/init.sql#L55-L57) 的三道种子题使用的是完全不同的"纯文本选项 + 文本答案"格式。逐项核对如下：

| # | 题型 | init.sql options | init.sql answer | 期望 options | 期望 answer | 问题 |
|---|------|-----------------|-----------------|-------------|------------|------|
| 1 | single | `["Windows","Linux","Python","macOS"]`（纯字符串数组） | `"Python"`（选项文本） | `[{id:"A",text:"Windows"},{id:"B",text:"Linux"},{id:"C",text:"Python"},{id:"D",text:"macOS"}]` | `"C"`（选项 id） | ①options 不是对象数组，前端 `option.id`/`option.text` 均为 `undefined`，按钮渲染空白；②用户点击 emit `undefined`，判题 `"python" == "undefined"` 永假 |
| 2 | boolean | `null` | `true`（JSON 布尔，SQLAlchemy 加载为 Python `True`） | `[{id:"A",text:"正确"},{id:"B",text:"错误"}]` | `"A"` 或 `"B"` | ①options 为 null，`v-for` 不渲染任何选项，用户无法作答；②`isinstance(True, str)` 为 False，判题走到 `str(True)==str(user_answer)` 即 `"True" == ...`，永远不匹配 |
| 3 | multiple | `["React","Vue","Angular","Django"]`（纯字符串数组） | `["React","Vue","Angular"]`（文本数组） | `[{id:"A",text:"React"},{id:"B",text:"Vue"},{id:"C",text:"Angular"},{id:"D",text:"Django"}]` | `["A","B","C"]`（id 数组） | ①options 同样不是对象数组；②用户 emit 的是 id 数组 `["A","B","C"]`，集合比较 `{"React","Vue","Angular"} == {"A","B","C"}` 永假 |

**综合后果**：

- 三道种子题**无一可以正常渲染或答对**：单选/多选题选项按钮显示为空白（访问字符串的 `.id`/`.text` 得到 `undefined`），布尔题完全没有选项可点。
- 答案格式与判题逻辑全面错位：应用判题期望答案是选项 id，种子数据存的是选项文本或布尔值。
- 虽然 Docker 部署时 init.sql 不执行（见 2.2），但任何手动执行 init.sql 初始化数据库的场景都会引入这些坏数据。正确做法是将种子数据改写为 `[{"id":"A","text":"Windows"},...]` 格式，answer 改为对应的 id。

### 2.6 其他配置问题【已确认事实】

- **CORS 全开**：[main.py:16-22](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/main.py#L16-L22) 设置 `allow_origins=["*"]` 且 `allow_credentials=True`，这在 CORS 规范下是无效组合（浏览器会拒绝带凭据的跨域请求），且过于宽松。
- **硬编码默认密钥**：[auth.py:12](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/auth.py#L12) 默认 `SECRET_KEY="your-secret-key-change-in-production"`；[docker-compose.yml:40](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/docker-compose.yml#L40) 默认 `quiz-master-secret-key-2024`，均为弱默认值。
- **README 项目结构标注的根目录名为 `vibe-quiz-master`**（[README.md:63](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/README.md#L63)），与实际目录名不符（轻微）。
- **数据库连接默认回退 SQLite**（[database.py:5](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/database.py#L5)），与 README 声明的 PostgreSQL 技术栈存在隐性偏差，本地开发若不设环境变量会用 SQLite。

---

## 3. 完整调用链梳理

### 3.1 用户注册

```
前端 LoginView.vue
  └─ handleSubmit() [LoginView.vue:23]
       └─ authStore.register(username,password) [stores/auth.ts:23]
            └─ POST /api/auth/register [api/index.ts 拦截器自动加 Bearer]
                 └─ 后端 routers/auth.py: register() [auth.py:12]
                      ├─ 查询 username 是否已存在 [auth.py:14]
                      ├─ get_password_hash() → bcrypt [auth.py:24, auth.py调用]
                      ├─ db.add(user) + db.commit() [auth.py:26-27]
                      ├─ create_access_token({"sub": str(user.id)}) [auth.py:31]
                      └─ 返回 Token(access_token, user) [auth.py:32-35]
       └─ 前端存入 localStorage + Pinia [stores/auth.ts:25-27]
       └─ router.push('/') [LoginView.vue:35]
```

**职责**：`auth.py` 负责注册即登录（注册成功直接签发 token），无邮箱验证、无密码强度后端校验。

### 3.2 用户登录与 JWT 校验

```
前端 LoginView.vue → authStore.login() → POST /api/auth/login
  └─ 后端 routers/auth.py: login() [auth.py:39]
       ├─ 按 username 查 User [auth.py:40]
       ├─ verify_password() → passlib bcrypt 校验 [auth.py:41]
       └─ 成功签发 7 天有效期的 JWT [auth.py:47, auth.py:14]

后续每次请求：
  前端 axios 请求拦截器 [api/index.ts:11-17] 从 localStorage 读 token 加到 Authorization: Bearer
  └─ 后端 get_current_user() [auth.py:39-60]
       ├─ HTTPBearer 提取 token [auth.py:40]
       ├─ jwt.decode(token, SECRET_KEY, HS256) [auth.py:50]
       ├─ 取 payload["sub"] 作为 user_id [auth.py:51]
       ├─ db.query(User).filter(id==int(user_id)).first() [auth.py:57]
       └─ 返回 User 或 401
```

**已确认事实**：
- Token 有效期 7 天（[auth.py:14](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/auth.py#L14)），无刷新机制。
- `get_current_user` 每个受保护请求都会查一次数据库（[auth.py:57](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/auth.py#L57)），无法吊销已签发 token（无黑名单）。
- 前端路由守卫仅判断 token 是否存在（[router/index.ts:64](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/router/index.ts#L64)），不校验有效性；过期 token 靠 API 返回 401 后由响应拦截器清除并跳转（[api/index.ts:23-29](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/api/index.ts#L23-L29)）。

### 3.3 科目管理与归属控制

| 操作 | 前端 | 后端接口 | 归属控制 |
|------|------|----------|----------|
| 列表 | HomeView → subjectStore.fetchSubjects() | `GET /api/subjects` [subjects.py:12](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/subjects.py#L12) | `filter(user_id==current_user.id)` ✓ |
| 详情 | SubjectView → `GET /api/subjects/{id}` | [subjects.py:23](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/subjects.py#L23) | 双条件 id+user_id ✓ |
| 创建 | CreateSubjectModal → POST | [subjects.py:38](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/subjects.py#L38) | `user_id=current_user.id` ✓ |
| 更新 | — | [subjects.py:56](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/subjects.py#L56) | id+user_id 过滤 ✓ |
| 删除 | — | [subjects.py:82](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/subjects.py#L82) | id+user_id 过滤 ✓ |

### 3.4 题目管理与归属控制

所有题目接口通过 `JOIN Subject` 并过滤 `Subject.user_id == current_user.id` 来防越权：

- 列表：[questions.py:18-20](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/questions.py#L18-L20)
- 详情：[questions.py:35-38](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/questions.py#L35-L38)
- 创建：先校验 subject 归属（[questions.py:51-56](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/questions.py#L51-L56)）再插入
- 更新/删除：JOIN 过滤（[questions.py:79-82](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/questions.py#L79-L82)、[questions.py:108-111](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/questions.py#L108-L111)）

**已确认事实**：题目级越权（IDOR）防护是完整的。用户无法通过篡改 question_id 访问他人题目。

### 3.5 开始练习

```
PracticeView.vue onMounted [PracticeView.vue:13]
  └─ practiceStore.startPractice(subjectId) [stores/practice.ts:21]
       └─ POST /api/practice/start {subject_id}
            └─ 后端 start_practice() [practice.py:12]
                 ├─ 校验科目归属 [practice.py:19-24]
                 ├─ 查询该科目全部题目（按 created_at 升序）[practice.py:27-29]
                 ├─ 无题目返回 400 [practice.py:31-32]
                 └─ 返回 PracticeQuestionsResponse {questions: [...]}
```

**关键问题见 6.1（答案泄露）。**

### 3.6 题型渲染

[QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/components/QuestionRenderer.vue) 根据 `question.type` 分两种渲染模式：

| 题型 | needsOptions | 渲染方式 | 答案数据形态 |
|------|-------------|----------|-------------|
| `single` 单选 | 是（[L15](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/components/QuestionRenderer.vue#L15)） | 选项按钮，点击 emit 单个 optionId | `string` |
| `multiple` 多选 | 是 | 选项按钮，切换选中，emit string[] | `string[]` |
| `boolean` 判断 | 是 | 选项固定为"正确/错误"（A/B） | `string`（"A"或"B"） |
| `fill` 填空 | 否 | textarea（2 行），emit 文本 | `string` |
| `essay` 简答 | 否 | textarea（6 行），emit 文本 | `string` |

- 练习模式下 `showAnswer=false`（[PracticeView.vue:86](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/PracticeView.vue#L86)），选项可点击。
- 结果模式下 `showAnswer` 由开关控制（[PracticeResultView.vue:41-43](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/PracticeResultView.vue#L41-L43)），正确选项高亮绿色、错选红色、填空题显示参考答案（[QuestionRenderer.vue:142-145](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/components/QuestionRenderer.vue#L142-L145)）。

### 3.7 答案提交（特殊的架构设计）

```
PracticeView.vue 点击"提交答案" [PracticeView.vue:24-30]
  └─ 仅做路由跳转 router.push('/practice/{id}/result')  ← 注意：此时还没提交！
       └─ PracticeResultView.vue onMounted [PracticeResultView.vue:33-39]
            └─ practiceStore.submitPractice() [stores/practice.ts:56]
                 ├─ 从 Pinia answers Map 构造 answersData [stores/practice.ts:57-60]
                 └─ POST /api/practice/submit {subject_id, answers}
                      └─ 后端 submit_practice() [practice.py:37]
```

**已确认事实——提交触发点在结果页 `onMounted`**，而非"提交答案"按钮点击时。这带来了多个问题（见 6.2、6.3）。

### 3.8 服务端判题

核心判题逻辑位于 [practice.py:63-89](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L63-L89)：

```python
for answer_item in data.answers:
    question = question_map.get(answer_item.question_id)
    if not question:
        continue                                    # ① 找不到题目→静默跳过
    correct_answer = question.answer
    user_answer = answer_item.user_answer

    if isinstance(correct_answer, list) and isinstance(user_answer, list):
        is_correct = set(correct_answer) == set(user_answer)   # 多选：集合相等
    elif isinstance(correct_answer, str) and isinstance(user_answer, str):
        is_correct = correct_answer.strip().lower() == user_answer.strip().lower()  # 其他：去空格+不区分大小写
    else:
        is_correct = str(correct_answer) == str(user_answer)   # 类型不匹配：字符串化比较
```

判题特征：
- 多选题用集合比较，顺序无关、必须完全一致（多选少选均错）。
- 单选/判断/填空/简答统一用"去首尾空格 + 转小写"精确匹配。
- **简答题也是精确字符串匹配**（见 6.4）。
- 判题不依赖 `question.type`，只看 answer 的数据形态（list vs str），属于数据驱动而非类型驱动。

### 3.9 练习记录落库

[practice.py:91-100](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L91-L100)：

```python
record = PracticeRecord(
    user_id=current_user.id,
    subject_id=data.subject_id,
    total_count=len(details),        # = 成功匹配到题目的提交条数
    correct_count=correct_count,
    answers=[d.model_dump() for d in details]   # 含 question_id/user_answer/is_correct
)
db.add(record)
db.commit()
```

- 返回 `PracticeResult(correct_count, total_count, details)`，**不返回正确答案**（[schemas.py:119-128](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/schemas.py#L119-L128)）。
- 记录中不存正确答案，只存用户答案和对错标记。

### 3.10 统计生成

[stats.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/stats.py)：

- `GET /api/stats/overview`（[stats.py:12](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/stats.py#L12)）：查当前用户所有科目，对每个科目查全部 PracticeRecord，在 Python 中累加 practice_count、question_count、correct_count，计算正确率。
- `GET /api/stats/subject/{id}`（[stats.py:65](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/stats.py#L65)）：查单科目的所有练习记录。
- `GET /api/practice/history`（[practice.py:109](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L109)）：最近 50 条练习记录。

---

## 4. 数据模型与状态变化

### 4.1 ORM 模型（[models.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/models.py)）

```
User (1) ──< Subject (1) ──< Question
  │                │
  │                └──< PracticeRecord >── User
  └──────────────────────────┘
```

| 模型 | 关键字段 | 关系/级联 |
|------|----------|-----------|
| [User](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/models.py#L16) | id, username(唯一), password_hash, created_at | subjects、practice_records 均 `cascade="all, delete-orphan"` |
| [Subject](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/models.py#L28) | id, user_id(FK), name, description, icon, created_at | questions、practice_records 级联删除；`question_count` 是 @property（触发懒加载） |
| [Question](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/models.py#L47) | id, subject_id(FK), type(ENUM), content, options(JSON), answer(JSON NOT NULL), explanation | subject 多对一 |
| [PracticeRecord](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/models.py#L62) | id, user_id, subject_id, total_count, correct_count, answers(JSON), created_at | user、subject 多对一；`accuracy` @property 计算百分比 |

### 4.2 状态变化

- **用户态**：未登录 → 注册/登录（获 JWT）→ 受保护接口可访问 → 退出（清 localStorage）。后端无登录态会话，完全靠无状态 JWT。
- **练习态**（全部在前端 Pinia 内存中，[stores/practice.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/stores/practice.ts)）：空 → startPractice 加载题目 → setAnswer 累积答案 Map → 提交 → reset。**刷新页面即丢失全部练习进度**，因为状态不持久化。
- **题目数据态**：题目一经创建，answer 字段永久存储在后端；练习时从 DB 读取并（通过有缺陷的 schema）返回前端。
- **记录态**：每次提交新增一条 PracticeRecord，不可变（无更新/删除接口）。删除 Subject 会级联删除其下所有 PracticeRecord。

---

## 5. 事务范围与信任边界

### 5.1 事务范围【已确认事实】

- 所有写操作使用 `get_db()` 依赖（[database.py:21-26](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/database.py#L21-L26)）提供的 Session，`autocommit=False, autoflush=False`。
- 每个端点内的多次操作在**同一个事务**中，最后显式 `db.commit()`。
- `submit_practice` 的事务边界（[practice.py:43-100](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L43-L100)）：
  - 查 Subject（SELECT）
  - 查 Questions（SELECT IN）
  - 内存判题
  - INSERT PracticeRecord
  - COMMIT
- 若 commit 前抛异常，事务回滚，记录不入库。但**判题过程本身无事务问题**（纯读+计算）。
- 无幂等键设计，同一答案重复 POST 会产生多条 PracticeRecord。

### 5.2 信任边界

```
┌─────────────────┐  ①不可信   ┌──────────────────┐  ②认证后   ┌──────────────┐
│ 浏览器/客户端    │ ─────────→ │ FastAPI 后端      │ ─────────→ │ PostgreSQL   │
│ - localStorage  │  HTTPS/JWT │ - JWT 解码        │  内网/Docker│ (quiz-network)│
│ - 可改请求/响应  │            │ - 归属校验        │            │ 不对外暴露    │
│ - 可见所有 JSON │ ←───────── │ - 服务端判题      │ ←───────── │              │
└─────────────────┘   返回数据  └──────────────────┘   数据可信  └──────────────┘
```

- **边界①（客户端↔后端）**：不可信。客户端可篡改任意请求字段。后端确实在科目/题目/统计接口做了归属校验（可信），但：
  - 正确答案在"开始练习"响应中越过信任边界发给了客户端（见 6.1）。
  - 提交内容（question_id、user_answer）完全由客户端控制，后端做了归属校验但未校验题目数量完整性（见 6.2）。
  - **JWT 签名密钥是信任边界的基石**：后端通过验签确认 `sub` 中的用户身份可信。但默认密钥公开在代码仓库中（见 6.7），攻击者可自行签发任意 `sub`，使边界①的认证形同虚设——归属校验虽在代码中存在，却以伪造身份执行。
- **边界②（后端↔数据库）**：可信，走 Docker 内部网络 `quiz-network`，DB 端口未对外映射。
- **前端路由守卫不是信任边界**：仅为 UX 优化，任何人可直接调 API。

---

## 6. 重点安全与正确性分析

### 6.1 【严重】正确答案在开始练习时被提前返回【已确认事实】

**证据链**：

1. [schemas.py:75-81](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/schemas.py#L75-L81) `QuestionBase` 定义了 `answer: Union[str, List[str]]` 和 `explanation`。
2. [schemas.py:95-101](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/schemas.py#L95-L101) `Question` 继承 `QuestionBase`，**未排除 answer/explanation**。
3. [schemas.py:131-132](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/schemas.py#L131-L132) `PracticeQuestionsResponse.questions: List[Question]`。
4. [practice.py:34](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L34) `start_practice` 直接把 ORM Question 列表返回，FastAPI 按 `Question` schema 序列化。
5. 前端 [types/index.ts:9-18](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/types/index.ts#L9-L18) `Question` 接口也包含 `answer` 和 `explanation`，[PracticeView.vue:86](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/PracticeView.vue#L86) 只是把 `showAnswer` 设为 `false` 来"隐藏"，但数据已在内存/网络响应中。

**影响**：任何用户开始练习后，打开浏览器开发者工具查看 `/api/practice/start` 的响应，即可看到每道题的正确答案和解析。练习的考核意义完全丧失。题目管理接口返回答案是合理的（题目本就是用户自己创建的），但练习接口应当使用**不包含 answer/explanation 的独立 schema**。

#### 6.1.1 修复方案：移除练习答案后，submit 接口与结果页如何安全显示答案

修复答案泄露的第一步是**让 `/api/practice/start` 不返回 answer/explanation**，这一点没有争议。但"提交后再返回答案"本身**不能**简单等同于"无法作弊"——当前代码没有练习会话（attempt）的概念，用户可以先提交一份空/乱答的答卷拿到正确答案，再立刻重新开始练习并按答案作答，从而刷出满分。因此，在 submit 响应中下发答案必须以下列三个服务端机制为前提，缺一不可。

**返回答案的三个前提**：

1. **服务端题目快照（question snapshot）**：调用 `/api/practice/start` 时，服务端创建一条练习会话记录（如 `practice_sessions` 表），把本次抽取的题目 id 列表、题型、科目、创建时间固化为快照存入数据库。submit 时只接受快照中的 question_id，题目在练习期间被增删改不影响本次会话。这同时修复了 6.2（漏题不计）和 6.3（重复题计分）问题。
2. **一次性提交（one-time submission）**：会话有明确状态机（`in_progress → submitted`），submit 将状态从 `in_progress` 改为 `submitted`，已提交的会话再次 submit 必须被拒绝（返回 409 而非重复创建 PracticeRecord）。这防止"先提交空答案换答案、再重练刷分"。
3. **幂等与完整性校验（idempotency & completeness）**：submit 请求体必须携带会话 id（幂等键）；服务端校验提交的 question_id 集合与快照完全一致——不能少（漏答）、不能多（越权提交其他科目题目）、不能重复。校验失败返回 400，不落库。判题、写 PracticeRecord、更新会话状态应在同一事务内完成。

**第一步：后端新增无答案的练习题目 schema**（[schemas.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/schemas.py)）

```python
class PracticeQuestion(BaseModel):
    id: int
    subject_id: int
    type: QuestionType
    content: str
    options: Optional[List[QuestionOption]] = None
    # 故意不包含 answer 和 explanation
    created_at: datetime

    class Config:
        from_attributes = True

class PracticeQuestionsResponse(BaseModel):
    session_id: int                 # 新增：服务端返回会话 id，作为后续 submit 的幂等键
    questions: List[PracticeQuestion]   # 原来是 List[Question]
```

`start_practice`（[practice.py:12-34](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L12-L34)）的 `response_model` 改为使用此 schema，FastAPI 序列化时自动剔除 answer/explanation；同时在事务内创建 `practice_sessions` 记录（状态 `in_progress`，固化 question_ids 快照）。

**第二步：submit 校验会话并在响应中携带正确答案**（[schemas.py:119-128](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/schemas.py#L119-L128)）

```python
class PracticeSubmit(BaseModel):
    session_id: int                          # 新增：替代 subject_id 作为幂等键
    answers: List[PracticeAnswerItem]

class PracticeAnswerResult(BaseModel):
    question_id: int
    user_answer: Union[str, List[str]]
    is_correct: bool
    correct_answer: Union[str, List[str]]   # 提交成功后才下发
    explanation: Optional[str] = None        # 提交成功后才下发

class PracticeResult(BaseModel):
    record_id: int
    correct_count: int
    total_count: int
    details: List[PracticeAnswerResult]
```

submit 端点的处理顺序应为（全部在同一事务内）：
1. 按 `session_id` 查会话，校验归属（session.user_id == current_user.id）、状态必须为 `in_progress`，否则 409。
2. 校验提交的 question_id 集合与会话快照**完全一致**（不少、不多、不重复），否则 400。这一条直接修复 6.2 和 6.3。
3. 查询题目、判题、构造 details（此时从内存中的 question 对象填入 `correct_answer=question.answer` 和 `explanation=question.explanation`，无需额外查询）。
4. INSERT PracticeRecord、UPDATE session SET status='submitted'、COMMIT。
5. 返回含正确答案的 PracticeResult。

只有完成上述校验后下发答案才是安全的：用户无法通过重复提交"刷"答案，无法通过漏答提高正确率，也无法在拿到答案后修改本次答卷（会话已终结）。归属校验仍然生效：会话与 subject 绑定，只返回该会话内题目的答案。

**第三步：前端类型与结果页改造**

1. [types/index.ts:40-44](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/types/index.ts#L40-L44) `PracticeAnswer` 增加 `correct_answer` 和 `explanation` 字段；practice store 增加 `sessionId`。
2. [types/index.ts:9-18](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/types/index.ts#L9-L18) `Question` 接口中的 `answer`/`explanation` 改为可选（`answer?`、`explanation?`），因为练习接口不再返回它们。
3. [QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/components/QuestionRenderer.vue) 新增一个 prop（如 `correctAnswer?: string | string[]`），`isCorrect()`（[L25-30](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/components/QuestionRenderer.vue#L25-L30)）和参考答案展示区（[L142-145](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/components/QuestionRenderer.vue#L142-L145)）优先使用 `correctAnswer` prop，回退到 `question.answer`（题目管理页仍需要从 question 取答案）。
4. [PracticeResultView.vue:168-172](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/PracticeResultView.vue#L168-L172) 遍历题目时，从 `result.details` 中按 `question_id` 查找对应的 `correct_answer`/`explanation`/`is_correct`，传给 QuestionRenderer，而不是依赖 `practiceStore.questions[].answer`。

**第四步：结果页硬刷新不会提交空答卷——而是返回 422【已确认事实】**

当前结果页在 `onMounted` 触发提交（[PracticeResultView.vue:33-39](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/PracticeResultView.vue#L33-L39)），调用 [stores/practice.ts:56-68](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/stores/practice.ts#L56-L68) 的 `submitPractice()`。硬刷新（Ctrl+F5）后 Pinia 内存状态全部重置：

- `subjectId.value` 回到初始值 `null`（[stores/practice.ts:10](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/stores/practice.ts#L10)）
- `answers.value` 回到空 `Map`，构造出的 `answersData` 为 `[]`（[stores/practice.ts:57-60](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/stores/practice.ts#L57-L60)）
- 实际发出的请求体是 `{subject_id: null, answers: []}`

后端 [PracticeSubmit](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/schemas.py#L114-L116) 定义 `subject_id: int`（非 Optional），Pydantic v2 收到 `null` 会直接校验失败，返回 **HTTP 422 Unprocessable Entity**，请求根本不会进入 [submit_practice](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L37) 函数体。

因此**硬刷新不会产生一条 total_count=0 的空练习记录**——这与 6.2 中"空 answers 列表会创建空记录"的场景不同：6.2 描述的是 `subject_id` 合法（如正常流程中未答任何题就点提交）时，空 answers 会落库；而硬刷新时 `subject_id` 为 `null`，在 Pydantic 层即被拦截。用户看到的是结果页 loading 后报错（前端无 422 的友好处理，会一直停在"计算结果中..."或进入 catch 逻辑）。

建议的根治方式仍是将提交移到"提交答案"按钮点击时（[PracticeView.vue:24-30](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/PracticeView.vue#L24-L30)），把 `submitPractice()` 的返回结果通过 Pinia 或路由 state 传给结果页；结果页只负责展示，不再在 `onMounted` 触发提交。若要支持刷新后仍可查看结果，可让 submit 返回的 `record_id` 存入路由 query，结果页通过新增的 `GET /api/practice/records/{id}` 接口拉取已落库的结果（该接口同样需做 user_id 归属校验）。引入会话 id 后，刷新结果页时若本地无 sessionId/result，应直接重定向回科目页而非尝试提交。

### 6.2 【严重】遗漏作答不影响正确率，可用来刷分【已确认事实】

**证据链**：

1. 前端 [stores/practice.ts:57](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/stores/practice.ts#L57) 只把 `answers` Map 中已作答的题目构造成提交数据，未作答的题目根本不发送。
2. 后端 [practice.py:52](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L52) `question_ids = [a.question_id for a in data.answers]` 完全基于提交内容。
3. [practice.py:63-66](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L63-L66) 找不到题目就 `continue` 跳过。
4. [practice.py:95](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L95) `total_count=len(details)`，只计成功匹配的题数。
5. 后端**没有**比对"该科目实际题目总数"与"提交答案数"，未作答的题既不算对也不算错，直接被忽略。

**影响**：
- 用户只答有把握的题，跳过不会的，可获得 100% 正确率。
- 统计中的 `total_questions` 只反映作答数而非科目实际题数（见 7.1）。
- 极端情况下提交空 answers 也会创建一条 total_count=0 的记录并返回 200（[practice.py:92-106](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L92-L106)）。注意此场景要求 `subject_id` 是合法整数；若 `subject_id` 为 `null`（如结果页硬刷新），Pydantic 会直接返回 422，不会进入此分支（见 6.1.1 第四步）。

### 6.3 【中等】重复提交的 question_id 会被重复计分【已确认事实】

**证据链**：

1. [practice.py:63](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L63) `for answer_item in data.answers` 遍历列表，未对 question_id 去重。
2. 每次匹配成功都 `correct_count += 1`（[L83](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L83)）并 append 到 details（[L85](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L85)）。
3. Pydantic schema `PracticeSubmit.answers: List[PracticeAnswerItem]`（[schemas.py:114-116](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/schemas.py#L114-L116)）无唯一约束。

**影响**：前端因用 Map 天然去重不会触发，但恶意客户端可在 answers 数组中塞入同一 question_id 的多条正确答案，使 correct_count 和 total_count 同步虚高（正确率不变但答题总量造假），或塞入错误答案拉低正确率。另外，由于提交触发在结果页 `onMounted`，若组件被重复挂载（如开发环境热更新、在结果页与其他页之间来回切换且 Pinia 状态未丢），同一批 answers 可能被重复提交产生多条记录；但硬刷新会因 `subjectId` 重置为 `null` 而被 Pydantic 拦截为 422，不会产生重复记录（见 6.1.1 第四步）。

### 6.4 【中等】简答题/填空题判题方式不合理【已确认事实】

- [practice.py:78](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L78) 对所有字符串答案（含 essay 简答、fill 填空）使用精确匹配（忽略大小写和首尾空格）。
- 简答题本质上无法用精确字符串匹配判定，README 宣称支持"简答题"（[README.md:47](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/README.md#L47)），但实际只有与参考答案逐字一致才算对。
- 填空题若存在多个可接受答案（如"北京/北京市"），无法表达。
- **合理推断**：当前设计更像把简答题当作"参考答案对照"，但 UI 上直接判对错会误导用户。

### 6.5 越权访问分析

**科目/题目/练习/统计——业务层归属过滤完整**：
- subjects、questions、practice、stats 所有端点都通过 `user_id == current_user.id` 或 JOIN Subject 过滤（见 3.3、3.4）。
- 即使篡改 path 中的 subject_id/question_id，不属于当前用户的资源会返回 404。
- **但这一防线在默认密钥场景下会被完全绕过——见 6.7（JWT 伪造）**：一旦攻击者能伪造任意 `sub`，`get_current_user` 会直接返回任意用户对象，后续所有归属过滤都以该伪造身份执行，等于无防护。

**已确认的细节问题**：
- [stats.py:78](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/stats.py#L78) 科目不存在时返回 HTTP 200 + `{"error":"科目不存在"}`，而非 404，与其他接口不一致，且前端未处理该错误体。
- `submit_practice` 中，提交不属于本科目的 question_id 会被静默跳过（[practice.py:65-66](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L65-L66)），不报错。这虽不会泄露数据，但可能让客户端误以为提交成功。

### 6.6 其他安全问题【已确认事实】

- **无登录限流/防爆破**：`/api/auth/login` 无限流、无锁定机制。
- **后端无密码强度校验**：[schemas.py:20-21](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/schemas.py#L20-L21) `UserCreate.password: str` 无最小长度；前端有 6 位校验（[LoginView.vue:18](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/LoginView.vue#L18)）但可绕过。
- **后端无用户名校验**：长度/字符规则全在前端，可绕过。
- **Token 存 localStorage**：存在 XSS 窃取风险（项目无 CSP 头）。这是常见取舍，但应知悉。
- **无安全响应头**：HSTS、CSP、X-Frame-Options 等均未设置。

### 6.7 【严重】默认 SECRET_KEY 可伪造任意用户身份【已确认事实】

JWT 使用 HS256 对称签名，签名密钥来自环境变量 `SECRET_KEY`，但有两个公开的默认值：

- 本地开发默认：`"your-secret-key-change-in-production"`（[auth.py:12](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/auth.py#L12)）
- Docker Compose 默认：`"quiz-master-secret-key-2024"`（[docker-compose.yml:40](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/docker-compose.yml#L40)，使用 `${SECRET_KEY:-quiz-master-secret-key-2024}` 语法，未设环境变量时取默认值）

**攻击链**：

1. JWT payload 仅包含 `{"sub": str(user.id), "exp": ...}`（[auth.py:31](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/auth.py#L31)、[auth.py:35](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/auth.py#L35)），其中 `sub` 直接是用户主键 id。
2. `get_current_user`（[auth.py:48-59](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/auth.py#L48-L59)）解码 token 后，用 `payload.get("sub")` 取 user_id，`int(user_id)` 后直接查库返回 User，**没有任何额外校验**（如 token 版本、session 比对）。
3. 攻击者用已知默认密钥在本地用 `python-jose` 或任意 JWT 库签发 `{"sub": "1"}`（或任意目标用户 id）的 token。
4. 携带该 token 调用任意受保护接口，后端验签通过（因为密钥相同），返回对应用户的数据。

**PoC（概念验证，不需要知道任何密码）**：

```python
from jose import jwt
token = jwt.encode(
    {"sub": "1", "exp": 9999999999},
    "quiz-master-secret-key-2024",   # docker-compose 默认值
    algorithm="HS256"
)
# 在 Authorization: Bearer <token> 中即可访问 user_id=1 的全部数据
```

**影响范围**：

- **完全绕过认证与归属控制**：6.5 节所述的所有 `user_id` 过滤都以伪造身份执行，攻击者可读取/修改/删除任意用户的科目、题目，查看任意用户的练习记录和统计。
- **与答案泄露叠加**：攻击者可先伪造其他用户身份，再调 `/api/practice/start` 获取其所有题目的正确答案。
- **默认密钥写在代码仓库中**，任何能看到源码（含本仓库）的人都知道该密钥；若部署时未显式设置 `SECRET_KEY` 环境变量，漏洞即存在。

**修复建议**：

- 启动时检查 `SECRET_KEY` 是否已从默认值更改，未更改则拒绝启动或强制生成随机密钥并打印警告。
- 在 [docker-compose.yml:40](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/docker-compose.yml#L40) 中移除默认值，改为 `${SECRET_KEY:?SECRET_KEY is required}`，强制部署者设置。
- 密钥长度应 ≥ 32 字节随机值；可考虑增加 token 版本字段以支持吊销。

---

## 7. 统计口径与性能分析

### 7.1 统计口径准确性问题

| 问题 | 证据 | 影响 |
|------|------|------|
| 统计基于"已作答"题数，非科目总题数 | [practice.py:95](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L95) total_count 只计提交且匹配的题 | 用户可通过跳题刷高正确率（见 6.2） |
| 重复练习同一批题会累计计入总答题数 | [stats.py:35-36](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/stats.py#L35-L36) 直接 sum 所有记录 | 总答题数可被任意刷高；总正确率是"所有次作答的平均"，非"知识点掌握度" |
| 无练习记录的科目不出现 | [stats.py:38](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/stats.py#L38) `if practice_count > 0` | 用户有科目但没练习时，统计页空，无法看到科目列表 |
| 删除科目级联删除历史记录 | [models.py:40](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/models.py#L40) cascade | 删除科目后历史统计丢失，可能让用户误以为数据出错 |
| 正确率用整数 round | [models.py:78](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/models.py#L78)、[stats.py:39](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/stats.py#L39) | 精度到 1%，可接受 |

### 7.2 性能问题

**（1）Subject.question_count 导致 N+1 查询【已确认事实】**

- [models.py:42-44](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/models.py#L42-L44)：
  ```python
  @property
  def question_count(self):
      return len(self.questions)
  ```
- `self.questions` 是懒加载关系，访问时触发 `SELECT * FROM questions WHERE subject_id=?`，并把所有 Question ORM 对象加载进内存，仅为了 `len()`。
- `list_subjects` 返回 N 个科目时，Pydantic 序列化每个 Subject 都会访问 `question_count`，产生 **1 + N 次查询**。
- 应改为 SQL 聚合 `func.count(Question.id)` 或 `column_property`。

**（2）统计接口 N+1 + 全表加载【已确认事实】**

- [stats.py:18-32](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/stats.py#L18-L32)：先查所有 subjects，再对每个 subject 单独 `db.query(PracticeRecord).filter(...).all()`，把该科目的**所有记录**加载到内存，再用 Python `sum()` 累加。
- M 个科目产生 1+M 次查询；记录数大时内存和延迟都会恶化。
- 应使用 `GROUP BY subject_id` + `func.count/func.sum` 一条聚合查询完成。

**（3）缺少数据库索引【已确认事实】**

init.sql 和 models.py 均未对以下外键/过滤字段建索引：
- `subjects.user_id`
- `questions.subject_id`
- `practice_records.user_id`、`practice_records.subject_id`

数据量增长后，列表过滤、JOIN 归属校验、统计聚合都会走顺序扫描。

**（4）无分页【已确认事实】**

- `GET /api/subjects`（[subjects.py:12](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/subjects.py#L12)）、`GET /api/questions`（[questions.py:12](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/questions.py#L12)）一次性返回全部。
- 练习历史硬编码 `limit(50)` 但无 offset 分页（[practice.py:116](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L116)）。

**（5）每次鉴权查库**：`get_current_user` 每请求查 User 表（[auth.py:57](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/auth.py#L57)），高并发下是热点。可考虑缓存或短期内存缓存，但需权衡吊销实时性。

---

## 8. 最值得补测的场景

按优先级排列：

### P0（安全/正确性阻断级）

1. **练习开始接口是否返回 answer/explanation**：断言 `POST /api/practice/start` 响应体中不含 answer、explanation 字段（当前会失败——正是 6.1 的 bug）。
2. **跳题刷分**：科目有 10 题，只提交 1 道正确答案，断言 `total_count==10` 而非 `1`，正确率为 10% 而非 100%（当前会失败——6.2）。
3. **重复 question_id 提交**：answers 中同一 question_id 出现两次，断言 total_count 不重复计（当前会失败——6.3）。
4. **空答案提交**：提交空 answers 列表，断言返回 400 而非 200，且不产生 PracticeRecord。
5. **越权访问**：用户 A 的 token 访问用户 B 的 subject_id/question_id，断言全部 404；提交含 B 科目的 question_id 断言被拒绝而非静默跳过。
6. **默认密钥伪造 JWT**：用代码仓库中的默认 `SECRET_KEY`（`quiz-master-secret-key-2024` / `your-secret-key-change-in-production`）本地签发 `{"sub":"<其他用户id>"}` 的 token，断言后端拒绝（返回 401）而非通过（当前会通过——6.7）。同时增加启动检查测试：未自定义 SECRET_KEY 时应拒绝启动。
7. **种子题数据格式兼容**：用 init.sql 的三道种子题数据（纯字符串 options 数组、null options、布尔 answer）调用题目接口，断言被 schema 校验拒绝或正确转换；验证通过正常 UI 创建的题目 options 一定是 `[{id,text}]` 格式（当前 init.sql 种子数据与 QuestionOption 不兼容——2.5）。

### P1（数据一致性/判题）

8. **布尔题端到端**：通过 UI 创建布尔题（答案 A=正确/B=错误），练习选择后判题正确。
9. **多选题边界**：全选正确、少选、多选、顺序打乱，断言判题符合预期。
10. **填空题大小写/空格**：大小写不同、首尾有空格应判对；中间多余空格、近义表达的预期行为需明确。
11. **简答题判题策略**：明确简答题应"不自动判对错/待人工复核"还是"关键词匹配"，补充对应测试。
12. **科目删除级联**：删除有练习记录的科目后，统计接口不再包含该科目数据，且不报错。

### P2（健壮性/流程）

13. **结果页硬刷新**：在 `/practice/:id/result` 硬刷新，当前行为是 Pinia 重置导致 `subjectId=null`，POST body 为 `{subject_id:null,answers:[]}`，后端 Pydantic 校验失败返回 422，**不会产生空练习记录**（见 6.1.1 第四步）；修复后应断言：结果页不在 onMounted 提交，无会话数据时重定向回科目页，且永远不发送 subject_id 为 null 的请求。
14. **合法 subject_id + 空 answers**：与上一场景区分——在正常练习流程中一道题不答直接构造 `{subject_id:<合法id>, answers:[]}` 调用 submit，当前会落库一条 total_count=0 的记录（见 6.2）；修复后应断言返回 400 且不产生记录。
15. **直接访问结果页 URL**：未经过练习直接访问结果页，断言不产生空记录且有友好提示。
16. **练习中途退出再进入**：退出练习后 answers Map 被 reset，重新开始应是全新空白会话。
17. **token 过期**：携带过期 token 访问受保护接口，断言 401 并被前端拦截器跳转登录。
18. **并发/重复提交**：同一用户同一科目并发提交两次，当前会产生两条 PracticeRecord；引入会话一次性提交后，断言第二次返回 409 且不产生重复记录。

### P3（性能/非功能）

19. **N+1 验证**：科目列表接口在 50 个科目、每科 100 题时的查询计数（应通过 SQL 日志或 pytest 断言 query count）。
20. **大科目练习**：单科目 1000 题时 start_practice 的响应时间与 payload 大小。
21. **统计聚合性能**：10000 条 PracticeRecord 时 overview 接口耗时。
22. **弱密码/超长用户名**：后端校验边界（当前缺失）。

---

## 9. 适合扩展功能的模块位置

| 扩展方向 | 推荐位置 | 说明 |
|----------|----------|------|
| **修复答案泄露** | 新增 `PracticeQuestion` schema 于 [schemas.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/schemas.py) 排除 answer/explanation，[practice.py:34](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L34) 改用它；submit 响应才携带 correct_answer/explanation | 仅做 start 侧脱敏是最小修复；要在 submit 响应安全下发答案，还需下一行的会话机制作为前提（见 6.1.1） |
| **练习会话/题目快照/一次性提交** | 后端新增 `practice_sessions` 表（model 放 [models.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/models.py)，字段含 user_id/subject_id/question_ids 快照/status），router 放 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py)；start 创建会话返回 session_id，submit 校验会话归属+状态+题目集合完整性后才判题落库并下发答案；前端 [stores/practice.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/stores/practice.ts) 持有 sessionId | 是"提交后返回答案"的前提，同时解决跳题刷分(6.2)、重复计分(6.3)、刷新丢进度、并发重复提交 |
| **判题策略扩展（关键词/AI/人工复核）** | 在 [practice.py:68-80](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L68-L80) 抽取 `grade_answer(question, user_answer)` 函数，后续可放到独立 `grader.py`；对 essay 题型增加"待批改"状态 | 建议新增 PracticeRecord.status 字段 |
| **题目乱序/随机出题** | 会话创建时在服务端生成乱序后的 question_ids 快照并存入 practice_sessions（而非 [practice.py:27-29](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py#L27-L29) 直接按 created_at 返回全部）；前端按快照顺序渲染 | 有了会话快照后随机出题才安全，否则题目集合可变 |
| **分页** | [subjects.py:12](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/subjects.py#L12)、[questions.py:12](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/questions.py#L12) 增加 `page/page_size` 参数；schema 增加分页响应模型 | |
| **统计聚合优化与趋势** | [stats.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/stats.py) 改用 SQL `GROUP BY`；可新增按日/周分组接口；前端 [StatsView.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/StatsView.vue) 增加折线图 | |
| **刷新 Token / 吊销** | [auth.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/auth.py) 增加 refresh token 与黑名单（或缩短 access token 有效期） | |
| **题库标签/难度/搜索** | [models.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/models.py) Question 增加 tags/difficulty 字段；[questions.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/questions.py) 增加过滤参数 | |
| **多题型组件扩展** | [QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/components/QuestionRenderer.vue) 的 `needsOptions` 分支和 [QuestionFormView.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/QuestionFormView.vue) 的 `typeOptions`/`handleTypeChange` 是新增题型的前端入口；后端 QuestionType 枚举需同步 | |
| **数据库迁移** | 引入 Alembic，替代 [main.py:7](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/main.py#L7) 的 `create_all`，并修复 init.sql 未挂载问题（在 [docker-compose.yml](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/docker-compose.yml) db 服务加 volume 挂载） | |

---

## 10. 新人推荐阅读顺序

按"先建立全局观，再深入核心链路，最后看周边"的原则：

### 第一阶段：理解全局（约 30 分钟）

1. **[README.md](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/README.md)** —— 了解功能定位与技术栈（注意部分描述与实际有出入，以源码为准）。
2. **[docker-compose.yml](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/docker-compose.yml)** —— 理解三个服务（db / backend / frontend）如何编排、网络与环境变量。
3. **[backend/app/main.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/main.py)** —— 后端入口，看 CORS、路由挂载、启动建表。
4. **[frontend/src/main.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/main.ts)** + **[App.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/App.vue)** + **[router/index.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/router/index.ts)** —— 前端入口、路由表与守卫。

### 第二阶段：后端核心链路（约 1.5 小时）

5. **[backend/app/database.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/database.py)** —— 引擎、Session、`get_db` 依赖。
6. **[backend/app/models.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/models.py)** —— 四张表结构与关系，**这是理解全局数据的钥匙**。
7. **[backend/app/schemas.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/schemas.py)** —— 请求/响应模型，与 models 对照看（注意 Question schema 包含 answer 是 6.1 问题根源）。
8. **[backend/app/auth.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/auth.py)** —— 密码哈希、JWT 签发、`get_current_user` 依赖。
9. **[backend/app/routers/auth.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/auth.py)** —— 注册/登录/me，最简单的端点，建议作为读 router 的起点。
10. **[backend/app/routers/subjects.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/subjects.py)** —— 标准 CRUD + 归属过滤范式，后面 questions/practice/stats 都沿用此模式。
11. **[backend/app/routers/questions.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/questions.py)** —— 注意 JOIN Subject 做归属校验的写法。
12. **[backend/app/routers/practice.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/practice.py)** —— **全项目最核心文件**：start（含答案泄露问题）、submit（判题+落库）、history。
13. **[backend/app/routers/stats.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/app/routers/stats.py)** —— 统计聚合（注意 N+1 性能问题）。

### 第三阶段：前端核心链路（约 1 小时）

14. **[frontend/src/api/index.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/api/index.ts)** —— axios 实例、token 注入与 401 拦截。
15. **[frontend/src/types/index.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/types/index.ts)** —— 与后端 schema 对应的 TS 类型。
16. **[frontend/src/stores/auth.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/stores/auth.ts)** —— 认证状态管理。
17. **[frontend/src/views/LoginView.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/LoginView.vue)** —— 登录/注册表单。
18. **[frontend/src/stores/subject.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/stores/subject.ts)** + **[HomeView.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/HomeView.vue)** —— 科目列表。
19. **[frontend/src/views/SubjectView.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/SubjectView.vue)** + **[QuestionFormView.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/QuestionFormView.vue)** —— 题目管理与编辑。
20. **[frontend/src/stores/practice.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/stores/practice.ts)** —— **练习状态机**，理解 answers Map 和提交流程。
21. **[frontend/src/views/PracticeView.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/PracticeView.vue)** + **[QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/components/QuestionRenderer.vue)** —— 答题与题型渲染。
22. **[frontend/src/views/PracticeResultView.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/PracticeResultView.vue)** —— **重点：提交发生在 onMounted**。
23. **[frontend/src/views/StatsView.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/src/views/StatsView.vue)** —— 统计图表展示。

### 第四阶段：部署与数据库（约 30 分钟）

24. **[database/init.sql](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/database/init.sql)** —— 对照 models.py 看差异（注意它在 Docker 中未被执行）。
25. **[backend/Dockerfile](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/backend/Dockerfile)** + **[frontend/Dockerfile](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/Dockerfile)** + **[frontend/nginx.conf](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/frontend/nginx.conf)** —— 镜像构建与反代。
26. **[.github/workflows/ci.yml](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Steve/.github/workflows/ci.yml)** —— CI 只做构建和健康检查，无自动化测试。

### 阅读建议

- 读 router 时，**同时打开 schemas.py 和 models.py** 对照，理解每个接口的输入输出。
- 读 practice 链路时，**前后端对照**：前端 store 发什么 → 后端 router 收什么 → 返回什么 → 前端如何消费。
- 读完后尝试回答三个问题：①开始练习时答案有没有下发？②未作答的题怎么算？③刷新结果页会发生什么？能答上来就说明理解了核心。

---

## 附录：事实与推断的区分说明

- 本报告所有标注**【已确认事实】**的结论均有具体文件+行号证据链支撑，可通过点击链接直接定位源码。
- 标注**【合理推断】**的内容基于代码行为推导其可能影响，但未实际运行验证（如"高并发下成为热点"）。
- 未标注的为基于源码的客观描述。
- 本次分析未执行项目代码、未发起任何网络请求、未修改任何业务文件，仅新建了本报告 `result.md`。
