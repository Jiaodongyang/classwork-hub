# Classwork Hub API 说明

本文档按当前代码实际行为说明主接口。运行后可访问 `http://127.0.0.1:8000/docs` 使用 Swagger 调试。

## 1. 基本约定

- API 前缀：`/api`
- 数据格式：JSON；文件上传使用 `multipart/form-data`
- 认证：除注册、登录和健康检查外，请求头携带 `Authorization: Bearer <access_token>`
- 时间：请求使用 ISO 8601，例如 `2026-12-31T15:00:00+08:00`；响应统一返回 UTC 时间
- 错误：常见状态码为 `401` 未登录或令牌失效、`403` 无权限、`404` 不存在、`409` 冲突、`413` 文件过大、`422` 参数不合法
- 角色：`teacher` 或 `student`
- 年级：只允许 `高一`、`高二`、`高三`

学生注册时必须且只能选择一个年级。老师注册时必须选择 1–3 个管理年级。老师只能向自己管理的年级发布作业、试卷和公告。

## 2. 认证与个人资料

### `POST /api/auth/register`

学生注册示例：

```json
{
  "phone": "13900000002",
  "password": "Student123",
  "name": "李同学",
  "role": "student",
  "grades": ["高一"]
}
```

老师注册示例：

```json
{
  "phone": "13800138000",
  "password": "Demo1234",
  "name": "王老师",
  "role": "teacher",
  "grades": ["高一", "高二", "高三"]
}
```

成功返回 `201`，响应包含 `access_token`、有效期和用户资料。手机号已注册返回 `409`。

### `POST /api/auth/login`

```json
{
  "phone": "13800138001",
  "password": "Demo1234"
}
```

成功返回登录令牌和完整用户资料。手机号或密码错误返回 `401`。

### `GET /api/auth/me`

读取当前用户，返回姓名、手机号、身份、年级和创建/更新时间。前端刷新页面时用它恢复登录态。

### `PATCH /api/auth/me`

修改姓名或年级，至少提交一项：

```json
{
  "name": "李同学",
  "grades": ["高二"]
}
```

学生修改后仍必须保留一个年级；老师必须保留 1–3 个管理年级。注册资料保存在 SQLite 中，退出、刷新或换设备重新登录无需重复注册。

## 3. 年级直达主接口

### `GET /api/grade-dashboard`

返回当前用户的年级首页汇总：

- 学生：待办作业、7 天内截止、被打回数量、最近公告。
- 老师：管理年级、相关学生人数、本人发布作业的待批改数量、7 天内截止、最近自己发布的公告。

### `POST /api/grade-assignments`

老师按年级发布作业。请求使用 `multipart/form-data`：

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `title` | 是 | 2–120 个字符 |
| `due_at` | 是 | 未来时间，ISO 8601 |
| `target_grades` | 是 | 高一/高二/高三，可用中文逗号、英文逗号、顿号或空格分隔 |
| `content` | 否 | 作业正文，最多 10000 个字符 |
| `files` | 否 | 最多 9 个附件；图片单张不超过 2 MB，其他单文件不超过 20 MB |

老师只能选择自己管理的年级。接口内部会为老师准备一个隐藏的“年级作业空间”，作为现有 8 表模型中作业的 `class_id` 存储锚点；该结构不展示给用户。

### `GET /api/grade-assignments`

返回当前用户可见的年级作业：

- 学生：自己年级的作业。
- 老师：自己发布的年级作业。

### `POST /api/grade-announcements`

老师按年级发布公告：

```json
{
  "title": "本周作业提醒",
  "content": "请在周五前完成并提交。",
  "target_grades": ["高一", "高二"]
}
```

### `GET /api/grade-announcements?limit=30`

- 学生：返回自己年级的公告。
- 老师：返回自己发布的公告。
- `limit` 范围为 1–100，默认 30。

### `GET /api/grade-students`

仅老师可调用。返回自己管理年级的学生姓名、手机号、年级和注册时间。该接口只提供名单，不扩大老师对他人作业提交或统计的权限。

## 4. 作业详情与提交

### `GET /api/assignments/{assignment_id}`

学生只能查看自己年级的作业，老师只能查看自己发布的作业。学生响应中的 `my_submission` 为自己最近一次提交。

### `PATCH /api/assignments/{assignment_id}`

仅发布老师可修改标题、正文或截止时间，至少提交一项：

```json
{
  "title": "更新后的作业标题",
  "due_at": "2026-12-31T15:00:00+08:00"
}
```

### `DELETE /api/assignments/{assignment_id}`

仅发布老师可删除。删除时清理作业附件和该作业全部提交图片。

### `GET /api/assignments/{assignment_id}/attachments/{attachment_index}`

鉴权下载附件。`attachment_index` 从 0 开始。

### `POST /api/assignments/{assignment_id}/submissions`

学生提交文字和最多 9 张图片，使用 `multipart/form-data`：

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `content` | 否 | 文字内容，最多 10000 个字符 |
| `images` | 否 | 最多 9 张 JPG/PNG 等受支持图片，单张不超过 2 MB |

文字和图片至少提供一项。普通学生截止后不能首次提交；被打回的学生可在截止后重交。重交会更新 `submitted_at` 并清除旧评分。

### `GET /api/assignments/{assignment_id}/submission`

