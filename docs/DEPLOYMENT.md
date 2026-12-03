# 部署说明（阶段 1）

## 运行要求

- Python 3.11 或更高版本
- Node.js 20 或更高版本
- npm 10 或更高版本
- 一个可通过 HTTPS 访问的域名

## 后端环境变量

复制示例配置：

```powershell
cd backend
Copy-Item .env.example .env
```

生产环境必须修改：

```text
JWT_SECRET=<至少 32 字节的随机字符串>
SEED_DEMO=false
CORS_ORIGINS=https://你的域名
```

不要把 `.env` 提交到 GitHub。

## 构建前端

```powershell
cd frontend
npm install
npm run build
```

构建结果位于 `frontend/dist`。FastAPI 检测到该目录后会直接托管静态页面。

## 启动后端

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 上线前检查

- 使用 HTTPS 反向代理。
- 修改默认开发令牌密钥。
- 关闭演示账号。
- 限制数据库和上传目录的文件权限。
- 定期备份 SQLite 数据库与上传目录。
- 检查 CORS 只允许正式前端域名。
- 日志中不输出密码、令牌和真实学生资料。

## 当前部署边界

阶段 1 只包含登录、身份分流和基础页面。班级、作业、试卷、公告等功能尚未实现，不能作为完整生产系统部署。
