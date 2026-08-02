# Quiz Master 题库练习网站 — 源码级架构与调用链分析

> 本文全部结论基于对仓库实际源码的逐文件阅读。每条结论标注【事实】（代码中可直接核实）或【推断】（基于代码行为的合理推理），并给出文件与函数依据。

---

## 1. 项目概览与入口

多用户自命题库练习应用：用户注册后创建私有科目、录入 5 种题型（单选/多选/判断/填空/简答），按科目刷题，服务端判分并累计统计。

| 层 | 入口 | 依据 |
|---|---|---|
| 前端 | `frontend/src/main.ts` → `App.vue` → `router/index.ts` | Vue 3 + Pinia + Vue Router + axios |
| 前端部署入口 | `frontend/nginx.conf`：静态托管 + `location /api` 反代到 `backend:8000` | 【事实】 |
| 前端开发入口 | `frontend/vite.config.ts`：`server.port=3000`，`/api` 代理到 `http://localhost:8000` | 【事实】 |
| 后端 | `backend/app/main.py`：创建 FastAPI 应用，启动时 `Base.metadata.create_all(bind=engine)` 建表，注册 5 个路由器 | 【事实】 |
| 数据库连接 | `backend/app/database.py`：`DATABASE_URL` 环境变量，缺省回退 SQLite `sqlite:///./quiz.db` | 【事实】 |

---

## 2. 完整调用链

### 2.1 注册 / 登录 / JWT 校验

**链路**：
`LoginView.vue handleSubmit` → `stores/auth.ts login()/register()` → `POST /api/auth/register|login`（`routers/auth.py`）→ 返回 `{access_token, user}` → token 存 `localStorage` → `api/index.ts` 请求拦截器为后续每个请求加 `Authorization: Bearer <token>` → 后端每个受保护接口经 `auth.py get_current_user` 校验。

- `routers/auth.py register()`：先查用户名是否存在 → bcrypt 哈希（`auth.py get_password_hash`）→ `db.add + commit + refresh` → 直接签发 JWT 并返回（注册即登录）。【事实】
- `routers/auth.py login()`：按用户名查用户，`verify_password` 比对，失败统一 401「用户名或密码错误」（不区分用户不存在/密码错，防枚举）。【事实】
- `auth.py create_access_token()`：HS256 签名，payload 仅 `sub=str(user.id)` + `exp`，有效期 7 天（`ACCESS_TOKEN_EXPIRE_MINUTES = 60*24*7`）。【事实】
- `auth.py get_current_user()`：`HTTPBearer` 取 token → `jwt.decode` → 取 `sub` → **每次请求都回库查 User** 确认用户存在。【事实】
- 前端会话恢复：`App.vue onMounted` 有 token 则调 `/api/auth/me`；401 时 `api/index.ts` 响应拦截器清 token 并跳 `/login`；路由守卫 `router/index.ts beforeEach` 按 `meta.requiresAuth` 拦截。【事实】

**要点问题**：
1. 【事实】`auth.py:12` 缺省密钥 `"your-secret-key-change-in-production"`；`docker-compose.yml:40` 又把弱密钥 `quiz-master-secret-key-2024` 作为默认值硬编码进仓库。生产若不改 `SECRET_KEY` 环境变量，任何人可伪造任意用户 token。
2. 【事实】`get_current_user` 只捕获 `JWTError`；签名合法但 `sub` 非数字时 `int(user_id)` 抛 `ValueError` → 未捕获 → 500（`auth.py:57`）。在缺省密钥可被猜解的前提下，这给了攻击者一个稳定的 500 触发点。
3. 【事实】无登出失效机制：`stores/auth.ts logout()` 只清 localStorage，服务端无黑名单/刷新机制，7 天内 token 始终有效。token 存 localStorage 也使其暴露于 XSS 窃取面。
4. 【事实】`register()` 对用户名「先查后插」存在竞态（`routers/auth.py:14-19`）：并发同名注册时靠 DB 唯一约束兜底，但代码没有捕获 `IntegrityError`，会返回 500 而非 400，且 session 未显式 rollback（依赖 `get_db` 关闭时清理）。
5. 【事实】`main.py:16-22` CORS 配置 `allow_origins=["*"]` 且 `allow_credentials=True`：浏览器规范下该组合非法（带凭证时 `*` 不生效），同时语义上等于全开放，属于配置错误。
6. 【事实】服务端对用户名/密码无任何强度/长度校验（`schemas.py UserCreate` 仅 `str`）；前端 `LoginView.vue isFormValid` 要求 ≥3/≥6 位，但可绕过前端直接调 API。bcrypt 本身对超过 72 字节的密码静默截断（算法特性）。

