# Quiz Master 项目代码分析报告

> 分析范围：仅静态阅读源码，未修改任何文件、未运行程序。所有结论均给出文件与函数依据，并区分「已确认事实（读代码可验证）」与「合理推断」。

---

## 0. 技术栈与总体架构（已确认）

- 前端：Vue 3 + Vite + TypeScript + Pinia + Vue Router + TailwindCSS + Chart.js（[frontend/package.json]、[frontend/src/main.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/main.ts)）。
- 后端：FastAPI + SQLAlchemy 2.0 + Pydantic v2；数据库默认 PostgreSQL 15，本地回退 SQLite（[backend/app/database.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/database.py#L5-L12)）。
- 部署：Docker Compose 三服务（db / backend / frontend），前端 Nginx 反代 `/api` 到 backend:8000（[docker-compose.yml](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/docker-compose.yml)、[frontend/nginx.conf](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/nginx.conf#L11-L17)）。

请求路径（已确认）：浏览器 → Nginx（生产）或 Vite proxy（开发，[vite.config.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/vite.config.ts#L13-L21)）→ FastAPI 路由 → SQLAlchemy → PostgreSQL。

---

## 1. 前后端入口

### 后端入口（已确认）
- [backend/app/main.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/main.py)：创建 `FastAPI` 实例，`Base.metadata.create_all(bind=engine)` 在启动时按 ORM 模型建表；注册 5 个 router；配置全开放 CORS（`allow_origins=["*"]` 且 `allow_credentials=True`）；提供 `/api/health` 与 `/`。
- 路由聚合：[backend/app/routers/__init__.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/__init__.py)。

### 前端入口（已确认）
- [frontend/src/main.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/main.ts)：挂载 Pinia + Router。
- [frontend/src/App.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/App.vue)：`onMounted` 时若本地有 token 则调用 `fetchCurrentUser` 恢复会话。
- 路由守卫：[frontend/src/router/index.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/router/index.ts#L61-L71) 用 `meta.requiresAuth` + `isAuthenticated` 控制页面级跳转。
- Axios 实例：[frontend/src/api/index.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/api/index.ts)，请求拦截器自动加 `Authorization: Bearer <token>`，响应 401 时清 token 并跳登录页。

---

## 2. 完整调用链梳理

### 2.1 注册 / 登录 / JWT 校验

**调用链（已确认）**
`LoginView.handleSubmit` → `authStore.login/register`（[frontend/src/stores/auth.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/stores/auth.ts#L16-L28)）→ `POST /api/auth/login|register` → [routers/auth.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/auth.py)。

- 注册 `register`（[auth.py#L11-L35](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/auth.py#L11-L35)）：查重用户名 → `get_password_hash`（bcrypt）→ 落库 → 直接签发 token 返回 `Token{access_token, user}`。
- 登录 `login`（[auth.py#L38-L51](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/auth.py#L38-L51)）：按用户名查用户 → `verify_password` → 签发 token。
- JWT：`create_access_token` 把 `sub=str(user.id)` 编码，HS256，有效期 7 天（[auth.py#L14](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/auth.py#L14)、[L28-L36](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/auth.py#L28-L36)）。
- 校验依赖 `get_current_user`（[auth.py#L39-L60](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/auth.py#L39-L60)）：`HTTPBearer` 取 token → `jwt.decode` → 取 `sub` → 按 id 查 User，失败统一抛 401。所有业务接口都 `Depends(get_current_user)`。

**职责/接口/数据模型**：`User(id, username unique, password_hash, created_at)`（[models.py#L16-L25](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/models.py#L16-L25)）。响应模型 `Token` 内嵌 `User`，不含 `password_hash`（[schemas.py#L28-L39](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/schemas.py#L28-L39)），未泄露密码哈希 ✅。

**状态变化/事务**：注册在 `db.commit()`（[auth.py#L27](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/auth.py#L27)）单事务内完成插入。

**信任边界**：token 存 `localStorage`（[auth.ts#L20](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/stores/auth.ts#L20)），无 refresh 机制；服务端仅凭 `sub` 中的 user_id 建立身份。

### 2.2 科目 / 题目的归属控制

**科目**（[routers/subjects.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/subjects.py)）：所有查询都带 `Subject.user_id == current_user.id`，list/get/update/delete 均按当前用户过滤 ✅。`question_count` 由 ORM `@property len(self.questions)` 计算（[models.py#L42-L44](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/models.py#L42-L44)）。

**题目**（[routers/questions.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/questions.py)）：通过 `join(Subject).filter(Subject.user_id == current_user.id)` 间接鉴权（题目本身无 user_id）。create 时先校验 subject 归属（[questions.py#L50-L56](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/questions.py#L50-L56)）✅。

**数据模型**：`Subject(user_id FK, name, description, icon)`、`Question(subject_id FK, type Enum, content, options JSON, answer JSON, explanation)`（[models.py#L28-L59](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/models.py#L28-L59)）。

### 2.3 开始练习

`PracticeView.onMounted` → `practiceStore.startPractice`（[stores/practice.ts#L21-L32](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/stores/practice.ts#L21-L32)）→ `POST /api/practice/start` → `start_practice`（[practice.py#L12-L34](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L12-L34)）：校验科目归属 → 取该科目**全部题目**按 `created_at` 排序 → 空则 400 → 返回 `PracticeQuestionsResponse{questions}`。

### 2.4 题型渲染

`QuestionRenderer.vue`（[components/QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/components/QuestionRenderer.vue)）：
- `single/multiple/boolean` 渲染选项按钮，`fill/essay` 渲染 textarea（`needsOptions`，[L15](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/components/QuestionRenderer.vue#L15)）。
- `showAnswer=true` 时用 `isCorrect()`（[L25-L30](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/components/QuestionRenderer.vue#L25-L30)）高亮正确项，并显示 `question.answer` 与 `explanation`。练习页传 `showAnswer=false`，结果页由「显示/隐藏答案」按钮控制。

### 2.5 答案提交

`PracticeResultView.onMounted` → `submitPractice`（[stores/practice.ts#L56-L68](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/stores/practice.ts#L56-L68)）把 `answers` Map 转数组 → `POST /api/practice/submit`。注意：**提交发生在结果页的 onMounted**（[PracticeResultView.vue#L33-L39](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/views/PracticeResultView.vue#L33-L39)）。

### 2.6 服务端判题

`submit_practice`（[practice.py#L37-L106](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L37-L106)）：
1. 校验科目归属；
2. 按 `question_id in ...` 且 `subject_id == data.subject_id` 取题，建 `question_map`；
3. 判题逻辑（[L69-L80](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L69-L80)）：
   - 双方都是 list → `set(correct)==set(user)`（多选，忽略顺序 ✅）；
   - 双方都是 str → `strip().lower()` 后比较（单选/判断/填空/简答，大小写与首尾空白不敏感）；
   - 其他 → `str()` 强转比较。
4. 写 `PracticeRecord(total_count=len(details), correct_count, answers=details)` 并 `db.commit()`。

### 2.7 练习记录落库

`PracticeRecord(user_id, subject_id, total_count, correct_count, answers JSON, created_at)`（[models.py#L62-L79](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/models.py#L62-L79)），`accuracy` 为 `@property`。单次 `db.add + db.commit`（[practice.py#L92-L100](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L92-L100)）。历史查询 `get_practice_history` 限 50 条（[practice.py#L109-L128](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L109-L128)）。

### 2.8 统计生成

`get_overview_stats`（[stats.py#L12-L62](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/stats.py#L12-L62)）：遍历用户科目，对每个科目查全部记录，聚合 `practice_count / question_count / correct_count`，`accuracy=round(correct/question*100)`。`get_subject_stats` 返回单科目记录列表（[stats.py#L65-L98](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/stats.py#L65-L98)）。前端 `StatsView.vue` 用 Chart.js 展示。

---

## 3. 事务范围与信任边界（汇总，已确认）

- 事务：每个写接口一次 `db.commit()`，粒度为单请求；判题+落库在同一 `submit_practice` 请求内提交，判题结果与记录一致 ✅。
- 信任边界：`get_current_user` 是唯一鉴权入口；除 register/login/health/root 外全部接口要求 Bearer token。用户数据隔离依赖每条查询显式带 `user_id`（见第 5 节越权分析）。
- CORS 全开放 + `allow_credentials=True`（[main.py#L16-L22](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/main.py#L16-L22)）：本项目用 Bearer token 而非 Cookie，风险相对可控，但配置本身不规范（浏览器实际会拒绝 `*` + credentials 组合）。

---

## 4. ⚠️ 重点问题一：正确答案是否被提前返回？

**已确认——是，答案在练习开始时即被泄露到客户端。**

- `start_practice` 返回 `response_model=PracticeQuestionsResponse`，其 `Question` schema **包含 `answer` 与 `explanation` 字段**（[schemas.py#L75-L101](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/schemas.py#L75-L101)、[schemas.py#L131-L132](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/schemas.py#L131-L132)）。
- `start_practice` 直接把 ORM `Question` 列表塞进响应（[practice.py#L27-L34](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L27-L34)），未做字段裁剪。
- 前端类型 `Question.answer` 也确实接收该字段（[types/index.ts#L9-L18](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/types/index.ts#L9-L18)），只是渲染时靠 `showAnswer` 开关**在 UI 层隐藏**（[QuestionRenderer.vue#L84-L145](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/components/QuestionRenderer.vue#L84-L145)）。

**影响**：任何用户打开浏览器 DevTools（Network 面板查看 `/api/practice/start` 响应，或直接读 Pinia store）即可看到全部正确答案。这是本项目最严重的功能/安全缺陷。

**修复建议（推断）**：为练习场景新增不含 `answer/explanation` 的 `PracticeQuestion` schema，或在 `start_practice` 中显式剔除答案字段；判题已完全在服务端完成，客户端本就不需要答案。

**移除答案后，返回正确答案必须同时满足的必要条件（设计约束，推断）**：当前结果页复用 `startPractice` 拉回的题目、并靠 `question.answer`/`question.explanation` 渲染「正确项高亮 + 参考答案 + 解析」（[QuestionRenderer.vue#L25-L30](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/components/QuestionRenderer.vue#L25-L30)、[L100-L145](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/components/QuestionRenderer.vue#L100-L145)），题目数据来自 `practiceStore.questions`（[PracticeResultView.vue#L148-L172](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/views/PracticeResultView.vue#L148-L172)）。一旦 `start_practice` 不再下发答案，答案就只能在「练习真正完成」后由服务端受控下发。为此需要把练习改造成**服务端会话 + 题目快照 + 一次性提交 + 幂等校验**，缺一不可——任何一个条件不满足都不得返回正确答案：

1. **服务端练习会话（session）**：`start_practice` 不再返回答案，而是创建一条服务端练习会话（新增表/记录，携带 `session_id`、`user_id`、`subject_id`、状态 `in_progress|completed`、创建时间），把 `session_id` 下发给前端。答案的可见性以「该 session 是否已 `completed`」为准，而非客户端自述。
2. **题目快照（snapshot）**：会话创建时冻结本次要作答的题目集合与其正确答案（把 question_id 列表连同 `answer`/`explanation` 快照进会话记录，或与会话关联）。判题与结果回顾都只认这份快照，避免练习中途题目被编辑/删除导致判题与展示口径漂移；同时快照就是「本次应答题数」的分母来源，可一并修复 §5.1/§5.3 的统计口径问题。
3. **一次性提交（single submission）**：`submit_practice` 必须校验 `session` 属于当前用户且状态为 `in_progress`；判题、落库 `PracticeRecord`（关联 `session_id`）、把会话置为 `completed` 三步在**同一事务**内完成。只有这一步成功，答案才「解锁」。
4. **幂等校验（idempotency）**：对已 `completed` 的会话再次提交必须被拒绝（如返回 409 或直接返回已落库结果），不得重复判题、重复生成 `PracticeRecord`、也不得借重复提交提前/反复取答案。这同时堵住 §5.1 的重复计分与重复练习污染统计问题。

**结果回顾接口的额外硬性要求（推断）**：新增只读接口（如 `GET /api/practice/{record_id}/review` 或 `.../sessions/{session_id}/review`）返回答案时必须：
- **校验记录归属**：`PracticeRecord.user_id == current_user.id`（沿用现有 `join(Subject).user_id` 之外，直接按记录 user_id 过滤），非本人记录一律 404，杜绝越权读他人答案；
- **只从已完成记录读取答案**：仅当对应会话/记录状态为 `completed`（即已真正提交判题）时，才从**已落库的记录 + 题目快照**中读取 `answer`/`explanation`；对 `in_progress`、不存在或未完成的会话拒绝返回答案；
- 因此答案的唯一合法来源是「归属本人且已完成」的记录，未完成练习或重复/伪造提交的请求都无法提前取得答案。

落地时可扩展 `PracticeResult`/`PracticeAnswerResult`（[schemas.py#L119-L128](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/schemas.py#L119-L128)）在提交成功的响应里携带每题 `correct_answer`/`explanation`，并由上述 review 接口做「回看」时的二次读取；`submit_practice`（[practice.py#L37-L106](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L37-L106)）与 `start_practice`（[practice.py#L12-L34](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L12-L34)）是主要改造点。

---

## 5. 重点问题二～五

### 5.1 遗漏 / 重复提交题目会怎样？（已确认）

- **遗漏（少答）**：判题只遍历 `data.answers`（[practice.py#L63](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L63)），`total_count=len(details)` 也只按提交条数计（[L95](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L95)）。**未作答的题不计入分母**，正确率被高估。例：科目 10 题只答对 1 题、其余不答，正确率显示 100%。
  - 前端 `submitPractice` 只提交 `answers` Map 中有记录的项（[practice.ts#L57-L60](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/stores/practice.ts#L57-L60)），跳过的题根本不会出现在提交里，放大了该问题。
- **重复提交同一 question_id**：`question_map` 按 id 去重（[L57](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L57)），但循环遍历的是 `data.answers`（含重复项），每个重复项都会被判一次并各自计入 `details`/`total_count`。**重复项会被重复计分**，`total_count` 可超过实际题数。
- **跨科目/伪造 question_id**：`Question.subject_id == data.subject_id` 过滤保证只能判本科目题；`question_map.get` 取不到则 `continue` 跳过（[L64-L66](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L64-L66)），不计分，安全 ✅。
- **重复练习**：无幂等约束，同一练习可无限次提交生成多条 `PracticeRecord`（推断：会污染统计的「练习次数」）。

### 5.2 不同用户的数据能否越权访问？（已确认，整体隔离良好）

- 科目、题目、练习记录、统计的每条查询都带 `user_id`/经 `join(Subject).user_id` 过滤（见 [subjects.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/subjects.py)、[questions.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/questions.py)、[practice.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py)、[stats.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/stats.py)），未发现横向越权（IDOR）读取他人数据的路径 ✅。
- **前提**：该隔离**依赖 JWT 不可伪造**。若使用默认 `SECRET_KEY`（§7），攻击者可签发任意 `sub` 的 token 冒充他人，隔离即被绕过。
- 唯一注意点（合理推断）：`get_subject_stats` 在科目不存在/非本人时返回 `{"error": ...}` 且 HTTP 200（[stats.py#L77-L78](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/stats.py#L77-L78)），与其他接口用 404 不一致，是错误处理风格问题，非越权。

### 5.3 统计口径是否准确？（已确认存在偏差）

- **分母依赖提交口径**：统计基于 `PracticeRecord.total_count`，而该值等于「本次提交的答案条数」，非科目总题数。叠加 5.1 的遗漏/重复问题，overview 的 `total_questions`、`accuracy` 会失真。
- **overview 只统计「有练习记录」的科目**：`if practice_count > 0` 才计入（[stats.py#L38-L52](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/stats.py#L38-L52)），未练习科目不出现在列表，属设计选择，需知悉。
- **两处 accuracy 口径一致但计算位置不同**：单条记录 `PracticeRecord.accuracy`（[models.py#L76-L79](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/models.py#L76-L79)）按单次算；overview 按科目累加后再算总正确率，二者含义不同，前端展示时需注意语义。

### 5.4 可能的性能问题（合理推断，基于代码结构）

- **N+1 查询**：`get_overview_stats` 对每个科目单独查记录（[stats.py#L27-L32](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/stats.py#L27-L32)）；`Subject.question_count` 触发懒加载 `len(self.questions)`（[models.py#L42-L44](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/models.py#L42-L44)），`list_subjects` 序列化每个科目都会各查一次题目。科目多时查询数线性增长。
- **无分页**：`list_questions`、`start_practice`、`list_subjects` 全量返回；题库大时响应体和内存开销大。
- **无数据库索引（除主键/唯一键）**：`init.sql` 未对 `subjects.user_id`、`questions.subject_id`、`practice_records.user_id/subject_id` 建索引（[database/init.sql](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/database/init.sql)），高频过滤列缺索引。ORM 侧也未声明这些 FK 的 `index=True`。
- **判题为内存循环**：题量正常时无碍；`answers` 无长度上限，理论上可被超大 payload 放大内存。

---

## 6. README / init.sql / Docker 配置一致性核对

| 项 | README/文档 | 实际代码 | 结论 |
|---|---|---|---|
| 技术栈 | Vue3+Vite+TS+Tailwind+Radix Vue / FastAPI+SQLAlchemy+PG15 | 前后端一致；但代码中**未见 Radix Vue 实际使用**，图表用的是 Chart.js/vue-chartjs（[StatsView.vue#L5-L8](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/views/StatsView.vue#L5-L8)） | ⚠️ 文档与实现略有出入（推断） |
| 5 种题型 | single/multiple/boolean/fill/essay | Enum 与渲染均覆盖（[models.py#L8-L13](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/models.py#L8-L13)） | ✅ 一致 |
| 端口 | 前端 3000 / 后端 8000 | compose、nginx、vite 均一致 | ✅ |
| **建表方式** | 文档隐含用 `init.sql` | 实际由 `Base.metadata.create_all` 建表（[main.py#L7](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/main.py#L7)）；**`docker-compose.yml` 并未把 `database/init.sql` 挂载到 postgres 的 `/docker-entrypoint-initdb.d`** | ⚠️ **不一致（已确认）**：init.sql 在 Docker 流程中根本不会被执行；建表实际靠 ORM。init.sql 的种子数据（admin 用户、示例科目/题目）不会进入数据库；且两者结构**并非完全等价**（见下三行） |
| 初始 admin 用户 | init.sql 插入 `admin/admin123` | password_hash 是明确标注的**占位假哈希**（[init.sql#L45-L48](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/database/init.sql#L45-L48)），且因上一条根本不会被加载，无法登录 | ⚠️ 误导性（已确认） |
| **Enum 类型名** | init.sql 建 `question_type`（[init.sql#L2](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/database/init.sql#L2)） | ORM 枚举类名为 `QuestionType`（[models.py#L8](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/models.py#L8)），SQLAlchemy 默认按类名生成 PG 类型名 **`questiontype`**（全小写、无下划线） | ⚠️ **不一致（已确认）**：两处枚举类型名不同（`question_type` vs `questiontype`）。因只走 ORM 路径不会实际冲突；但若误把 init.sql 也执行，两者是**两个不同类型**而非同一个，纠正原「同名类型」的表述 |
| **列类型 JSON 粒度** | init.sql `options`/`answer` 为 `JSONB`（[init.sql#L28-L29](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/database/init.sql#L28-L29)） | ORM 用通用 `JSON`（[models.py#L54-L55](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/models.py#L54-L55)），在 PG 上落为 `JSON` 而非 `JSONB` | ⚠️ 结构不完全等价（已确认）：类型不同（`JSON` 不支持 `JSONB` 的索引/去重等），非「仅结构等价」 |
| **种子 options 结构** | init.sql 单选题 `options` 为字符串数组 `["Windows","Linux",...]`（[init.sql#L56](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/database/init.sql#L56)） | schema 要求 `options: List[QuestionOption{id,text}]`（对象数组，[schemas.py#L70-L78](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/schemas.py#L70-L78)） | ⚠️ **不一致（已确认）**：即便 init.sql 生效，其题目也无法通过后续读取的响应校验（见 §7） |
| Enum 双重创建风险 | init.sql `CREATE TYPE` + ORM `Enum` | 仅 ORM 生效，无冲突；若两者都执行则因类型名不同各建一个 | 需知悉（推断） |
| SECRET_KEY | compose 有默认值 `quiz-master-secret-key-2024`（[docker-compose.yml#L40](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/docker-compose.yml#L40)）；代码默认 `your-secret-key-change-in-production`（[auth.py#L12](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/auth.py#L12)） | 生产用硬编码弱密钥 | ⚠️ 安全隐患（已确认） |
| CI | health check | ci.yml 起 compose 后 curl `/api/health`（[ci.yml#L38-L44](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/.github/workflows/ci.yml#L38-L44)） | ✅ 但无单元/集成测试 |

**核对结论（重要）**：`database/init.sql` 是「摆设」——既未在 compose 中挂载执行，其种子数据的密码哈希也是占位符。真实运行时数据库结构由 SQLAlchemy 生成、无任何初始数据。这是文档与实际最大的一处不一致。

---

## 7. 其他确认到的安全/健壮性问题

- **无密码强度/用户名格式的服务端校验**：`UserCreate` 仅要求 `str`（[schemas.py#L20-L21](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/schemas.py#L20-L21)），前端有 `>=6` 校验但可绕过（[LoginView.vue#L16-L21](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/views/LoginView.vue#L16-L21)）。
- **字符串型 `options` 会导致响应模型校验失败（已确认）**：`Question` 响应 schema 的 `options` 类型是 `Optional[List[QuestionOption]]`，即元素必须是 `{id,text}` 对象（[schemas.py#L70-L101](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/schemas.py#L70-L101)）。而 init.sql 种子把 `options` 存成纯字符串数组 `["Windows","Linux","Python","macOS"]`（[init.sql#L56](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/database/init.sql#L56)），列本身是无约束 `JSON`/`JSONB`（[models.py#L54](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/models.py#L54)、[init.sql#L28](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/database/init.sql#L28)）能写入。一旦这种记录被 `list_questions`/`get_question`/`start_practice` 等以 `response_model=Question` 序列化返回，Pydantic 会因字符串无法转成 `QuestionOption` 抛 `ResponseValidationError`（HTTP 500）。正常创建走 `QuestionCreate` + `[opt.model_dump() ...]`（[questions.py#L62](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/questions.py#L62)）不会产生这种数据；但任何绕过 API 直接入库的字符串数组（如误运行 init.sql、手工导入）都会让相关读接口 500。补测应覆盖此边界。
- **默认 `SECRET_KEY` 可被用来伪造任意用户身份（已确认，高危）**：`SECRET_KEY` 从环境变量读取，缺省回退到硬编码值（[auth.py#L12](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/auth.py#L12)），而 compose 也内置了公开的默认值 `quiz-master-secret-key-2024`（[docker-compose.yml#L40](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/docker-compose.yml#L40)）。由于 JWT 用 HS256 对称签名（[auth.py#L13](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/auth.py#L13)、[L35](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/auth.py#L35)），知道该密钥的攻击者可自行签发任意 `{"sub": "<任意 user_id>"}` 的 token；`get_current_user` 仅校验签名有效并据 `sub` 查库（[auth.py#L48-L59](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/auth.py#L48-L59)），即可冒充任意用户、绕过全部归属控制（§5.2 的隔离在此前提下失效）。这是比第 5 节越权更根本的信任边界漏洞：必须在部署时强制注入高熵 `SECRET_KEY`，并去除代码与 compose 中的默认值。
- **JWT 有效期 7 天且无刷新/吊销**（[auth.py#L14](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/auth.py#L14)），token 存 localStorage，易受 XSS 窃取（推断）。
- **判题 `str().lower()` 对填空/简答过于宽松或过于严格**：填空需完全匹配（除大小写/空白），无法处理同义、多空、部分分（推断，属功能局限）。

---

## 8. 最值得补测的场景（建议优先级从高到低）

1. **答案泄露**：断言 `POST /api/practice/start` 响应中不含 `answer`/`explanation`（当前会失败——回归测试锚点）。
2. **遗漏作答统计**：科目 N 题只提交部分，验证 `total_count` 与 accuracy 的期望口径。
3. **重复 question_id 提交**：验证是否重复计分、`total_count` 是否超题数。
4. **越权**：用户 A 的 token 访问用户 B 的 subject/question/practice/stats id，断言 404。
5. **判题矩阵**：五种题型 × 正确/错误/大小写/空白/多选乱序 的判定正确性（[practice.py#L69-L80](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L69-L80)）。
6. **鉴权边界**：无 token / 过期 token / 伪造 sub / sub 指向不存在用户（[auth.py#L39-L60](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/auth.py#L39-L60)）。
7. **空科目练习**返回 400（[practice.py#L31-L32](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L31-L32)）。
8. **统计聚合**：多科目、含未练习科目时 overview 的正确性与 N+1 行为。

---

## 9. 适合扩展功能的模块位置

- **练习出题策略**（随机/抽题数量/顺序/错题重练）：[routers/practice.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py) 的 `start_practice`，配合新增 `PracticeStart` 参数（[schemas.py#L105-L106](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/schemas.py#L105-L106)）。
- **答案安全裁剪**：新增 `PracticeQuestion` schema（[schemas.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/schemas.py)）+ 修改 `start_practice` 响应。
- **判题增强**（填空多答案、简答关键词/正则、部分分）：`submit_practice` 判题块（[practice.py#L69-L80](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/practice.py#L69-L80)）。
- **统计维度扩展**（时间趋势、错题分布）：[routers/stats.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/stats.py) + 前端 [StatsView.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/views/StatsView.vue)。
- **题目导入/导出、批量管理**：[routers/questions.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/routers/questions.py) + [QuestionFormView.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/views/QuestionFormView.vue)。
- **数据迁移**：目前靠 `create_all`，扩展表结构建议引入 Alembic（新增于 backend）。

---

## 10. 新人推荐阅读顺序

1. [README.md](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/README.md) + [docker-compose.yml](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/docker-compose.yml)：了解整体与部署（注意 README 与实现的出入，见第 6 节）。
2. [backend/app/models.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/models.py) + [schemas.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/schemas.py)：先建立数据模型心智。
3. [backend/app/database.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/database.py) + [auth.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/auth.py) + [main.py](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/backend/app/main.py)：连接、鉴权、装配。
4. 后端 routers，按业务链顺序：auth → subjects → questions → practice → stats。
5. 前端：[api/index.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/api/index.ts) → [router/index.ts](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/router/index.ts) → stores（auth/subject/practice）→ views（Login → Home → Subject → QuestionForm → Practice → PracticeResult → Stats）→ [QuestionRenderer.vue](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/frontend/src/components/QuestionRenderer.vue)。
6. 最后回看 [database/init.sql](file:///d:/code/trae/gsb/20260801/B-95-代码理解-1/Thor/database/init.sql)，理解它为何与实际运行无关。

---

## 附：已确认事实 vs 合理推断 一览

- **已确认（读代码即可验证）**：答案随 `start_practice` 返回（§4）；移除答案后结果页需新增判题后返回答案的通道（§4）；遗漏/重复提交的计分行为（§5.1）；用户数据按 user_id 隔离、无 IDOR（§5.2，但以 JWT 不可伪造为前提）；统计基于提交条数而非题库总数（§5.3）；init.sql 未被 compose 挂载、种子哈希为占位（§6）；枚举类型名不一致（`question_type` vs ORM 生成的 `questiontype`）、列类型 `JSONB` vs `JSON`、种子 options 为字符串数组不符 schema（§6）；字符串型 options 会触发响应校验 500（§7）；默认 `SECRET_KEY` 可伪造任意用户身份（§7，高危）；CORS 全开放（§3）。
- **合理推断（需运行/压测确认）**：N+1 与无索引带来的性能退化（§5.4）；Radix Vue 未实际使用（§6）；JWT localStorage 的 XSS 暴露面（§7）；重复练习污染统计次数（§5.1）。
