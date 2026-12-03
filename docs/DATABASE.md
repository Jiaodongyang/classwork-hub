# 数据库设计

## 1. 总体约定

- 数据库：SQLite。
- ORM：SQLAlchemy 2.x。
- 业务表固定为 8 张。
- 主键：统一使用自增整数 `id`。
- 时间：应用写入带时区的 UTC 时间，响应按 UTC 返回；前端按本地时区显示。
- JSON 字段：保存年级数组、附件元数据、图片元数据和标签，不额外拆表。
- 外键：SQLite 连接建立后执行 `PRAGMA foreign_keys=ON`。
- 敏感信息：不保存明文密码，只保存带随机盐的 `scrypt` 哈希。

产品采用“年级直达”：学生只能选择一个年级，老师管理 1–3 个年级，老师直接按年级发布内容。`classes` 和 `class_members` 保留为内部兼容结构，其中 `classes` 为现有作业和公告提供稳定的 `class_id` 存储锚点，不再对用户展示建班、邀请码和入班主流程。

8 张业务表：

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
| `phone` | VARCHAR(20) | 否 | - | 唯一、索引；11 位中国大陆手机号 |
| `password_hash` | VARCHAR(255) | 否 | - | `scrypt` 密码哈希 |
| `name` | VARCHAR(50) | 否 | - | 姓名或显示名 |
| `role` | VARCHAR(20) | 否 | - | `teacher` 或 `student` |
| `grades` | JSON | 否 | `[]` | 年级数组；学生恰好 1 个，老师 1–3 个 |
| `is_active` | BOOLEAN | 否 | `true` | 账号是否可登录 |
| `created_at` | DATETIME | 否 | 当前时间 | 创建时间 |
| `updated_at` | DATETIME | 否 | 当前时间 | 更新时间 |

索引与约束：

- 主键：`id`
- 唯一索引：`phone`
- 普通索引：`role`
- 检查约束：`role IN ('teacher', 'student')`

年级值只允许 `高一`、`高二`、`高三`。学生单年级和老师多年级范围由注册、资料修改和发布接口共同校验。

## 3. `classes` 内部年级空间表

该表保留为 8 表模型兼容结构。年级直达发布作业或公告时，系统为老师复用一个隐藏的“年级作业空间”，其 `id` 写入作业或公告的 `class_id`。H5 不展示班级创建、邀请码或入班入口。

| 字段 | 类型 | 可空 | 默认值 | 约束/说明 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 自增 | 主键 |
| `name` | VARCHAR(80) | 否 | - | 内部名称，年级空间固定为“年级作业空间” |
| `subject` | VARCHAR(40) | 否 | - | 内部年级空间使用 `__grade_direct__` |
| `grade` | VARCHAR(40) | 否 | - | 内部空间可记录“高一/高二/高三” |
| `invite_code` | VARCHAR(6) | 否 | - | 唯一、固定 6 位；仅内部兼容，不展示给用户 |
| `teacher_id` | INTEGER | 否 | - | 外键到 `users.id` |
| `created_at` | DATETIME | 否 | 当前时间 | 创建时间 |
| `updated_at` | DATETIME | 否 | 当前时间 | 更新时间 |

索引与约束：

- 唯一索引：`invite_code`
- 普通索引：`teacher_id`、`subject`、`grade`
- 外键：`teacher_id -> users.id`，删除老师时 `RESTRICT`
- 检查约束：`length(invite_code) = 6`

## 4. `class_members` 内部兼容成员表

保留用于早期数据模型和兼容查询，不参与当前年级直达主流程。当前学生按 `users.grades` 与作业 `target_grades` 的交集获得可见范围，不依赖该表加入年级。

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
| `class_id` | INTEGER | 否 | - | 内部年级空间锚点 |
| `target_grades` | JSON | 否 | `[]` | 目标年级数组，元素为高一/高二/高三 |
| `teacher_id` | INTEGER | 否 | - | 发布老师 |
| `title` | VARCHAR(120) | 否 | - | 作业标题 |
| `content` | TEXT | 否 | 空字符串 | 作业要求 |
| `attachment_meta` | JSON | 否 | `[]` | 文件名、存储路径、大小、MIME 等元数据 |
| `due_at` | DATETIME | 否 | - | 截止时间 |
| `created_at` | DATETIME | 否 | 当前时间 | 创建时间 |
| `updated_at` | DATETIME | 否 | 当前时间 | 更新时间 |

索引与约束：

- 普通索引：`class_id`、`teacher_id`、`due_at`
- 联合索引：`(class_id, due_at)`
- 外键：`class_id -> classes.id`，删除时 `CASCADE`
- 外键：`teacher_id -> users.id`，删除时 `RESTRICT`

可见性规则：

- 学生：`users.grades` 与 `assignments.target_grades` 有交集。
- 老师：`assignments.teacher_id` 等于当前老师，且目标年级全部在管理范围内。
- 其他老师不能查看或管理该作业的提交和统计。