### 2.2 科目与题目的归属控制

**数据模型**（`models.py`）：`User 1—n Subject 1—n Question`；`User 1—n PracticeRecord`，`Subject 1—n PracticeRecord`；ORM 层全部 `cascade="all, delete-orphan"`。【事实】

**归属校验模式**：所有读/改/删都在查询条件里强制 `user_id == current_user.id`：
- 科目：`routers/subjects.py` 全部 5 个端点按 `Subject.user_id == current_user.id` 过滤。【事实】
- 题目：`routers/questions.py` 通过 `join(Subject).filter(Subject.user_id == current_user.id)` 间接校验归属；`create_question` 先校验 `subject_id` 属于本人再插入。【事实】
- 练习/统计：`routers/practice.py`、`routers/stats.py` 同样先验证科目归属。【事实】

**结论：越权访问防护是完整的**。【事实】找不到他人资源时统一返回 404（不暴露资源是否存在）。唯一例外是 `routers/stats.py get_subject_stats()`：科目不存在/不属于本人时返回 `{"error": "科目不存在"}` 且 **HTTP 状态码仍是 200**（`stats.py:78`），与其它接口的 404 语义不一致，前端无法靠状态码区分错误。【事实】

### 2.3 开始练习 → 渲染 → 提交 → 判题 → 落库 → 统计

**完整时序**：

1. **开始练习**：`SubjectView.vue startPractice()` / `HomeView.vue handlePractice()` → 路由 `/practice/:subjectId` → `PracticeView.vue onMounted` → `stores/practice.ts startPractice()` → `POST /api/practice/start`（`routers/practice.py start_practice`）：校验科目归属 → 取该科目**全部**题目（按 `created_at` 升序）→ 返回 `PracticeQuestionsResponse{questions: [...]}`。前端存入 Pinia（`questions`、`currentIndex`、`answers: Map`）。
2. **题型渲染**：`PracticeView.vue` 把当前题传给 `QuestionRenderer.vue`：`needsOptions`（single/multiple/boolean）渲染选项按钮组（多选为 toggle 累加数组），fill/essay 渲染 textarea；`handleOptionClick`/`handleTextAnswer` emit `answer` 事件 → `practiceStore.setAnswer(questionId, answer)` 写入 `answers` Map。
3. **提交**：`PracticeView.vue handleNext()` 到最后一题时**仅跳转** `/practice/:subjectId/result`，真正提交发生在 `PracticeResultView.vue onMounted` → `practiceStore.submitPractice()`：把 `answers` Map 转成 `[{question_id, user_answer}]` 数组 POST `/api/practice/submit`。
4. **服务端判题**（`routers/practice.py submit_practice`）：
   - 校验科目归属 → 按 `question_id IN (...)` **且** `subject_id == data.subject_id` 查题，构建 `question_map`；
   - 逐条比对：`list==list` 用 `set` 相等（多选，与顺序无关）；`str==str` 用 `strip().lower()` 相等（单选/判断/填空/简答）；类型不一致时退化为 `str()==str()`；
   - 未匹配到题目的提交项 `continue` 静默跳过；
   - `total_count = len(details)`（实际判分条数）。
5. **落库**：构造一条 `PracticeRecord(user_id, subject_id, total_count, correct_count, answers=details JSON)`，`db.add + commit` —— 整个提交只写一行记录，单次 commit。【事实】
6. **结果展示**：结果页用 `result.details` 标注对错；「显示答案」开关把 `showAnswer=true` 传给 `QuestionRenderer.vue`，其 `isCorrect()` **直接用题目对象里自带的 `question.answer`** 渲染正确答案与解析。
7. **统计生成**：`StatsView.vue onMounted` → `GET /api/stats/overview`（`routers/stats.py get_overview_stats`）：查本人所有科目 → **逐科目再查**该科目全部练习记录 → Python 内存中累加 `total/correct` → 计算各科与全局正确率（`round(correct/total*100)`）→ Chart.js 渲染柱状图/环形图。另有 `GET /api/practice/history`（最近 50 条）和 `GET /api/stats/subject/{id}`（单科目全部记录趋势）未被当前前端页面引用。【事实】

**状态变化**：练习过程状态全部在 Pinia 内存（`stores/practice.ts`），刷新页面即丢失但 Pinia 在 SPA 内跨路由保留（结果页依赖它取 `questions`）；持久化状态只有提交后的一行 `practice_records`。【事实】

