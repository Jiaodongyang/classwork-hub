# 数据库设计

## 1. 总体约定

- 数据库：SQLite。
- ORM：SQLAlchemy 2.x。
- 主键：8 张业务表统一使用自增整数 `id`。
- 时间：使用带时区信息的 UTC 时间；前端按本地时区显示。
- JSON 字段：用于保存附件元数据、图片元数据和标签，不额外拆表。
- 外键：SQLite 连接建立后执行 `PRAGMA foreign_keys=ON`。
- 删除策略：允许删除班级后级联清理其成员、作业和公告；用户、老师等审计链上的主体默认限制删除。
- 敏感信息：数据库中不保存明文密码，只保存带随机盐的 `scrypt` 哈希。

本阶段固定为以下 8 张业务表：

1. `users`
2. `classes`
3. `class_members`
4. `assignments`
5. `submissions`
6. `papers`
7. `favorites`
8. `announcements`

## 2. `users` 用户表

| 字段 | 类型 | 可空 | 默认值 | 约束/说明 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 自增 | 主键 |
| `phone` | VARCHAR(20) | 否 | - | 唯一、索引；格式为 11 位中国大陆手机号 |
| `password_hash` | VARCHAR(255) | 否 | - | `scrypt` 密码哈希，不保存明文 |
| `name` | VARCHAR(50) | 否 | - | 姓名或显示名 |
| `role` | VARCHAR(20) | 否 | - | 只能是 `teacher` 或 `student` |
| `is_active` | BOOLEAN | 否 | `true` | 账号是否可登录 |
| `created_at` | DATETIME | 否 | 当前时间 | 创建时间 |
| `updated_at` | DATETIME | 否 | 当前时间 | 更新时间 |

索引与约束：

- 主键：`id`
- 唯一索引：`phone`
- 普通索引：`role`
- 检查约束：`role IN ('teacher', 'student')`

## 3. `classes` 班级表

| 字段 | 类型 | 可空 | 默认值 | 约束/说明 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 自增 | 主键 |
| `name` | VARCHAR(80) | 否 | - | 班级名称 |
| `subject` | VARCHAR(40) | 否 | - | 学科 |
| `grade` | VARCHAR(40) | 否 | - | 年级 |
| `invite_code` | VARCHAR(6) | 否 | - | 唯一、固定 6 位邀请码 |
| `teacher_id` | INTEGER | 否 | - | 外键到 `users.id` |
| `created_at` | DATETIME | 否 | 当前时间 | 创建时间 |
| `updated_at` | DATETIME | 否 | 当前时间 | 更新时间 |

索引与约束：

- 唯一索引：`invite_code`
- 普通索引：`teacher_id`、`subject`、`grade`
- 外键：`teacher_id -> users.id`
- 删除老师：`RESTRICT`
- 检查约束：`length(invite_code) = 6`

## 4. `class_members` 班级成员表

| 字段 | 类型 | 可空 | 默认值 | 约束/说明 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 自增 | 主键 |
| `class_id` | INTEGER | 否 | - | 外键到 `classes.id` |
| `user_id` | INTEGER | 否 | - | 外键到 `users.id` |
| `joined_at` | DATETIME | 否 | 当前时间 | 加入时间 |

索引与约束：

- 唯一约束：`(class_id, user_id)`
- 普通索引：`class_id`、`user_id`
- 联合索引：`(user_id, class_id)`
- 外键：`class_id -> classes.id`
- 外键：`user_id -> users.id`
- 删除班级或用户：`CASCADE`

## 5. `assignments` 作业表

| 字段 | 类型 | 可空 | 默认值 | 约束/说明 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 自增 | 主键 |
| `class_id` | INTEGER | 否 | - | 所属班级 |
| `teacher_id` | INTEGER | 否 | - | 发布老师 |
| `title` | VARCHAR(120) | 否 | - | 作业标题 |
| `content` | TEXT | 否 | 空字符串 | 作业要求 |
| `attachment_meta` | JSON | 否 | `[]` | 文件名、路径、大小、MIME 等元数据 |
| `due_at` | DATETIME | 否 | - | 截止时间 |
| `created_at` | DATETIME | 否 | 当前时间 | 创建时间 |
| `updated_at` | DATETIME | 否 | 当前时间 | 更新时间 |

索引与约束：

- 普通索引：`class_id`、`teacher_id`、`due_at`
- 联合索引：`(class_id, due_at)`
- 外键：`class_id -> classes.id`
- 外键：`teacher_id -> users.id`
- 删除班级：`CASCADE`
- 删除老师：`RESTRICT`

## 6. `submissions` 提交表

