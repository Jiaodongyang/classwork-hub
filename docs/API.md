# API 说明（阶段 1–2）

后端默认地址：`http://127.0.0.1:8000`

接口统一前缀：`/api`

除注册、登录和健康检查外，请求需要携带：

```http
Authorization: Bearer <access_token>
```

## 健康检查

```http
GET /api/health
```

成功响应：

```json
{
  "status": "ok",
  "service": "classwork-hub"
}
```

## 注册

```http
POST /api/auth/register
Content-Type: application/json
```

请求：

```json
{
  "phone": "13900000002",
  "password": "Student123",
  "name": "李同学",
  "role": "student"
}
```

规则：

- 手机号为 11 位中国大陆手机号。
- 密码为 8 到 72 位，必须同时包含字母和数字。
- `role` 只能是 `teacher` 或 `student`。
- 同一手机号不能重复注册。

成功状态码：`201`

## 登录

```http
POST /api/auth/login
Content-Type: application/json
```

请求：

```json
{
  "phone": "13900000002",
  "password": "Student123"
}
```

登录成功状态码：`200`。

注册和登录成功响应结构相同：

```json
{
  "access_token": "<signed-token>",
  "token_type": "bearer",
  "expires_in": 43200,
  "user": {
    "id": 2,
    "phone": "13900000002",
    "name": "李同学",
    "role": "student",
    "created_at": "2026-12-03T12:00:00Z"
  }
}
```

## 当前用户

```http
GET /api/auth/me
Authorization: Bearer <access_token>
```

用于页面刷新后恢复身份。令牌缺失、过期、签名错误或用户停用时返回 `401`。

## 班级接口

所有班级接口都要求老师或学生登录。服务端同时校验角色和班级归属，不能只依赖前端隐藏按钮。

### 创建班级

```http
POST /api/classes
Authorization: Bearer <access_token>
Content-Type: application/json
```

仅老师可调用。请求：

```json
{
  "name": "初二数学 A 班",
  "subject": "数学",
  "grade": "八年级"
}
```

成功状态码：`201`。系统自动生成唯一 6 位邀请码：

```json
{
  "id": 1,
  "name": "初二数学 A 班",
  "subject": "数学",
  "grade": "八年级",
  "invite_code": "A7K9M2",
  "teacher_id": 1,
  "teacher_name": "王老师",
  "member_count": 0,
  "created_at": "2026-12-03T12:00:00Z",
  "joined_at": null
}
```

邀请码字符集为 `23456789ABCDEFGHJKLMNPQRSTUVWXYZ`，排除了容易混淆的 `0/O/1/I`。生成冲突时服务端会自动重试，最多 20 次。

### 班级列表

```http
GET /api/classes
Authorization: Bearer <access_token>
```

- 老师只能看到自己创建的班级。
- 学生只能看到自己已经加入的班级，并按加入时间倒序返回。
- 学生结果中的 `joined_at` 为加入时间；老师结果中该字段为 `null`。

成功状态码：`200`，响应为班级对象数组。

### 学生加入班级

```http
POST /api/classes/join
Authorization: Bearer <access_token>
Content-Type: application/json
```

仅学生可调用。请求：

```json
{
  "invite_code": "A7K9M2"
}
```

服务端会去除首尾空格并转换为大写。

- 成功状态码：`201`，返回加入后的班级对象，`joined_at` 不为空。
- 邀请码不存在：`404`，提示“邀请码无效，请向老师确认”。
- 已经加入该班：`409`，提示“你已经加入这个班级”。
- 老师调用：`403`，提示“仅学生可以执行此操作”。

### 班级详情

```http
GET /api/classes/{class_id}
Authorization: Bearer <access_token>
```

任课老师或本班学生可查看。非本班学生返回 `403`，班级不存在返回 `404`。

### 班级成员

```http
GET /api/classes/{class_id}/members
Authorization: Bearer <access_token>
```

仅任课老师可查看。成功状态码：`200`：

```json
[
  {
    "user_id": 2,
    "name": "李同学",
    "phone": "13900000002",
    "joined_at": "2026-12-03T13:00:00Z"
  }
]
```

非本班老师或其他角色访问返回 `403`。

## 错误格式

FastAPI 业务错误统一返回：

```json
{
  "detail": "中文错误说明"
}
```

字段校验失败返回 `422`，前端会提取第一条校验说明并显示中文提示。

## 尚未提供的接口

以下功能尚未实现，不能视为已完成：

- 发布、提交、批改或打回作业
- 上传、搜索、收藏或下载试卷
- 发布公告
- 统计和站内提醒