**事务范围**：每个请求一个 Session（`database.py get_db`），各端点均为「查询 + 单次 commit」；没有跨表多写，因此单请求内原子性是够的，但没有重试/回滚处理，commit 抛错即 500。【事实】

**信任边界**：浏览器 ↔ nginx/后端是唯一边界。当前设计把判题放在服务端（正确），但把正确答案下发到了边界之外（见 §4.1），使服务端判题形同虚设。

---

## 3. README / init.sql / Docker 一致性核对

| # | 结论 | 性质 | 依据 |
|---|---|---|---|
| 1 | **`database/init.sql` 在 Docker 部署中根本不会执行**：`docker-compose.yml` 的 db 服务没有把它挂载到 `/docker-entrypoint-initdb.d/`。实际建表靠 `main.py:7` 的 `create_all`，种子数据（admin 用户、示例科目、3 道示例题）永远不会入库 | 【事实】 | `docker-compose.yml:4-19` vs `database/init.sql` |
| 2 | 即使挂载执行，init.sql 与 ORM 也存在**枚举名错位**：init.sql 建 `question_type` 枚举，SQLAlchemy `Enum(QuestionType)` 默认生成名为 `questiontype` 的类型 | 【推断】（SQLAlchemy 默认命名规则；因 #1 当前不会触发） | `init.sql:2` vs `models.py:52` |
| 3 | init.sql 种子题的**数据格式与应用契约不兼容**：options 是字符串数组 `'["Windows",...]'`，而响应模型要求 `List[QuestionOption]`（`{id, text}` 对象）。若种子题真入了库，它们不会到达前端渲染层——FastAPI 在序列化 `List[Question]` 响应时就会因 `"Windows"` 无法校验为 `QuestionOption` 抛 `ResponseValidationError`，相关列表/详情/start 接口直接 500。另外判断题答案 `'true'` 与应用内固定的 `"A"/"B"` 选项 id（`QuestionFormView.vue handleTypeChange`）也不一致 | 【事实】（响应校验路径与格式对比可见；前提是该数据能绕过应用入库校验） | `init.sql:55-58` vs `schemas.py:70-72,95-101`、`QuestionFormView.vue:58-63` |
| 4 | admin 的 `password_hash` 是作者自述的占位哈希，无法通过 bcrypt 校验；且 README 未提及该账号 | 【事实】 | `init.sql:45-48` 注释 |
| 5 | README 技术栈（Vue3+Vite+TS+Tailwind3+Radix Vue / FastAPI+SQLAlchemy+PostgreSQL15）与 `package.json`、`requirements.txt`、compose 的 `postgres:15-alpine` **一致**；端口（前端 3000/后端 8000）与 compose、vite、nginx **一致** | 【事实】 | `README.md`、`package.json`、`docker-compose.yml:5,26,37` |
| 6 | README 项目结构未列出 `database/` 与 `.github/`；README 未说明种子数据的存在（而种子数据实际也不会生效，见 #1） | 【事实】 | `README.md:60-80` |
| 7 | `requirements.txt` 中 `pydantic-settings` 全仓库无引用（死依赖）；`python-multipart` 也未被任何表单端点使用 | 【事实】 | 全 backend grep 无 `pydantic_settings` 命中 |
| 8 | 前端 Dockerfile 用 `npm install` 而非 `npm ci`，有 lockfile 却不锁定安装，可复现性弱 | 【事实】 | `frontend/Dockerfile:6` |
| 9 | CI（`.github/workflows/ci.yml`）只构建镜像 + `curl /api/health`，无单测/lint/类型检查；`vue-tsc` 类型检查只在 `npm run build` 中执行（Docker 构建会跑到） | 【事实】 | `ci.yml` |

---

## 4. 重点问题分析

### 4.1 正确答案是否被提前返回？—— **是，严重泄露**【事实】

- `POST /api/practice/start` 的响应模型是 `PracticeQuestionsResponse{questions: List[Question]}`，而 `schemas.py Question` 继承 `QuestionBase`，**包含 `answer` 和 `explanation` 字段**（`schemas.py:75-101, 131-132`）。`routers/practice.py:34` 直接把 ORM 对象透传。
- 前端 `types/index.ts Question` 也声明了 `answer`，`QuestionRenderer.vue:25-30 isCorrect()` 在客户端读取 `question.answer` 标绿/标红——即「判题」逻辑事实上在前端也有一份，服务端判分只是走形式。
- 攻击路径：开始练习后抓包/读 Pinia 即得全部答案，可构造全对提交，统计完全失真。
- 连带：`GET /api/questions`（列表/详情）也返回 answer，对「本人管理题库」场景是合理需求，但练习场景必须裁剪字段（应新增不含 answer 的 `PracticeQuestion` schema）。

