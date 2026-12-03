# API 说明（阶段 1）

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

## 错误格式

FastAPI 业务错误统一返回：

```json
{
  "detail": "中文错误说明"
}
```

字段校验失败返回 `422`，前端会提取第一条校验说明并显示中文提示。

## 阶段 1 未提供的接口

以下功能尚未实现，不能视为已完成：

- 创建或加入班级
- 发布、提交、批改或打回作业
- 上传、搜索、收藏或下载试卷
- 发布公告
- 统计和站内提醒
