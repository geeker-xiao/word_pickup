# 任务调度系统 - README

## 项目简介

这是一个基于 Python 3.12 + Flask + APScheduler + MySQL + SQLAlchemy 的任务调度系统脚手架项目。
支持通过 Web 界面配置和管理定时任务，使用 Python 的 importlib 机制动态执行指定路径下的 Python 程序。

## 技术栈

### 后端 (backend/)
- **Python 3.12**
- **Flask**: Web 框架
- **APScheduler**: 任务调度库
- **SQLAlchemy**: ORM 框架
- **PyMySQL**: MySQL 数据库驱动
- **Flask-CORS**: 跨域支持
- **PyPDF2**: PDF 处理库

### 前端 (frontend/)
- **Vue 3**: 前端框架
- **Element Plus**: UI 组件库
- **Axios**: HTTP 请求库
- **Vite**: 构建工具

## 项目结构

```
/workspace
├── backend/                    # 后端项目
│   ├── app.py                  # Flask 主应用
│   ├── requirements.txt        # Python 依赖
│   └── module_task/            # 示例任务模块
│       ├── __init__.py
│       └── llm_rag/
│           ├── __init__.py
│           └── fetch_pdf.py    # 示例任务函数
│
└── frontend/                   # 前端项目
    ├── src/
    │   ├── App.vue             # 主页面组件
    │   ├── main.js             # 入口文件
    │   ├── api/                # API 接口
    │   │   └── task.js
    │   └── utils/              # 工具函数
    │       └── request.js
    ├── package.json
    └── vite.config.js
```

## 快速开始

### 1. 数据库准备

创建 MySQL 数据库：

```sql
CREATE DATABASE task_scheduler CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 2. 后端配置

编辑 `backend/app.py` 中的数据库配置：

```python
DB_HOST = 'localhost'
DB_PORT = 3306
DB_USER = 'root'
DB_PASSWORD = 'your_password'
DB_NAME = 'task_scheduler'
```

或者使用环境变量：
```bash
export DB_HOST=localhost
export DB_PORT=3306
export DB_USER=root
export DB_PASSWORD=your_password
export DB_NAME=task_scheduler
```

### 3. 启动后端

```bash
cd /workspace/backend
pip install -r requirements.txt
python app.py
```

后端服务将在 http://localhost:5000 启动

### 4. 启动前端

```bash
cd /workspace/frontend
npm install
npm run dev
```

前端服务将在 http://localhost:5173 启动

## 功能特性

### 1. 任务管理
- **创建任务**: 通过 Web 界面配置任务
- **编辑任务**: 修改已有任务配置
- **删除任务**: 移除不需要的任务
- **立即执行**: 手动触发任务执行

### 2. 调度方式
支持三种调度方式（至少选择一种）：
- **Cron 表达式**: 如 `*/5 * * * *` (每 5 分钟)
- **间隔执行**: 指定秒数间隔
- **一次性执行**: 指定具体时间执行一次

### 3. 任务配置
- **任务名称**: 自定义任务标识
- **模块路径**: Python 模块路径，格式为 `包名。文件名。方法名`
  - 例如：`module_task.llm_rag.fetch_pdf`
- **任务参数**: JSON 格式的参数，将作为关键字参数传递给任务方法
- **激活状态**: 控制任务是否启用

### 4. 日志记录
- 自动记录每次任务执行的开始时间、结束时间
- 记录执行状态：success/failed/running
- 记录执行结果和错误信息
- 支持分页查看日志

## 任务模块开发指南

### 模块路径格式

任务模块路径遵循 Python 导入规范：
```
包名。子包。模块名。方法名
```

例如：`module_task.llm_rag.fetch_pdf`
- `module_task`: 包名
- `llm_rag`: 模块名（文件）
- `fetch_pdf`: 方法名

### 任务函数规范

任务函数应该：
1. 接受关键字参数（**kwargs）以接收前端传递的参数
2. 返回可序列化的结果（字典、字符串等）
3. 抛出异常以表示执行失败

示例：

```python
def my_task(param1: str = "default", param2: int = 0, **kwargs):
    """
    我的任务函数
    
    参数:
        param1: 字符串参数
        param2: 整数参数
        **kwargs: 其他参数
    """
    # 业务逻辑
    result = {
        'status': 'success',
        'data': {'param1': param1, 'param2': param2}
    }
    return result
```

### 添加新任务模块

1. 在 `backend/module_task/` 目录下创建新的包或模块
2. 确保每个目录都有 `__init__.py` 文件
3. 编写任务函数
4. 重启后端服务使新模块生效

## API 接口

### 任务管理

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | /api/tasks | 获取任务列表 |
| POST | /api/tasks | 创建任务 |
| PUT | /api/tasks/{id} | 更新任务 |
| DELETE | /api/tasks/{id} | 删除任务 |
| POST | /api/tasks/{id}/run | 立即执行任务 |

### 日志管理

| 方法 | 路径 | 描述 |
|------|------|------|
| GET | /api/logs | 获取所有日志 |
| GET | /api/tasks/{id}/logs | 获取指定任务的日志 |

## Cron 表达式格式

格式：`分 时 日 月 周`

示例：
- `*/5 * * * *`: 每 5 分钟执行
- `0 */2 * * *`: 每 2 小时执行
- `0 9 * * 1-5`: 工作日每天 9 点执行
- `0 0 1 * *`: 每月 1 号零点执行

## 注意事项

1. **模块路径**: 确保模块路径正确，且模块在 Python 的搜索路径中
2. **参数格式**: 任务参数必须是有效的 JSON 格式
3. **异常处理**: 任务函数中的异常会被捕获并记录到日志
4. **并发执行**: APScheduler 支持并发执行多个任务
5. **数据库连接**: 确保 MySQL 服务正常运行且有足够的连接数

## 许可证

MIT License