### 4.2 遗漏 / 重复提交题目会怎样？【事实】

- **遗漏（漏答）**：`PracticeView.vue` 里未作答的题不会进入 `answers` Map，`submitPractice()` 只发送已答项；后端 `total_count = len(details)`（`practice.py:95`）只按实际判分条数计。→ **漏答题既不计入分母也不计为错误，只答会做的题即可刷出 100% 正确率**，统计口径被用户可控地抬高。
- **重复（同一题提交两次）**：判分循环 `for answer_item in data.answers`（`practice.py:63`）不去重，同一 `question_id` 出现 N 次就判 N 次、计入 `total_count` 与 `correct_count` 各 N 次。→ 客户端可任意放大答题数、操纵正确率。
- **提交不存在的/他人科目的 question_id**：查询带 `subject_id == data.subject_id` 过滤（`practice.py:53-56`），匹配不到时 `continue` 静默丢弃（`practice.py:65-66`），不报 400。越权题目进不来（好），但非法输入无反馈（坏）。
- **重复提交整张试卷（无幂等）**：API 层面每次成功的 POST `/submit` 都新插一行 `PracticeRecord`，无幂等键——直接用 API 重放同一 payload 必产生重复记录。前端各导航路径的实际行为需要逐一区分：
  - **硬刷新 / 直接访问结果页 URL（待修复行为）**：Pinia 被清空，`subjectId` 为 `null`，`submitPractice()` 发出 `subject_id: null`，被 `PracticeSubmit.subject_id: int` 的 Pydantic 校验拒绝 → **422，不会新增记录**。且 `PracticeResultView.vue onMounted` 的 `try/finally` 无 `catch`，错误被静默吞掉，`result` 保持 `null` 而模板没有对应分支 → **用户看到无任何提示的空白页**。这是明确的待修复缺陷：应重定向回练习页/科目页或展示错误态，而不是空白。
  - **SPA 内后退再前进（第二次落的是 0/0 空记录，不是重复成绩）**：结果页 → 浏览器后退会重新进入练习页，`PracticeView.vue onMounted`（第 13-15 行）再次执行 `startPractice()`，其内部 `answers.value = new Map()`（`stores/practice.ts:24`）**把已答记录全部清空**（`currentIndex` 也归零，questions 重新拉取）；再前进回到结果页，`onMounted` 再次触发 `submitPractice()`，此时 subjectId 仍在但 answers 为空 → 提交 `answers: []` 成功 → **第二次落库的是 `total_count=0, correct_count=0` 的空记录**，第一次的真实成绩记录仍然保留。结果页显示「共 0 题，答对 0 题」，且因 `details` 为空，`isQuestionCorrect` 对全部题目返回 false，题目回顾区把所有题标成「错误」。
- **空答卷提交**：除上述后退→前进路径外，SPA 流程内一题未答直接走到最后一题点提交，同样发出合法的 `answers: []`（`List[PracticeAnswerItem]` 无 min_length）→ 落 0/0 空记录。该类记录被统计的 `practice_count>0` 计入练习次数，正确率计算有 `question_count>0` 保护不会除零，但会虚增「练习次数」并污染科目记录列表。

### 4.3 跨用户越权？—— **不能直接越权**【事实】

- 所有查询路径（科目/题目/练习/统计）都强制 `user_id == current_user.id` 或经 `Subject.user_id` join 过滤；`submit_practice` 的取题查询同时限定 `subject_id` 且该 subject 已验过归属，A 用户无法把 B 用户的题目塞进自己的提交里刷分，也读不到 B 的任何记录。
- 风险点不在越权读取，而在「本人数据完整性」可被本人恶意操纵（§4.1/§4.2），以及弱密钥下伪造任意身份（§2.1-1）。

### 4.4 统计口径是否准确？【事实 + 推断】

