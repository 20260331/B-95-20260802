# Quiz Master 项目源码分析报告

> 分析范围：仅阅读当前仓库源码，不修改既有代码；本报告由源码静态分析得出。所有结论尽量给出文件与函数依据，并区分“已确认事实”和“合理推断”。

## 1. 总体结论

该项目是一个单体全栈题库练习应用：

- 前端：Vue 3 + Vite + TypeScript + Pinia + Vue Router，入口见 [main.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/main.ts#L1-L12)。
- 后端：FastAPI + SQLAlchemy + PostgreSQL，入口见 [main.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/main.py#L1-L39)。
- 数据模型：User、Subject、Question、PracticeRecord，定义见 [models.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/models.py#L8-L80)。
- 核心业务链路：注册/登录 → JWT 鉴权 → 科目/题目归属过滤 → 开始练习 → 前端渲染题型 → 提交答案 → 服务端判题 → 练习记录入库 → 统计聚合。

最关键的已确认问题如下：

1. **正确答案会在练习开始和题目查询接口中提前返回**：题目模型和接口响应 schema 都包含 `answer`，`/api/practice/start` 直接返回完整 `Question`。依据见 [schemas.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/schemas.py#L75-L101)、[practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L12-L34)、[questions.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/questions.py#L12-L41)。
2. **`database/init.sql` 没有被 Docker Compose 挂载执行**：数据库服务只挂载了 PostgreSQL 数据目录，没有挂载 `./database/init.sql` 到 `/docker-entrypoint-initdb.d/`。实际表结构主要由后端启动时 `Base.metadata.create_all` 创建。依据见 [docker-compose.yml](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/docker-compose.yml#L4-L20)、[main.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/main.py#L6-L8)。
3. **提交答案不会校验题目是否完整、是否重复；正常空答卷会落库**：`total_count=len(details)`，`details` 只包含服务端能在当前科目中匹配到的答案项；用户空答整张卷子直接提交会插入 `total_count=0, correct_count=0` 的记录；而浏览器硬刷新或直接访问结果页会因 `subject_id:null` 被 schema 拦截为 422，不保存记录。依据见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L51-L100)、[schemas.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/schemas.py#L114-L116)、[practice.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/stores/practice.ts#L7-L11)。
4. **未发现通过直接 ID 越权访问他人科目的明显 IDOR**：科目、题目、练习、统计接口均在查询条件中加入当前用户 ID 或 join Subject 后过滤 user_id。依据见 [subjects.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/subjects.py#L12-L97)、[questions.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/questions.py#L12-L117)、[practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L12-L128)、[stats.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/stats.py#L12-L98)。
5. **统计口径是“提交记录中的已匹配答案数”而不是“科目题数”或“唯一题目数”**：遗漏题不计入总数，重复题会重复计入。依据见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L59-L105)、[stats.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/stats.py#L27-L54)。

---

## 2. 前端入口与调用链

### 2.1 应用启动

前端入口 [main.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/main.ts#L1-L12) 完成三件事：

1. 创建 Vue 应用。
2. 注册 Pinia。
3. 注册路由并挂载到 `#app`。

根组件 [App.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/App.vue#L1-L21) 在挂载时，如果 localStorage 中存在 token，会调用 `authStore.fetchCurrentUser()` 拉取当前用户。

### 2.2 路由与前端信任边界

路由定义见 [router/index.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/router/index.ts#L5-L71)：

- `/login` 不需要认证。
- `/`、`/subjects/:id`、`/practice/:subjectId`、`/practice/:subjectId/result`、`/stats` 等需要认证。
- 全局前置守卫只检查 `authStore.isAuthenticated`，其值来自 localStorage 是否有 token。

**已确认事实**：

- 前端路由守卫只能改善用户体验，不能作为安全边界。
- API 请求拦截器会把 localStorage token 放入 `Authorization: Bearer ...`，见 [api/index.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/api/index.ts#L10-L17)。
- API 响应拦截器遇到 401 会清除 token 并跳转登录页，见 [api/index.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/api/index.ts#L19-L31)。

**合理推断**：token 存在 localStorage，一旦发生 XSS，token 可能被读取；当前仓库未见 CSP 等 XSS 缓解配置。

### 2.3 注册/登录前端链路

登录/注册页面是 [LoginView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/views/LoginView.vue#L1-L137)：

- 前端校验用户名长度至少 3，密码长度至少 6，注册时要求两次密码一致，见 [LoginView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/views/LoginView.vue#L16-L21)。
- 提交时调用 `authStore.login()` 或 `authStore.register()`，见 [LoginView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/views/LoginView.vue#L23-L41)。

认证 store 见 [stores/auth.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/stores/auth.ts#L10-L55)：

- `login()` POST `/api/auth/login`。
- `register()` POST `/api/auth/register`。
- 成功后把 token 写入 Pinia 和 localStorage，并保存用户信息。

---

## 3. 后端入口、认证与 JWT 校验

### 3.1 应用入口

后端入口 [main.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/main.py#L1-L39)：

- 启动时执行 `Base.metadata.create_all(bind=engine)` 自动建表。
- 注册 auth、subjects、questions、practice、stats 五个 router。
- 暴露 `/api/health`。

### 3.2 注册/登录接口

认证路由见 [routers/auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/auth.py#L11-L56)。

#### 注册 `POST /api/auth/register`

调用链：

1. `register()` 接收 `UserCreate`。
2. 查询用户名是否已存在。
3. 使用 `get_password_hash()` 生成 bcrypt hash。
4. `db.add(user)`、`db.commit()`、`db.refresh(user)`。
5. `create_access_token(data={"sub": str(user.id)})` 生成 JWT。
6. 返回 access_token 和 user。

依据：注册逻辑见 [routers/auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/auth.py#L11-L35)，密码 hash 与 token 生成见 [auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/auth.py#L20-L36)。

#### 登录 `POST /api/auth/login`

调用链：

1. 按用户名查询 User。
2. 使用 `verify_password()` 校验密码。
3. 校验通过后生成 JWT。

依据见 [routers/auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/auth.py#L38-L51)。

### 3.3 JWT 校验

`get_current_user()` 位于 [auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/auth.py#L39-L60)：

- 依赖 `HTTPBearer()` 获取 Bearer token。
- 使用 `jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])` 校验签名和过期时间。
- 从 `sub` 读取 user_id，再查询数据库。
- 用户不存在则返回 401。

**已确认事实**：

- JWT 算法固定为 HS256，见 [auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/auth.py#L12-L17)。
- 默认 token 有效期 7 天，见 [auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/auth.py#L12-L15)。
- Docker Compose 中 SECRET_KEY 有默认值 `quiz-master-secret-key-2024`，可被环境变量覆盖，见 [docker-compose.yml](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/docker-compose.yml#L38-L45)。
- 代码默认 SECRET_KEY 是 `your-secret-key-change-in-production`，见 [auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/auth.py#L12-L13)。

**合理推断/风险**：

- 如果生产环境没有覆盖 SECRET_KEY，任何知道默认密钥的人都可能伪造 token。
- 当前没有 refresh token、token 吊销、密码修改后强制失效等机制。
- token 中只有 `sub` 和 `exp`，没有 issuer、audience、token version 等更强约束。

---

## 4. 数据模型与状态变化

### 4.1 数据模型

模型定义见 [models.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/models.py#L16-L80)。

| 模型 | 关键字段 | 关系 | 职责 |
|---|---|---|---|
| User | `username`、`password_hash`、`created_at` | 多个 Subject、多个 PracticeRecord | 账号主体和所有权边界 |
| Subject | `user_id`、`name`、`description`、`icon` | 属于 User，包含多个 Question/PracticeRecord | 题库分组与权限隔离单元 |
| Question | `subject_id`、`type`、`content`、`options`、`answer`、`explanation` | 属于 Subject | 题目内容、选项、正确答案、解析 |
| PracticeRecord | `user_id`、`subject_id`、`total_count`、`correct_count`、`answers` | 属于 User 和 Subject | 一次提交的判题结果与统计来源 |

### 4.2 状态变化

**已确认事实**：

- 用户注册后新增 User，密码不以明文存储，见 [routers/auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/auth.py#L21-L35)。
- 科目新增/更新/删除均以 `current_user.id` 为条件，见 [subjects.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/subjects.py#L38-L97)。
- 题目新增时先校验 Subject 归属，再写入 Question，见 [questions.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/questions.py#L44-L69)。
- 练习提交时新增 PracticeRecord，不修改 Question 和 Subject，见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L91-L106)。
- 统计接口只读 PracticeRecord 和 Subject，不生成额外统计表，见 [stats.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/stats.py#L12-L98)。

**合理推断**：系统没有“练习会话”持久化状态。开始练习只是拉取题目，真正的会话状态保存在前端 Pinia store 中；只有提交时才落库。前端退出练习会 reset，进度不保存，这与 UI 提示一致，见 [PracticeView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/views/PracticeView.vue#L36-L40)、[practice.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/stores/practice.ts#L21-L75)。

---

## 5. 科目和题目归属控制

### 5.1 科目接口

科目路由见 [subjects.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/subjects.py#L12-L97)。

| 接口 | 职责 | 归属控制依据 |
|---|---|---|
| `GET /api/subjects` | 列出当前用户科目 | `SubjectModel.user_id == current_user.id` |
| `GET /api/subjects/{id}` | 获取单个科目 | 同时按 `id` 和 `user_id` 查询 |
| `POST /api/subjects` | 创建科目 | 强制写入 `user_id=current_user.id` |
| `PUT /api/subjects/{id}` | 更新科目 | 先按 `id` 和 `user_id` 查询 |
| `DELETE /api/subjects/{id}` | 删除科目 | 先按 `id` 和 `user_id` 查询 |

### 5.2 题目接口

题目路由见 [questions.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/questions.py#L12-L117)。

| 接口 | 职责 | 归属控制依据 |
|---|---|---|
| `GET /api/questions?subject_id=...` | 列出题目 | `Question.join(Subject)` 后过滤 `Subject.user_id` |
| `GET /api/questions/{id}` | 获取单题 | join Subject 后过滤当前用户 |
| `POST /api/questions` | 创建题目 | 先校验目标 Subject 属于当前用户 |
| `PUT /api/questions/{id}` | 更新题目 | 先按题目 join Subject 查当前用户题目 |
| `DELETE /api/questions/{id}` | 删除题目 | 同上 |

**已确认事实**：题目本身没有 `user_id` 字段，后端通过 `Question.subject_id -> Subject.user_id` 建立归属关系。

### 5.3 越权访问结论

**已确认事实**：在常规接口路径下，用户不能通过传入他人的 subject_id 或 question_id 直接读取、修改、删除他人资源，因为每个接口都使用当前用户 ID 过滤。

**需要注意的信任边界**：

- 前端路由和 store 不参与授权，只负责交互；真正授权在后端。
- 题目接口的响应 schema 包含 `answer`，所以虽然不能越权读他人题目，但登录用户可以通过自己的题目接口或练习接口直接看到自己题目的答案，见 [schemas.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/schemas.py#L95-L101)。

---

## 6. 开始练习、题型渲染与答案提交链路

### 6.1 开始练习前端链路

入口通常有两个：

- 首页科目卡片的“开始练习”，见 [HomeView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/views/HomeView.vue#L28-L30)、[SubjectCard.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/components/SubjectCard.vue#L52-L58)。
- 科目详情页“开始练习”，见 [SubjectView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/views/SubjectView.vue#L47-L49)。

点击后路由进入 `/practice/:subjectId`，组件 [PracticeView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/views/PracticeView.vue#L13-L15) 在 `onMounted` 中调用 `practiceStore.startPractice(subjectId)`。

Pinia store 的 `startPractice()` 位于 [practice.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/stores/practice.ts#L21-L32)：

1. 设置 `subjectId`。
2. 清空 answers Map 和 currentIndex。
3. POST `/api/practice/start`。
4. 将返回的 questions 保存到前端内存。

### 6.2 开始练习后端链路

后端接口 `POST /api/practice/start` 见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L12-L34)：

1. 校验 subject 属于当前用户。
2. 查询该科目所有 Question，按 `created_at` 升序。
3. 如果没有题目返回 400。
4. 返回 `PracticeQuestionsResponse(questions=questions)`。

**关键问题：正确答案被提前返回。**

`PracticeQuestionsResponse.questions` 的类型是 `List[Question]`，而 `Question` schema 包含 `answer` 和 `explanation`，见 [schemas.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/schemas.py#L75-L101)、[schemas.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/schemas.py#L131-L133)。因此，用户在开始练习时通过浏览器网络面板就能看到所有答案和解析。

这不是“前端隐藏答案”的问题，而是服务端响应模型直接暴露了答案字段。

### 6.3 题型渲染

渲染组件是 [QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/components/QuestionRenderer.vue#L1-L154)。

| 题型 | `type` | 渲染方式 | 答案数据形态 |
|---|---|---|---|
| 单选题 | `single` | 选项按钮，单选 | 字符串 option id，如 `A` |
| 多选题 | `multiple` | 选项按钮，可切换 | 字符串数组，如 `['A','C']` |
| 判断题 | `boolean` | 复用选项按钮 | 字符串 option id，如 `A`/`B` |
| 填空题 | `fill` | textarea | 字符串 |
| 简答题 | `essay` | textarea | 字符串 |

依据见 [QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/components/QuestionRenderer.vue#L15-L60)、[QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/components/QuestionRenderer.vue#L75-L146)。

题目录入端 [QuestionFormView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/views/QuestionFormView.vue#L57-L75) 中：

- boolean 会生成选项 A=正确、B=错误。
- single/multiple 默认生成 A-D 四个选项。
- multiple 的 answer 初始化为数组。
- fill/essay 没有 options。

### 6.4 答案保存与提交

前端 store 使用 `Map<number, string | string[]>` 保存已作答题目的答案，见 [types/index.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/types/index.ts#L40-L51)、[practice.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/stores/practice.ts#L34-L68)。

在最后一题点击“提交答案”时，[PracticeView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/views/PracticeView.vue#L23-L30) 只是跳转到结果页；真正提交发生在结果页挂载时：

- [PracticeResultView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/views/PracticeResultView.vue#L33-L39) 调用 `practiceStore.submitPractice()`。
- `submitPractice()` 将 Map entries 转成 `{ question_id, user_answer }[]`，POST `/api/practice/submit`，见 [practice.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/stores/practice.ts#L56-L68)。

**已确认问题，需要区分四种提交场景**：

1. **正常页面空答卷提交**：用户进入练习后一道题都不作答，直接逐题点“下一题”到最后一题并点击“提交答案”。[PracticeView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/views/PracticeView.vue#L23-L30) 没有任何“必须作答”的拦截，会直接跳转到结果页；此时 store 中 `subjectId` 是合法 int（由 [startPractice](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/stores/practice.ts#L21-L32) 设置），而 `answers` Map 为空。[submitPractice](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/stores/practice.ts#L56-L68) 会发送 `{ subject_id: <合法int>, answers: [] }`，该请求通过 [PracticeSubmit](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/schemas.py#L114-L116) 校验进入 [submit_practice](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L37-L106)，最终插入一条 `total_count=0, correct_count=0` 的 PracticeRecord。
2. **SPA 内结果组件重新挂载**：用户在同一个前端应用生命周期内再次进入结果路由，而 Pinia store 中仍保留 `subjectId` 和已作答的 answers，[PracticeResultView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/views/PracticeResultView.vue#L33-L39) 的 `onMounted` 会再次调用 `submitPractice()`，因此会重复生成 PracticeRecord。
3. **浏览器硬刷新结果页**：Pinia 内存状态会重置，[practice.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/stores/practice.ts#L7-L11) 中 `subjectId` 初始值是 `null`，提交体变为 `{ subject_id: null, answers: [] }`。后端 [PracticeSubmit](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/schemas.py#L114-L116) 要求 `subject_id: int`，因此 FastAPI/Pydantic 会在进入路由函数前返回 422，不保存记录。
4. **直接访问结果页 URL**：与硬刷新相同，store 处于初始状态，请求体为 `{ subject_id: null, answers: [] }`，在 schema 校验阶段即返回 422，不进入 [submit_practice](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L37-L106)，不保存记录。

---

## 7. 服务端判题、事务范围与记录落库

### 7.1 判题接口

后端接口 `POST /api/practice/submit` 见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L37-L106)。

调用链：

1. 校验 subject 属于当前用户。
2. 从请求体 `answers` 中提取 `question_ids`。
3. 查询 `Question.id.in_(question_ids)` 且 `Question.subject_id == data.subject_id` 的题目。
4. 建立 `question_map`。
5. 遍历客户端提交的 `data.answers`：
   - 如果题目不存在或不属于该科目，跳过。
   - 如果正确答案和用户答案都是 list，则用 `set(correct_answer) == set(user_answer)` 判断多选题。
   - 如果都是 str，则 `strip().lower()` 后比较，适用于 single/boolean/fill/essay。
   - 否则使用 `str(correct_answer) == str(user_answer)`。
6. 统计 `correct_count`。
7. 创建 PracticeRecord，写入 `total_count=len(details)`、`correct_count`、`answers`。
8. `db.add(record)`、`db.commit()`。
9. 返回 `correct_count`、`total_count`、`details`。

### 7.2 事务范围

**已确认事实**：

- 注册事务：新增 User 后提交，见 [routers/auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/auth.py#L21-L28)。
- 科目增删改事务：每次操作一次 commit，见 [subjects.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/subjects.py#L38-L97)。
- 题目增删改事务：每次操作一次 commit，见 [questions.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/questions.py#L44-L117)。
- 练习提交事务：判题完成后只插入一条 PracticeRecord，见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L91-L100)。
- `SessionLocal` 配置为 `autocommit=False, autoflush=False`，请求结束关闭 session，见 [database.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/database.py#L12-L26)。

**合理推断**：练习提交的事务很简单，因为只插入一条记录，不涉及多表更新；但正因为没有服务端会话快照，提交结果依赖客户端传入的 question_id 和 user_answer，可被绕过或篡改。

### 7.3 遗漏、重复、非法题目的处理

**已确认事实**：

- 未提交的题目不会进入 `data.answers`，因此不会进入 `details`，也不会计入 `total_count`。
- 提交了不存在或不属于该科目的 question_id 时，代码 `continue` 跳过，不计入 details，也不报错，见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L63-L67)。
- 重复提交同一个 question_id 时，循环会处理多次，details 会出现多条相同 question_id，`total_count` 和 `correct_count` 会重复计算，见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L63-L89)。
- 正常页面空答卷会落库：用户进入练习后一道题未答就提交，请求体为合法 int `subject_id` 和 `answers: []`，通过 [PracticeSubmit](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/schemas.py#L114-L116) 校验后进入路由函数，因没有非空校验而插入一条 `total_count=0, correct_count=0` 的记录，见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L91-L100)。
- 浏览器硬刷新或直接访问结果页时，Pinia store 的 `subjectId` 为初始值 `null`，提交体包含 `subject_id:null`，会被 [PracticeSubmit](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/schemas.py#L114-L116) 在路由函数外拦截为 422，不保存记录。

**统计影响**：

- 正常 UI 流程下，只有用户作答过的题目会进入 answers Map，因此“未作答跳过”的题也不会计入本次结果。
- 用户空答整张卷子直接提交，会增加一次练习次数，但答题总数和正确数都是 0。
- 可以只提交部分题，统计显示的是“提交答案的题数”，而不是“科目全部题数”。
- 如果重复提交题，统计会被放大。
- SPA 内结果组件在 store 仍保留时重新挂载会重复落库；硬刷新和直接访问结果页则返回 422，不落库、不影响统计。

### 7.4 判题准确性

**已确认事实**：

- 多选题使用 set 比较，不考虑选项顺序，但也不校验是否有重复选项或额外非法选项；set 相等即正确，见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L73-L75)。
- 单选、判断、填空、简答都走字符串 `strip().lower()` 比较，见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L76-L78)。
- 简答题被自动判题为精确字符串匹配，不支持人工评分或关键词评分。
- 填空题只做小写和首尾空白归一化，不处理中文标点、英文标点、全角半角、多个可接受答案等情况。

**合理推断**：对单选/判断题，前端通常提交 option id；只要题目录入正确，判题可用。对填空/简答题，精确匹配会造成较高的误判率。

---

## 8. 统计生成链路与口径

### 8.1 总览统计

前端统计页 [StatsView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/views/StatsView.vue#L32-L39) 在挂载时 GET `/api/stats/overview`。

后端 `GET /api/stats/overview` 见 [stats.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/stats.py#L12-L62)：

1. 查询当前用户所有 Subject。
2. 对每个 Subject 查询该用户在该科目下所有 PracticeRecord。
3. `practice_count = len(records)`。
4. `question_count = sum(r.total_count for r in records)`。
5. `correct_count = sum(r.correct_count for r in records)`。
6. accuracy = `correct_count / question_count * 100`。
7. 汇总所有科目的练习次数、答题数、正确数。

### 8.2 单科目统计

`GET /api/stats/subject/{subject_id}` 见 [stats.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/stats.py#L65-L98)：

1. 先校验科目归属。
2. 查询该用户和科目下所有 records。
3. 返回每条记录的 total_count、correct_count、accuracy、created_at。

**注意**：科目不存在时，该接口返回 `{"error": "科目不存在"}`，没有抛出 HTTPException，因此 HTTP 状态码仍是 200，见 [stats.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/stats.py#L71-L79)。这是一个接口一致性问题。

### 8.3 统计口径准确性

**已确认事实**：

- `total_practices` 是 PracticeRecord 条数；用户在正常页面空答整张卷子直接提交会增加一次练习次数（total_questions 和 correct_count 都是 0）；浏览器硬刷新或直接访问结果页会因 `subject_id:null` 返回 422，不增加统计。
- `total_questions` 是所有记录 `total_count` 的和；遗漏题不计，重复题重复计。
- `correct_count` 是所有记录 `correct_count` 的和；重复答对会重复计。
- accuracy 是按题目数加权的正确率，不是每次练习正确率的平均值。
- overview 只统计 `practice_count > 0` 的科目，没有练习记录的科目不会出现在 subjects 列表中，见 [stats.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/routers/stats.py#L38-L52)。

**合理推断**：如果产品定义“一次练习”应覆盖科目全部题目，则当前口径不准确；如果定义“一次提交”即为一次练习，则代码与该定义一致，但应阻止空提交和重复题。

---

## 9. README、数据库初始化脚本与 Docker 配置一致性

### 9.1 README 与实际功能

README 位于 [README.md](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/README.md)。

**一致的部分**：

- 技术栈描述与源码基本一致：Vue 3 + Vite + TypeScript + TailwindCSS；FastAPI + SQLAlchemy + PostgreSQL，见 [README.md](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/README.md#L52-L58)、[package.json](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/package.json#L11-L31)、[requirements.txt](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/requirements.txt#L1-L10)。
- Docker Compose 暴露前端 3000、后端 8000，见 [README.md](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/README.md#L9-L16)、[docker-compose.yml](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/docker-compose.yml#L21-L45)。

**不一致或不完整的部分**：

- README 的项目结构没有列出 `database/init.sql`，实际仓库存在该文件，见 [README.md](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/README.md#L60-L80)、[init.sql](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/database/init.sql)。
- README 说“实时记录”，但源码中练习过程不实时保存，只在提交时一次性插入记录，见 [README.md](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/README.md#L48-L50)、[practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L91-L100)。
- README 写“结果预览：显示/隐藏答案，正确率统计”，但答案在开始练习接口已返回；显示/隐藏只是前端 UI 控制，见 [QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/components/QuestionRenderer.vue#L141-L152)、[practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L12-L34)。

### 9.2 `database/init.sql` 与 Docker Compose

**已确认事实**：

- [init.sql](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/database/init.sql) 创建 enum、users、subjects、questions、practice_records，并插入 admin、示例科目和示例题。
- Docker Compose 的 db 服务只挂载了 `postgres_data:/var/lib/postgresql/data`，没有挂载 init.sql，见 [docker-compose.yml](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%81%E8%A7%A3-1/Tony/docker-compose.yml#L4-L20)。
- 后端启动时会自动建表，见 [main.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/main.py#L6-L8)。

**结论**：在当前 Docker Compose 配置下，`database/init.sql` 不会自动执行。实际空库启动时，表结构由 SQLAlchemy `create_all` 创建；admin 用户和示例数据不会被插入。

### 9.3 `init.sql` 自身问题

**已确认事实**：

- admin hash 注释自己说明是 placeholder，且字符串看起来重复、不像可靠 bcrypt hash，见 [init.sql](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/database/init.sql#L45-L48)。
- 示例 INSERT 没有 `ON CONFLICT DO NOTHING` 或存在性判断，重复执行可能主键/唯一键冲突，见 [init.sql](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/database/init.sql#L47-L58)。
- SQL 中单选题 answer 是 `"Python"`，多选题 answer 是 `["React", "Vue", "Angular"]`，但前端单选题/判断题提交的是 option id（A/B/C/D），多选题提交 option id 数组，见 [init.sql](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/database/init.sql#L55-L58)、[QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/components/QuestionRenderer.vue#L32-L45)。
- 更严重的是 `init.sql` 把选择题 options 存成纯字符串数组，例如 `["Windows", "Linux", "Python", "macOS"]`，但后端 [QuestionOption](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/backend/app/schemas.py#L69-L80) 要求 `List[QuestionOption]`，即每个选项必须是带 `id` 和 `text` 的对象，前端 [QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E7%90%86%E8%A7%A3-1/Tony/frontend/src/components/QuestionRenderer.vue#L76-L113) 也访问 `option.id` 和 `option.text`。因此如果该 SQL 被执行，`/api/questions`、`/api/practice/start` 等返回这些题目的接口会在 FastAPI 响应序列化阶段触发 Pydantic 校验错误（通常表现为 500 Internal Server Error），前端无法正常获取或渲染示例题。

**合理推断**：如果直接使用 init.sql 的示例选择题，按前端选项 id 作答会判错，因为正确答案保存的是选项文本而不是选项 id；而在进入判题之前，options 的结构不兼容就已经可能导致接口响应校验失败。

### 9.4 前后端容器配置

- 前端生产镜像使用 nginx，`/api` 代理到 `http://backend:8000`，见 [frontend/Dockerfile](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/Dockerfile#L1-L15)、[nginx.conf](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/nginx.conf#L11-L17)。
- 前端开发服务器 Vite 也代理 `/api` 到 `http://localhost:8000`，见 [vite.config.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/vite.config.ts#L13-L21)。
- 后端容器启动命令是 uvicorn，见 [backend/Dockerfile](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/Dockerfile#L19-L21)。

**已确认问题/配置味道**：

- CORS 配置 `allow_origins=["*"]` 且 `allow_credentials=True`，见 [main.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/main.py#L15-L22)。浏览器对带凭据的通配源有严格限制；不过当前使用 Bearer header 而不是 cookie，是否需要 credentials 也值得复核。
- 后端 Dockerfile 安装 `libpq-dev` 和 `gcc`，但 requirements 使用 `psycopg2-binary`，构建依赖可能冗余，见 [backend/Dockerfile](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/Dockerfile#L5-L12)、[requirements.txt](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/requirements.txt#L9-L10)。

---

## 10. 安全审查：答案泄露、越权、输入信任

### 10.1 正确答案是否被提前返回

**已确认：会提前返回。**

依据：

- 题目基础 schema `QuestionBase` 包含 `answer`，对外 `Question` 继承它，见 [schemas.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/schemas.py#L75-L101)。
- `/api/practice/start` 返回完整 Question 列表，见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L26-L34)。
- 题目列表/详情接口也返回 answer，见 [questions.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/questions.py#L12-L41)。

这意味着：

- 练习模式下，答案在提交前就已经到达浏览器。
- 结果页“显示/隐藏答案”只是控制 DOM 是否渲染，不是服务端在提交后才返回答案。

### 10.2 不同用户数据能否越权访问

**已确认：未发现直接 IDOR。**

所有需要登录的业务接口都有后端归属过滤：

- Subject 接口按 `Subject.user_id == current_user.id`。
- Question 接口 join Subject 后按 `Subject.user_id == current_user.id`。
- Practice start/submit/history 都按当前用户和 subject 归属过滤。
- Stats overview 只查当前用户 subjects/records；subject stats 先校验 subject 归属。

**但有两个边界问题**：

1. 答案泄露不是跨用户越权，而是自己的练习题答案提前返回。
2. 提交接口信任客户端传入答案集合，没有服务端会话快照；用户可提交任意子集或重复题，从而影响统计。

### 10.3 输入校验与信任边界

**已确认事实**：

- Pydantic schema 校验了基础类型，例如 username/password、question type、answer 类型，见 [schemas.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/schemas.py#L15-L133)。
- 后端没有按题型校验：
  - single/boolean 的 answer 是否属于 options。
  - multiple 的 answer 是否是 options 的子集。
  - choice 题 options 是否为空或重复。
  - fill/essay 是否允许空 answer。
- 前端题目表单只校验 content 非空，以及 choice 题 `answer.value` 是否 truthy，见 [QuestionFormView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/views/QuestionFormView.vue#L87-L96)。

**合理推断**：恶意或异常数据可能造成前端渲染异常或判题不符合预期。例如选择题 options 为空时，[QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/components/QuestionRenderer.vue#L76-L123) 会渲染空选项区域。

---

## 11. 性能问题与可扩展性

### 11.1 N+1 查询

**已确认存在统计 N+1 风险**：

- overview 先查所有 subjects，再对每个 subject 单独查 PracticeRecord，见 [stats.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/stats.py#L17-L36)。

**已确认存在科目列表懒加载风险**：

- SubjectResponse 包含 `question_count`，其值来自 SQLAlchemy property `len(self.questions)`，见 [models.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/models.py#L42-L44)。
- `GET /api/subjects` 返回 subjects 列表，见 [subjects.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/subjects.py#L12-L20)。
- 序列化每个 Subject 时访问 `question_count`，可能触发每个科目一次查询 questions。

### 11.2 无分页

**已确认**：

- 题目列表 `/api/questions` 返回所有题目，只按 subject_id 可选过滤，没有分页，见 [questions.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/questions.py#L12-L26)。
- 练习开始返回该科目所有题目，见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L26-L34)。
- 统计 overview 加载用户所有 subjects 和 records 到内存计算，见 [stats.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/stats.py#L17-L54)。
- history 最近 50 条有 limit，但没有分页参数，见 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L109-L128)。

### 11.3 缺少索引

**已确认事实**：

- ORM 中只有主键和 username 显式 index，见 [models.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/models.py#L16-L74)。
- 常查询字段 `subjects.user_id`、`questions.subject_id`、`practice_records.user_id`、`practice_records.subject_id` 没有显式 index；外键在 PostgreSQL 中不会自动建索引。

**合理推断**：数据量增大后，题目列表、练习开始、统计聚合会变慢。

### 11.4 JSON 判题与数据量

- answers JSONB 会保存每次提交的 details，见 [models.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/models.py#L62-L80)。
- 一次提交所有题目答案会随题量线性增大。
- 当前没有练习会话表、题目快照表或答题详情表；如果未来要支持断点续练、错题本、题目版本历史，现有模型需要扩展。

---

## 12. 最值得补测的场景

以下场景按风险优先级排序。

### 12.1 安全与答案泄露

1. **开始练习接口是否返回 answer/explanation**
   - 操作：登录后 POST `/api/practice/start`。
   - 预期：如果产品要求防作弊，练习响应不应包含 answer/explanation；提交后再返回判题结果和解析。
2. **题目列表/详情是否应向普通练习流程暴露 answer**
   - 操作：GET `/api/questions?subject_id=...`。
   - 预期：题库管理接口可给题目管理者返回 answer；练习接口应使用不含 answer 的响应模型。
3. **JWT 默认密钥部署测试**
   - 操作：不设置 SECRET_KEY 启动，用默认密钥伪造 token。
   - 预期：生产环境必须拒绝默认密钥或启动失败。

### 12.2 归属控制

1. 用户 A 用用户 B 的 subject_id 调 `/api/subjects/{id}`、`/api/questions?subject_id=...`、`/api/practice/start`、`/api/practice/submit`、`/api/stats/subject/{id}`。
2. 用户 A 用用户 B 的 question_id 调 GET/PUT/DELETE `/api/questions/{id}`。
3. 提交时在自己的 subject_id 下混入他人 question_id。
   - 当前预期：他人 question_id 被跳过；但更好的产品行为可能是 400。

### 12.3 提交边界

1. 正常页面空答卷：进入练习后不答任何题直接提交，验证是否生成 0/0 记录、结果页如何展示。
2. 只提交部分题：是否应允许，total_count 应按提交数还是科目总题数。
3. 重复提交同一个 question_id：是否应 400 或去重。
4. 提交不存在 question_id：是否应 400。
5. SPA 内结果组件重新挂载：store 仍保留时是否重复生成 PracticeRecord。
6. 浏览器硬刷新结果页：确认请求体为 `subject_id:null, answers:[]` 并返回 422，不产生记录。
7. 直接访问结果页 URL：与硬刷新相同，应验证返回 422、不产生记录。
8. 题目在练习开始后、提交前被删除或修改：当前结果和回顾如何表现。

### 12.4 题型与判题

1. single/boolean 提交 option id 与 answer 是 option id 的正常场景。
2. init.sql 示例题 answer 是文本而非 id 的场景。
3. multiple 多选、少选、错选、乱序、重复 id。
4. fill 大小写、首尾空格、全角半角、标点差异。
5. essay 长文本和多可接受答案。
6. choice 题 options 缺失、answer 不在 options 中。

### 12.5 统计

1. 正常空答卷提交后是否增加 total_practices，且 total_questions/correct_count 为 0。
2. 部分提交后 total_questions 和 accuracy 是否符合产品口径。
3. 重复 question_id 是否重复统计。
4. 没有练习记录的科目是否应在 overview subjects 中显示为 0。
5. 单科目统计接口科目不存在时 HTTP 状态码是否应为 404。
6. 删除科目后 PracticeRecord 的级联行为是否符合预期。

### 12.6 配置与启动

1. 全新 Docker 空库启动：表是否创建、admin/示例数据是否存在。
2. 重复执行 `docker compose up` 是否稳定。
3. 单独挂载 init.sql 后，SQLAlchemy create_all 与已有 enum/table 是否兼容。
4. 后端健康检查在数据库不可用时的表现。
5. 前端 nginx `/api` 代理是否正确转发所有后端路由。

---

## 13. 适合扩展功能的模块位置

### 13.1 防止答案泄露

适合修改位置：

- 后端 schema：在 [schemas.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/schemas.py) 新增 `PracticeQuestion`，去掉 `answer` 和 `explanation`。
- 练习接口：修改 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L12-L34) 的响应模型和返回数据。
- 提交结果：如需回顾答案，可在 `PracticeResult` 中加入安全后的正确答案和解析，但要明确产品规则。

### 13.2 练习会话与幂等提交

适合扩展位置：

- 数据模型：在 [models.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/models.py) 增加 `PracticeSession`，保存 session token、subject_id、question_ids 快照、状态、开始/提交时间。
- 接口层：在 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/practice.py) 中让 start 创建 session，submit 校验 session、题目集合和提交状态，实现幂等。
- 前端 store：修改 [practice.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/stores/practice.ts) 保存 session id，提交时携带。

### 13.3 更准确的判题

适合扩展位置：

- 后端判题逻辑：抽离 [practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/practice.py#L68-L80) 中的判题代码为独立 service，例如 `app/services/grading.py`。
- 数据模型：为 fill 题支持多答案、别名、正则；为 essay 题支持人工评分或关键词评分。
- schema：在 [schemas.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/schemas.py) 中按题型定义更严格的 answer/options 校验。

### 13.4 统计与性能

适合扩展位置：

- 在 [stats.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/stats.py) 使用 SQL `GROUP BY` 和聚合函数替代 Python 循环。
- 在 [models.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/models.py) 为外键字段增加索引。
- 为题目、历史记录增加分页参数。
- 如统计访问频繁，可增加统计表或物化视图，但当前规模未必需要。

### 13.5 题型渲染

适合扩展位置：

- 前端渲染集中在 [QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/components/QuestionRenderer.vue)。
- 新题型可以先扩展 [types/index.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/types/index.ts#L1-L18)、后端 [models.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/models.py#L8-L13) 和 [schemas.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/schemas.py#L7-L12)，再实现渲染器与判题器。

---

## 14. 新人推荐阅读顺序

建议按“先骨架，再认证，再业务，再配置”的顺序阅读。

1. [README.md](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/README.md)：了解项目目标和技术栈，但不要完全依赖 README。
2. [backend/app/main.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/main.py)：理解后端路由装配、中间件和启动建表。
3. [backend/app/database.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/database.py)：理解数据库连接和 session 生命周期。
4. [backend/app/models.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/models.py)：理解四张核心表。
5. [backend/app/schemas.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/schemas.py)：理解接口入参与出参。
6. [backend/app/auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/auth.py)：理解密码 hash、JWT 生成和当前用户依赖。
7. [backend/app/routers/auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/auth.py)：理解注册登录。
8. [backend/app/routers/subjects.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/subjects.py)：理解所有权过滤的基本模式。
9. [backend/app/routers/questions.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/questions.py)：理解题目 CRUD 和 join Subject 授权。
10. [backend/app/routers/practice.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/practice.py)：重点阅读练习开始、判题、记录入库。
11. [backend/app/routers/stats.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/routers/stats.py)：理解统计口径。
12. [frontend/src/main.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/main.ts) 和 [frontend/src/router/index.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/router/index.ts)：理解前端启动和路由守卫。
13. [frontend/src/api/index.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/api/index.ts)：理解 token 注入和 401 处理。
14. [frontend/src/stores/auth.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/stores/auth.ts)、[subject.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/stores/subject.ts)、[practice.ts](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/stores/practice.ts)：理解前端状态流。
15. [frontend/src/views/PracticeView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/views/PracticeView.vue)、[QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/components/QuestionRenderer.vue)、[PracticeResultView.vue](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/src/views/PracticeResultView.vue)：理解练习 UI、题型渲染和结果提交时机。
16. 最后阅读 [docker-compose.yml](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/docker-compose.yml)、[backend/Dockerfile](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/Dockerfile)、[frontend/Dockerfile](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/frontend/Dockerfile)、[database/init.sql](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/database/init.sql)：核对部署和初始化行为。

---

## 15. 已确认事实与合理推断汇总

### 15.1 已确认事实

- 后端启动自动建表，见 [main.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/main.py#L6-L8)。
- JWT 使用 HS256，默认有效期 7 天，见 [auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/auth.py#L12-L36)。
- 密码使用 bcrypt hash，见 [auth.py](file:///d:/code/trae/gsb/20260801/B-95-%E4%BB%A3%E7%A0%81%E8%A7%A3-1/Tony/backend/app/auth.py#L16-L25)。
- 业务接口均依赖 `get_current_user` 做认证，见各 router。
- 科目和题目后端均有用户归属过滤。
- 练习开始接口返回完整 Question，其中包含 answer/explanation。
- 提交接口对非法题目跳过，不报错。
- 遗漏题目不计入 total_count。
- 重复题目会重复计入 total_count/correct_count。
- 正常页面空答卷（合法 int `subject_id`、`answers=[]`）会创建一条 0/0 的 PracticeRecord。
- SPA 内结果组件在 Pinia store 仍保留时重新挂载会重复落库；浏览器硬刷新或直接访问结果页 URL 时 store 重置，`subject_id:null` 会被 PracticeSubmit schema 拦截为 422，不会落库。
- 统计使用 PracticeRecord 中的 total_count/correct_count 汇总。
- Docker Compose 没有挂载 init.sql。
- init.sql 中 admin hash 是 placeholder；示例选择题 answer 与前端 option id 机制不一致。
- init.sql 的选择题 options 是字符串数组，而后端 schema 要求 List[QuestionOption]（对象数组），会导致返回示例题时触发 FastAPI 响应校验错误。

### 15.2 合理推断

- 如果生产环境使用默认 SECRET_KEY，JWT 可被伪造。
- localStorage token 面临 XSS 窃取风险。
- 当前数据量下项目可运行，但科目、题目、记录增多后会出现 N+1 和无分页性能问题。
- 简答/填空题精确匹配会导致判题体验较差。
- 没有服务端练习会话，因此无法可靠支持断点续练、防重复提交、题目快照和严格防作弊。
- `database/init.sql` 更像遗留/示例脚本，而不是当前 Docker 启动链路的一部分。

---

## 16. 建议的修复优先级

1. **P0：拆分练习题目响应模型，移除开始练习接口中的 answer/explanation。**
2. **P0：提交接口增加服务端会话或至少校验题目集合，阻止正常空答卷落库、拒绝重复题和非法题。**
3. **P0：生产环境强制 SECRET_KEY，移除弱默认值或启动失败。**
4. **P1：结果页提交改为用户点击按钮触发，并实现幂等；SPA 内重新挂载不得重复落库，同时保留硬刷新/直接访问返回 422 且不落库的行为。**
5. **P1：修正 Docker 与 init.sql 的关系：要么挂载执行并保证示例数据格式正确（options 为对象数组、answer 与前端 option id 一致），要么删除/标注该脚本不参与启动。**
6. **P1：统计改为数据库聚合，增加外键索引和分页。**
7. **P2：按题型增强 schema 校验和判题策略。**
8. **P2：统一错误响应，例如 stats subject 不存在时返回 404。**
9. **P2：将判题、授权、统计逻辑抽成 service，降低 router 复杂度，便于测试。**