学生查看自己的提交、分数、评语、打回原因和图片链接。

### `GET /api/assignments/{assignment_id}/submissions`

仅该作业发布老师可查看提交列表。其他老师即使管理相同年级，也不能查看该作业提交。

### `GET /api/submissions/{submission_id}`

学生只能读取自己的提交；发布老师可以读取本人作业下的提交。

### `GET /api/submissions/{submission_id}/images/{image_index}`

鉴权读取提交图片，`image_index` 从 0 开始。

### `POST /api/submissions/{submission_id}/grade`

仅该作业发布老师可评分：

```json
{
  "score": 95,
  "feedback": "步骤完整，注意单位。"
}
```

`score` 为 0–100 的整数。

### `POST /api/submissions/{submission_id}/return`

仅该作业发布老师可打回重交：

```json
{
  "reason": "请补全第 2 题计算过程"
}
```

打回原因至少 2 个字符。已打回且尚未重交时不能再次打回或直接评分。

## 5. 试卷库与收藏

### `POST /api/papers`

仅老师可上传 1 个 PDF 或图片试卷，使用 `multipart/form-data`：

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `title` | 是 | 2–160 个字符 |
| `subject` | 是 | 学科 |
| `grade` | 是 | 高一/高二/高三，且必须在老师管理范围内 |
| `file` | 是 | PDF 或受支持图片；图片不超过 2 MB，PDF 不超过 20 MB |
| `tags` | 否 | 用英文逗号或中文逗号分隔，最多 20 个 |

### `GET /api/papers`

可选查询参数：

| 参数 | 说明 |
| --- | --- |
| `q` | 按标题、学科或标签关键词搜索 |
| `subject` | 按学科筛选 |
| `grade` | 按年级筛选 |
| `tag` | 按标签筛选 |

学生只能看到自己年级的试卷。老师可看到管理年级内的试卷，以及自己历史上传的试卷。老师调整管理年级后，历史试卷仍归原上传老师管理。

### `GET /api/papers/{paper_id}`

鉴权查看试卷详情。不可见或不存在时返回 `404`。

### `PATCH /api/papers/{paper_id}`

只有原上传老师可修改标题、学科、年级或标签，至少提交一项：

```json
{
  "title": "高一数学月考卷",
  "grade": "高一",
  "tags": ["月考", "函数"]
}
```

### `DELETE /api/papers/{paper_id}`

只有原上传老师可删除，同时清理服务器文件。

### `GET /api/papers/{paper_id}/download`

鉴权下载试卷文件。

### `POST /api/papers/{paper_id}/favorite`

收藏当前用户可见的试卷；重复收藏保持幂等。

### `DELETE /api/papers/{paper_id}/favorite`

取消收藏。

### `GET /api/favorites`

返回当前用户收藏的试卷。

## 6. 公告管理

### `GET /api/announcements?class_id={id}&limit=100`

读取当前用户可见的公告。`class_id` 可选，`limit` 范围为 1–200，默认 100。H5 主流程优先使用 `/api/grade-announcements`。

### `GET /api/announcements/{announcement_id}`

读取公告详情，执行年级或发布者范围校验。

### `PATCH /api/announcements/{announcement_id}`

仅公告发布老师可修改标题或正文，至少提交一项。

### `DELETE /api/announcements/{announcement_id}`

仅公告发布老师可删除。

## 7. 统计

### `GET /api/assignments/{assignment_id}/statistics`

仅作业发布老师可查看。返回总学生数、已交、已批改、已打回、未交、逾期、完成率和逐名学生状态。

### `GET /api/grade-dashboard`

H5 首页使用该接口。统计范围遵守年级直达权限：老师只统计自己发布的年级作业。

## 8. 内部兼容接口

以下 `/api/classes/...` 接口保留用于兼容 8 表模型和早期测试，不属于 H5 主流程：

```text
POST   /api/classes
GET    /api/classes
POST   /api/classes/join
GET    /api/classes/{class_id}
GET    /api/classes/{class_id}/members
POST   /api/classes/{class_id}/assignments
GET    /api/classes/{class_id}/assignments
POST   /api/classes/{class_id}/announcements
GET    /api/classes/{class_id}/announcements
GET    /api/classes/{class_id}/statistics
```

这些接口不代表当前产品要求老师创建班级或学生输入邀请码。面向用户的页面不应展示建班、邀请码和入班入口。

## 9. 权限摘要

| 操作 | 学生 | 老师 |
| --- | --- | --- |
| 查看作业 | 自己年级 | 自己发布 |
| 发布、修改、删除作业 | 禁止 | 仅自己发布，且目标年级在管理范围 |
| 提交作业 | 自己年级，仅本人提交 | 禁止 |
| 查看提交 | 仅本人 | 仅自己发布作业的提交 |
| 评分、打回 | 禁止 | 仅自己发布作业的提交 |
| 查看学生名单 | 禁止 | 自己管理年级 |
| 上传、修改、删除试卷 | 禁止 | 上传者本人 |
| 查看、收藏、下载试卷 | 自己年级 | 管理年级及本人历史上传 |
| 发布、修改、删除公告 | 禁止 | 仅自己发布，且目标年级在管理范围 |

前端隐藏按钮只能改善体验，所有敏感操作均由后端再次校验。
