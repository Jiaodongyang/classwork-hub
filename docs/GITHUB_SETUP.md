# GitHub 建仓说明

## 推荐仓库信息

**Repository name**

```text
classwork-hub
```

**Description**

```text
面向中小型补习班的移动端班级作业与试卷管理平台：班级邀请、作业提交与批改、试卷库、公告和统计。
```

**Topics**

```text
education, homework, classroom-management, fastapi, react, sqlite, h5, wechat
```

**Visibility**

建议先创建私有仓库，完成开发和真人试跑后再决定是否公开。项目会涉及手机号、学生姓名、作业图片等个人信息，不应在公开仓库中包含真实业务数据。

## 网页创建步骤

1. 登录 GitHub。
2. 点击右上角 `+`，选择 `New repository`。
3. Repository name 填入 `classwork-hub`。
4. Description 粘贴上面的仓库描述。
5. 选择 `Private` 或 `Public`。
6. 不要勾选自动创建 README、`.gitignore` 或 License，因为本地已有文件。
7. 创建仓库后复制仓库地址。

## 初始化本地仓库

本项目本地仓库已经初始化，不需要重复执行 `git init`。新环境或重新迁移仓库时可参考以下命令：

在 PyCharm 的 Terminal 中执行：

```powershell
cd C:\Users\lenovo\Documents\Codex\classwork-hub
git init -b main
git add .
git commit -m "docs: initialize project plan and experiment log"
```

当前正式的首次提交为 `1578ba7 docs: initialize project plan and experiment log`。

如果 Git 提示未配置用户信息：

```powershell
git config --global user.name "你的 GitHub 用户名"
git config --global user.email "你的 GitHub 邮箱"
```

## 连接远程仓库

将 `<你的用户名>` 替换为 GitHub 用户名：

```powershell
git remote add origin https://github.com/<你的用户名>/classwork-hub.git
git push -u origin main
```

当前项目尚未配置 `origin`，GitHub 空仓库创建完成后再执行以上命令。

如果使用 SSH：

```powershell
git remote add origin git@github.com:<你的用户名>/classwork-hub.git
git push -u origin main
```

## 推送前检查

```powershell
git status
git remote -v
git log --oneline --decorate -5
```

确认以下内容没有被提交：`.env`、密钥、SQLite 数据库、学生上传文件、真实手机号或名单、`node_modules`、`frontend/dist`、`work/`。