| 字段 | 类型 | 可空 | 默认值 | 约束/说明 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 自增 | 主键 |
| `assignment_id` | INTEGER | 否 | - | 所属作业 |
| `student_id` | INTEGER | 否 | - | 提交学生 |
| `content` | TEXT | 否 | 空字符串 | 文字内容 |
| `image_meta` | JSON | 否 | `[]` | 最多 9 张图片的元数据 |
| `status` | VARCHAR(20) | 否 | `submitted` | `submitted`、`graded`、`returned` |
| `score` | INTEGER | 是 | `NULL` | 百分制，0 到 100 |
| `feedback` | TEXT | 是 | `NULL` | 老师评语 |
| `return_reason` | TEXT | 是 | `NULL` | 打回原因 |
| `submitted_at` | DATETIME | 否 | 当前时间 | 首次提交时间 |
| `graded_at` | DATETIME | 是 | `NULL` | 批改时间 |
| `updated_at` | DATETIME | 否 | 当前时间 | 更新时间 |

索引与约束：

- 唯一约束：`(assignment_id, student_id)`
- 普通索引：`assignment_id`、`student_id`、`status`
- 联合索引：`(student_id, status)`
- 外键：`assignment_id -> assignments.id`
- 外键：`student_id -> users.id`
- 删除作业：`CASCADE`
- 删除学生：`RESTRICT`
- 检查约束：状态只能取 `submitted`、`graded`、`returned`
- 检查约束：`score IS NULL OR score BETWEEN 0 AND 100`

业务状态中的“未提交”和“已逾期”由作业截止时间与学生是否已提交计算，不额外写入提交记录。重交时更新原记录，并保留 `updated_at` 和状态变化。

## 7. `papers` 试卷表

| 字段 | 类型 | 可空 | 默认值 | 约束/说明 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 自增 | 主键 |
| `uploader_id` | INTEGER | 否 | - | 上传老师 |
| `title` | VARCHAR(160) | 否 | - | 试卷标题 |
| `subject` | VARCHAR(40) | 否 | - | 学科 |
| `grade` | VARCHAR(40) | 否 | - | 年级 |
| `tags` | JSON | 否 | `[]` | 标签字符串数组 |
| `file_name` | VARCHAR(255) | 否 | - | 原始文件名 |
| `storage_path` | VARCHAR(500) | 否 | - | 服务器本地相对路径，唯一 |
| `mime_type` | VARCHAR(100) | 否 | - | MIME 类型 |
| `file_size` | BIGINT | 否 | - | 字节数，最大 20971520 |
| `created_at` | DATETIME | 否 | 当前时间 | 上传时间 |

索引与约束：

- 唯一约束：`storage_path`
- 普通索引：`uploader_id`、`title`、`subject`、`grade`
- 联合索引：`(subject, grade)`
- 外键：`uploader_id -> users.id`
- 删除老师：`RESTRICT`
- 检查约束：`file_size > 0 AND file_size <= 20971520`

## 8. `favorites` 收藏表

| 字段 | 类型 | 可空 | 默认值 | 约束/说明 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 自增 | 主键 |
| `user_id` | INTEGER | 否 | - | 收藏用户 |
| `paper_id` | INTEGER | 否 | - | 被收藏试卷 |
| `created_at` | DATETIME | 否 | 当前时间 | 收藏时间 |

索引与约束：

- 唯一约束：`(user_id, paper_id)`
- 普通索引：`user_id`、`paper_id`
- 联合索引：`(user_id, created_at)`
- 外键：`user_id -> users.id`
- 外键：`paper_id -> papers.id`
- 删除用户或试卷：`CASCADE`

## 9. `announcements` 公告表

| 字段 | 类型 | 可空 | 默认值 | 约束/说明 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 自增 | 主键 |
| `class_id` | INTEGER | 否 | - | 所属班级 |
| `teacher_id` | INTEGER | 否 | - | 发布老师 |
| `title` | VARCHAR(120) | 否 | - | 公告标题 |
| `content` | TEXT | 否 | - | 公告正文 |
| `created_at` | DATETIME | 否 | 当前时间 | 发布时间 |
| `updated_at` | DATETIME | 否 | 当前时间 | 更新时间 |

索引与约束：

- 普通索引：`class_id`、`teacher_id`
- 联合索引：`(class_id, created_at)`
- 外键：`class_id -> classes.id`
- 外键：`teacher_id -> users.id`
- 删除班级：`CASCADE`
- 删除老师：`RESTRICT`

## 10. 权限边界

表约束只保证数据完整性，不能代替接口权限。后续每个涉及班级、作业、提交、试卷和公告的接口都必须同时检查：

1. 当前用户已登录且账号有效。
2. 当前用户角色满足操作要求。
3. 当前用户属于目标班级，或为该班任课老师。
4. 学生只能读取自己的提交；老师只能批改自己任课班级的数据。

前端隐藏按钮只能改善界面体验，不能作为安全控制。