- 【事实】分母是「历次提交的判分条数之和」（`stats.py:35-36`），不是「科目题数」也不是「去重题数」。同一题练 10 次计 10 次；漏答不计（§4.2）。所以它度量的是「答题尝试正确率」，而非「知识点掌握率」，重复刷已掌握的题会系统性抬高指标。
- 【事实】全局正确率 `overall_accuracy` 只累加有练习记录的科目（`stats.py:38` 的 `if practice_count > 0` 同时包裹了累加），无练习科目不计入——口径自洽但与「答题总数」卡片并列展示时易误读。
- 【事实】正确率一律 `round()` 取整（`models.py accuracy`、`stats.py:39,54`），精度损失可接受。
- 【推断】由于 §4.2 的 0/0 空记录（后退→前进重进结果页、空答卷提交两条路径），`total_practices`（练习次数）会被虚增；由于 §4.1 答案泄露，所有正确率指标在威胁模型下都不可信。

### 4.5 性能问题

1. **N+1 / 全量懒加载**：`list_subjects` 的响应模型含 `question_count`，它是 `models.py:42-44` 的 `@property`，`len(self.questions)` 对每个科目触发一次全量 questions 懒加载（取整行只为计数）。【事实】
2. **统计 N+1 + 内存聚合**：`get_overview_stats` 对每科目单独查一次 records 并全量拉进 Python 求和（`stats.py:27-36`），应改为一次 `GROUP BY subject_id` 的聚合查询。【事实】
3. **练习全量取题**：`start_practice` 一次性返回科目全部题目（含答案，见 §4.1），无分页/抽题/乱序，科目大时负载与泄露面同步放大。【事实】
4. **缺索引**：`questions.subject_id`、`practice_records.(user_id, subject_id)` 等外键列在 `models.py` 与 `init.sql` 中均无显式索引（只有主键和 `users.username` 有）；数据量增长后按科目/用户过滤的查询会全表扫。【事实】（SQLite/PG 都不会自动给 FK 建索引）
5. **每请求回库验用户**：`get_current_user` 每请求一次 User 查询（`auth.py:57`），属可接受但可缓存的开销。【事实】
6. 【推断】`GET /api/stats/subject/{id}` 返回该科目全部历史记录无分页，长期使用后响应体会持续增大；`/api/practice/history` 有 `limit(50)` 无此问题。

---

## 5. 最值得补测的场景（按优先级）

1. **答案泄露回归测试**：`/api/practice/start` 响应中不得出现 `answer`/`explanation` 字段（当前必失败，驱动修复）。
2. **提交健壮性**：空 answers 数组；重复 question_id；混入他人科目/不存在/已删除题目的 question_id；answers 缺科目全部题目。断言 total_count 口径与是否应 400。
3. **幂等性与导航状态**：硬刷新结果页断言 422、记录数不变，且前端不得停在空白页（应重定向或展示错误态——当前为待修复行为）；SPA 内后退再前进，断言不产生第二条 0/0 空记录（当前必失败：后退时 `startPractice` 清空 answers，前进时空提交成功）；直接用 API 重放同一 payload 两次，断言幂等或拒绝（当前必失败，产生重复记录）；空 `answers: []` 提交断言是否允许（需先定义口径）。
4. **判分矩阵**：多选乱序相等判对、多选含重复元素（`["A","A"]` vs `["A"]`，set 去重后判对——确认是否期望）；填空大小写/首尾空格；简答exact-match 判错（语义等值但字符串不等）；答案为数字/bool 时走 `str()==str()` 分支的行为。
5. **越权**：A 用户 token 请求 B 的 subject/question/stats/submit，断言一律 404 且记录数不变。
6. **注册并发**：并发同名注册，断言一个 200 一个 400（当前会 500）。
7. **JWT 边界**：过期 token、`sub` 非数字的合法签名 token（断言 401 而非 500）、篡改签名。
8. **删除级联**：删科目后其 questions 与 practice_records 是否按 `cascade` 清除、统计是否随之归零。
9. **统计口径**：含空记录/部分作答记录时 overview 的数字是否符合预期口径（先定义口径再断言）。
10. **Docker 全链路**：`docker compose up` 后注册→建题→练习→统计闭环（CI 目前只探活）。

## 6. 适合扩展功能的模块位置

