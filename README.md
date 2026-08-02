# 📚 Quiz Master - 题库练习网站

大学生期末复习题库练习平台，帮助你高效备考！

## 🚀 快速开始

### 使用 Docker Compose（推荐）

```bash
# 一键启动所有服务
docker compose up -d

# 访问应用
# 前端: http://localhost:3000
# 后端 API: http://localhost:8000/docs
```

### 本地开发

**前端:**

```bash
cd frontend
npm install
npm run dev
```

**后端:**

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## ✨ 功能特性

- 🔐 **用户认证** - 注册/登录，JWT Token 认证
- 📚 **科目管理** - 创建、编辑、删除科目
- 📝 **题目管理** - 支持 5 种题型
  - 单选题
  - 多选题
  - 判断题
  - 填空题
  - 简答题
- 🎯 **答题练习** - 逐题作答，实时记录
- 📊 **结果预览** - 显示/隐藏答案，正确率统计
- 📈 **数据统计** - 图表展示学习进度

## 🛠 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Vue 3 + Vite + TypeScript + TailwindCSS 3 + Radix Vue |
| 后端 | Python FastAPI + SQLAlchemy + PostgreSQL 15 |
| 容器化 | Docker + Docker Compose 一键启动 |

## 📁 项目结构

```
vibe-quiz-master/
├── frontend/          # Vue 前端
│   ├── src/
│   │   ├── components/
│   │   ├── views/
│   │   ├── stores/
│   │   ├── router/
│   │   └── api/
│   └── Dockerfile
├── backend/           # FastAPI 后端
│   ├── app/
│   │   ├── routers/
│   │   ├── models.py
│   │   ├── schemas.py
│   │   └── main.py
│   └── Dockerfile
└── docker-compose.yml
```

## 📄 License

MIT
