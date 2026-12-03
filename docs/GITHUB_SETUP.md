# GitHub 仓库说明

## 1. 仓库基本信息

仓库名：

```text
classwork-hub
```

Description：

```text
面向中小型补习班的移动端作业与试卷管理平台：年级直达、作业提交与批改、试卷库、公告和统计。
```

Topics：

```text
education, homework, classroom-management, fastapi, react, sqlite, h5
```

当前远程仓库：

```text
https://github.com/Jiaodongyang/classwork-hub.git
```

建议保持 Private。项目会涉及姓名、手机号、作业图片和试卷，公开前必须确认仓库没有真实业务数据。

## 2. 当前仓库状态

- 正式目录：`C:\Users\lenovo\Documents\Codex\classwork-hub`
- 当前分支：`main`
- 远程名：`origin`
- 远程地址：`https://github.com/Jiaodongyang/classwork-hub.git`
- 本地已有提交历史，不需要再次执行 `git init`。
- 远程已经存在，不需要重新创建仓库。

## 3. 首次在其他电脑恢复

其他电脑只需要克隆已有仓库：

```powershell
git clone https://github.com/Jiaodongyang/classwork-hub.git
cd classwork-hub
```

若 Git 提示 `dubious ownership`，按错误提示把正式目录加入安全目录，而不是删除仓库：

```powershell
git config --global --add safe.directory C:/Users/lenovo/Documents/Codex/classwork-hub
```

如果仓库路径不同，应替换为该电脑上的实际绝对路径。

## 4. 提交前检查

在项目根目录执行：

```powershell
cd C:\Users\lenovo\Documents\Codex\classwork-hub
git status
git diff --check
git remote -v
git log --oneline --decorate -5
```

确认以下内容没有被提交：

- `.env` 或任何真实密钥。
- SQLite 数据库文件。
- 学生上传图片、试卷文件和生产备份。
- 真实姓名、手机号、名单和成绩。
- `node_modules`、`frontend/dist`、`.tools/`、`work/` 和临时测试目录。

建议先分两次提交：业务代码一次，文档一次。不要使用 `git add -A` 盲目把未知文件加入提交。

## 5. 推荐手工提交步骤

### 第一步：提交业务代码

```powershell
cd C:\Users\lenovo\Documents\Codex\classwork-hub
git status
git diff --check
git add backend frontend
git commit -m "feat: add grade-based mobile workspace"
```

### 第二步：提交产品与实验文档

```powershell
git add README.md docs
git commit -m "docs: align grade-based product specification"
```

### 第三步：再次确认

```powershell
git status
git log --oneline --decorate -5
```

### 第四步：推送到 GitHub

```powershell
git push origin main
```

本说明只提供命令，本项目不会自动替用户提交或推送。

## 6. 推送被拒绝时

如果提示远程包含本地没有的提交，先拉取并变基：

```powershell
git pull --rebase origin main
git status
git push origin main
```

发生冲突时，逐个检查冲突文件并重新运行后端测试和前端构建，然后提交。不要使用 `git push --force`，也不要执行 `git reset --hard`。

## 7. GitHub 网页设置

在仓库首页 `About` 区域填写：

- Description：使用本文开头的统一描述。
- Topics：只保留 `education`、`homework`、`classroom-management`、`fastapi`、`react`、`sqlite`、`h5`。
- 不建议添加 `wechat`，因为当前产品是 Web H5，微信只是浏览器入口，不是微信小程序。

提交前最终确认：

```powershell
git status
git diff --check
```
