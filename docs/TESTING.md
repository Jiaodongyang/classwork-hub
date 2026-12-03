# 测试说明

## 1. 后端自动测试

在项目根目录执行：

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest
```

本次验收机器没有全局 `python` 命令，实际使用项目内隔离解释器：

```powershell
& '..\.tools\python312\python.exe' -m pytest --basetemp=.pytest-tmp -p no:cacheprovider
```

`.tools/` 只用于本机验证，已被 Git 忽略。

阶段 1 测试覆盖：

- 健康检查。
- 8 张业务表创建。
- 老师注册并返回老师身份。
- 学生注册并返回学生身份。
- 使用令牌恢复当前用户。
- 重复手机号拒绝。
- 正确密码登录。
- 错误密码拒绝。
- 未登录访问个人资料拒绝。
- 手机号格式错误拒绝。
- 弱密码拒绝。

阶段 2 测试覆盖：

- 老师创建班级并获得 6 位邀请码。
- 连续创建的班级邀请码不同。
- 学生不能创建班级。
- 学生凭邀请码加入班级，且一个学生可加入多个班。
- 邀请码会去除首尾空格并不区分大小写。
- 重复加入同一班级返回明确中文提示。
- 无效邀请码不能加入。
- 老师不能调用学生入班接口。
- 学生能看到已加入班级，老师能看到自己创建的班级。
- 非本班学生不能查看班级详情。
- 任课老师能查看成员姓名、手机号和加入时间。
- 其他老师或学生不能查看班级成员。
- 未登录访问班级接口返回 `401`。

## 2. 前端构建检查

```powershell
cd frontend
npm.cmd install
npm.cmd run build
```

构建成功条件：

- TypeScript 严格检查无错误。
- Vite 生成 `frontend/dist`。
- 构建产物不会提交到 Git。

## 3. 手工验收流程

1. 启动后端：

   ```powershell
   cd backend
   .\.venv\Scripts\Activate.ps1
   python -m uvicorn app.main:app --reload
   ```

2. 启动前端：

   ```powershell
   cd frontend
   npm run dev
   ```

3. 浏览器打开 `http://127.0.0.1:5173`。
4. 使用本地演示学生账号登录，确认进入学生首页。
5. 退出后使用本地演示老师账号登录，确认进入老师首页。
6. 登录后刷新页面，确认身份恢复且仍进入对应首页。
7. 清理 `localStorage` 后刷新，确认回到登录页。
8. 直接请求 `/api/auth/me` 且不带令牌，确认返回 `401`。
9. 检查浏览器窄屏宽度 320px、375px 和 430px，确认没有横向滚动。
10. 老师登录后创建班级，确认页面显示新的 6 位邀请码和复制按钮。
11. 退出老师账号，学生登录后输入该邀请码，确认加入成功且班级出现在列表中。
12. 再次输入同一邀请码，确认显示“你已经加入这个班级”。
13. 输入不存在的 6 位邀请码，确认显示“邀请码无效，请向老师确认”。
14. 重新登录老师账号并展开成员，确认名单中显示刚才加入的学生。

## 4. 实际测试结果

记录日期：2026-12-03。

- 阶段 2 后端自动测试：`16 passed, 1 warning in 7.54s`。警告为 Starlette 测试客户端中的 anyio 弃用别名，不影响测试结果。
- 阶段 2 前端生产构建：TypeScript 严格检查通过，Vite 转换 34 个模块并成功生成 `frontend/dist`。
- HTTP 冒烟：健康检查返回 `ok`；老师演示账号恢复为 `teacher`；学生演示账号恢复为 `student`。
- 静态页面冒烟：FastAPI 托管 `frontend/dist` 后，根页面返回 `200` 和 `text/html; charset=utf-8`。

自动测试和构建已完成真实运行。当前页面是等待设计草图的临时功能版；320px、375px、430px 的真实手机视觉检查、触屏操作和微信内置浏览器兼容性仍需在草图确定后补做，不能以构建成功替代真人视觉验收。