- **练习会话化 / 一次性提交 / 幂等校验（防刷与答案裁剪的共同前提）**：`routers/practice.py` + `models.py` 新增 `PracticeSession` 表（服务端绑定本次题目集、创建时间、提交状态），`start` 创建会话并返回 session_id，`submit` 按会话判题、仅允许提交一次（重复提交返回首个结果或直接拒绝，实现幂等）。前端改动集中在 `stores/practice.ts`。
- **答案裁剪（必须先完成上一项，不能单独实施）**：`schemas.py` 新增 `PracticeQuestion`（无 answer/explanation），改 `practice.py start_practice` 的 response_model。**前提论证**：若只裁 start 而在现有 submit 响应中返回答案，由于 submit 无会话绑定、无提交次数限制，作弊客户端可先用全 dummy 答案提交一次、从响应中收割全部正确答案，再提交一次全对答案——泄露只是从 start 转移到了 submit，且还多落一条垃圾记录。因此只有在「服务端会话绑定题目集 + 一次性提交 + 幂等」落地后，正确答案才能安全地随那次唯一有效的提交响应返回。满足前提后的两处同步调整：
  1. **submit 响应**：`PracticeAnswerResult` 扩展 `correct_answer`/`explanation` 字段（判题循环里本就有 `question.answer`，透传即可），仅在该次有效提交的响应中下发。
  2. **结果页回显**：`QuestionRenderer.vue` 的 `isCorrect()`（第 25-30 行）当前直接读 `question.answer`，fill/essay 的「参考答案」块和解析块也读 `question.answer/explanation`——start 不再下发后这些全部失效。需改为由父组件把服务端返回的正确性/答案以 props 注入；`PracticeResultView.vue` 的 `isQuestionCorrect` 已走 `result.details`（这条路不受影响），但传入 `QuestionRenderer` 的显示逻辑要切换到服务端数据驱动。
- **判分策略扩展（填空多答案、简答人工/AI 评分）**：把 `practice.py:69-80` 的比对逻辑抽为按 `QuestionType` 分派的 grader 模块；`PracticeRecord.answers` JSON 已留扩展余地。
- **统计增强（趋势、去重掌握率）**：`routers/stats.py`，顺手把内存聚合改为 SQL 聚合；前端图表落点在 `StatsView.vue`。
- **题库共享/公开科目**：`models.py Subject` 加 `is_public`，查询层在 `subjects.py`/`questions.py` 的归属过滤处加 OR 分支——归属校验集中、改动面小。
- **认证增强（刷新 token、登出吊销、密码策略）**：`auth.py`（签发/校验集中在此）+ `schemas.py UserCreate` 加校验。

## 7. 新人推荐阅读顺序

1. `README.md` → `docker-compose.yml` → `backend/Dockerfile`、`frontend/nginx.conf`、`frontend/vite.config.ts`：建立部署与请求流向全貌（前端 :3000 → /api → 后端 :8000 → PG）。
2. `backend/app/main.py` → `database.py` → `models.py` → `schemas.py`：摸清 5 张表、枚举、API 契约。
3. `backend/app/auth.py` → `routers/auth.py`：认证闭环（哈希、签发、校验、当前用户依赖注入）。
4. `routers/subjects.py` → `routers/questions.py`：归属校验模式（本项目权限模型的核心套路）。
5. `routers/practice.py` → `routers/stats.py`：业务主线（判题、落库、统计），对照本文 §4 看已知缺陷。
6. 前端：`src/api/index.ts` → `stores/auth.ts` → `router/index.ts`（守卫）→ `views/LoginView.vue`。
7. 前端主线：`stores/practice.ts` → `views/PracticeView.vue` → `components/QuestionRenderer.vue` → `views/PracticeResultView.vue` → `views/StatsView.vue`。
8. 最后读 `database/init.sql` 并对照本文 §3 理解它为何当前不生效。

---

### 附：核心事实速查

| 结论 | 关键依据 |
|---|---|
| 答案随 start 接口提前下发 | `routers/practice.py:34`、`schemas.py:95-101,131-132`、`QuestionRenderer.vue:25-30` |
| 漏答不计分母、重复提交重复计分 | `routers/practice.py:63-66,95`、`stores/practice.ts:56-65` |
| 硬刷新结果页 422 + 空白页（待修复）；SPA 后退→前进第二次落 0/0 空记录 | `PracticeResultView.vue:33-39`、`PracticeView.vue:13-15`、`stores/practice.ts:21-32,62-65`、`schemas.py:114-116`、`practice.py:92-100` |
| 无跨用户越权 | `subjects.py`、`questions.py:18-20,35-38`、`practice.py:44-56` 的 user_id 过滤 |
| stats 错误返回 200 | `routers/stats.py:78` |
| init.sql 不被执行、种子格式不兼容 | `docker-compose.yml`（无挂载）、`init.sql:55-58` vs `schemas.py:70-72` |
| 弱密钥默认值 | `auth.py:12`、`docker-compose.yml:40` |
| N+1：question_count 与统计聚合 | `models.py:42-44`、`stats.py:27-36` |