## 6. `submissions` 提交表

| 字段 | 类型 | 可空 | 默认值 | 约束/说明 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 自增 | 主键 |
| `assignment_id` | INTEGER | 否 | - | 所属作业 |
| `student_id` | INTEGER | 否 | - | 提交学生 |
| `content` | TEXT | 否 | 空字符串 | 文字内容 |
| `image_meta` | JSON | 否 | `[]` | 最多 9 张图片的元数据 |
| `status` | VARCHAR(20) | 否 | `submitted` | `submitted`、`graded`、`returned` |
| `score` | INTEGER | 是 | `NULL` | 百分制，0–100 |
| `feedback` | TEXT | 是 | `NULL` | 老师评语 |
| `return_reason` | TEXT | 是 | `NULL` | 打回原因 |
| `submitted_at` | DATETIME | 否 | 当前时间 | 首次或最近一次重交时间 |
| `graded_at` | DATETIME | 是 | `NULL` | 批改时间 |
| `updated_at` | DATETIME | 否 | 当前时间 | 更新时间 |

索引与约束：

- 唯一约束：`(assignment_id, student_id)`
- 普通索引：`assignment_id`、`student_id`、`status`
- 联合索引：`(student_id, status)`
- 外键：`assignment_id -> assignments.id`，删除时 `CASCADE`
- 外键：`student_id -> users.id`，删除时 `RESTRICT`
- 检查约束：状态只能为 `submitted`、`graded`、`returned`
- 检查约束：`score IS NULL OR score BETWEEN 0 AND 100`

“未提交”和“已逾期”由作业截止时间与学生是否已提交计算，不额外写入提交记录。重交更新原记录，并保留明确的更新时间。

## 7. `papers` 试卷表

| 字段 | 类型 | 可空 | 默认值 | 约束/说明 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 自增 | 主键 |
| `uploader_id` | INTEGER | 否 | - | 上传老师 |
| `title` | VARCHAR(160) | 否 | - | 试卷标题 |
| `subject` | VARCHAR(40) | 否 | - | 学科 |
| `grade` | VARCHAR(40) | 否 | - | 单个年级 |
| `tags` | JSON | 否 | `[]` | 标签字符串数组，最多 20 个 |
| `file_name` | VARCHAR(255) | 否 | - | 原始文件名 |
| `storage_path` | VARCHAR(500) | 否 | - | 服务器本地相对路径，唯一 |
| `mime_type` | VARCHAR(100) | 否 | - | MIME 类型 |
| `file_size` | BIGINT | 否 | - | 字节数，最大 20971520 |
| `created_at` | DATETIME | 否 | 当前时间 | 上传时间 |

索引与约束：

- 唯一约束：`storage_path`
- 普通索引：`uploader_id`、`title`、`subject`、`grade`
- 联合索引：`(subject, grade)`
- 外键：`uploader_id -> users.id`，删除时 `RESTRICT`
- 检查约束：`file_size > 0 AND file_size <= 20971520`

学生只能查看自己年级的试卷。老师可以查看管理年级内的试卷和自己历史上传的试卷，但只有原上传老师可以修改或删除。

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
- 外键：`user_id -> users.id`，删除时 `CASCADE`
- 外键：`paper_id -> papers.id`，删除时 `CASCADE`

## 9. `announcements` 公告表

| 字段 | 类型 | 可空 | 默认值 | 约束/说明 |
| --- | --- | --- | --- | --- |
| `id` | INTEGER | 否 | 自增 | 主键 |
| `class_id` | INTEGER | 否 | - | 内部年级空间锚点 |
| `target_grades` | JSON | 否 | `[]` | 目标年级数组 |
| `teacher_id` | INTEGER | 否 | - | 发布老师 |
| `title` | VARCHAR(120) | 否 | - | 公告标题 |
| `content` | TEXT | 否 | - | 公告正文 |
| `created_at` | DATETIME | 否 | 当前时间 | 发布时间 |
| `updated_at` | DATETIME | 否 | 当前时间 | 更新时间 |

索引与约束：

- 普通索引：`class_id`、`teacher_id`
- 联合索引：`(class_id, created_at)`
- 外键：`class_id -> classes.id`，删除时 `CASCADE`
- 外键：`teacher_id -> users.id`，删除时 `RESTRICT`

学生只看到 `target_grades` 与本人年级有交集的公告；老师只看到自己发布的公告，并可修改或删除本人发布的公告。

## 10. 权限边界

表约束只保证数据完整性，不能代替接口权限。每个涉及作业、提交、试卷和公告的接口必须检查：

1. 当前用户已登录且账号有效。
2. 当前用户角色满足操作要求。
3. 学生是否属于内容目标年级。
4. 老师是否管理发布目标年级。
5. 当前老师是否为作业或公告发布者。
6. 当前老师是否为试卷原上传者。
7. 学生是否只能读取自己的提交。

前端隐藏按钮只能改善界面体验，不能作为安全控制。
