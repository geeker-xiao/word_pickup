import os
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, JSON
from sqlalchemy.orm import sessionmaker, declarative_base
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.date import DateTrigger
import importlib
import logging
import traceback
import json
from concurrent.futures import ThreadPoolExecutor
import threading

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Flask 应用初始化
app = Flask(__name__)
CORS(app)  # 启用跨域支持，方便前端调用

# 数据库配置 - 请根据实际情况修改
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = int(os.getenv('DB_PORT', 3306))
DB_USER = os.getenv('DB_USER', 'root')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'password')
DB_NAME = os.getenv('DB_NAME', 'task_scheduler')

DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"

# SQLAlchemy 初始化
engine = create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

# APScheduler 初始化
scheduler = BackgroundScheduler()

# 创建独立的线程池用于执行任务，确保不影响主进程
# max_workers 设置为 CPU 核心数 * 5，可根据实际情况调整
executor = ThreadPoolExecutor(max_workers=10, thread_name_prefix='task_executor')


# ==================== 数据模型 ====================

class ScheduledTask(Base):
    """任务调度表"""
    __tablename__ = 'scheduled_tasks'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    task_name = Column(String(255), nullable=False, comment='任务名称')
    module_path = Column(String(500), nullable=False, comment='模块路径，如：module_task.llm_rag.fetch_pdf')
    app_param = Column(Text, comment='任务参数，JSON格式')
    cron_expression = Column(String(100), comment='Cron表达式')
    interval_seconds = Column(Integer, comment='间隔秒数')
    run_once_at = Column(DateTime, comment='一次性执行时间')
    is_active = Column(Integer, default=1, comment='是否激活：1-是，0-否')
    created_at = Column(DateTime, default=datetime.now, comment='创建时间')
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')


class TaskExecutionLog(Base):
    """任务执行日志表"""
    __tablename__ = 'task_execution_logs'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(Integer, nullable=False, comment='任务ID')
    task_name = Column(String(255), nullable=False, comment='任务名称')
    status = Column(String(50), nullable=False, comment='执行状态：success/failed/running')
    start_time = Column(DateTime, comment='开始时间')
    end_time = Column(DateTime, comment='结束时间')
    result = Column(Text, comment='执行结果')
    error_message = Column(Text, comment='错误信息')
    created_at = Column(DateTime, default=datetime.now, comment='创建时间')


# 创建数据库表
def init_db():
    Base.metadata.create_all(bind=engine)


# ==================== 工具函数 ====================

def get_db_session():
    """获取数据库会话"""
    return SessionLocal()


def parse_module_path(module_path: str):
    """
    解析模块路径
    例如：module_task.llm_rag.fetch_pdf
    返回：(module_name, attribute_path)
    其中 module_name = "module_task.llm_rag", attribute_path = ["fetch_pdf"]
    """
    parts = module_path.split('.')
    if len(parts) < 2:
        raise ValueError(f"无效的模块路径格式: {module_path}")
    
    # 最后一个部分是方法名，前面的是模块路径
    method_name = parts[-1]
    module_name = '.'.join(parts[:-1])
    
    return module_name, method_name


def execute_task_method(module_path: str, params: dict = None):
    """
    使用 importlib 动态导入并执行任务方法
    """
    try:
        module_name, method_name = parse_module_path(module_path)
        
        # 动态导入模块
        module = importlib.import_module(module_name)
        
        # 获取方法
        method = getattr(module, method_name)
        
        if not callable(method):
            raise TypeError(f"{module_path} 不是可调用的方法")
        
        # 执行方法
        if params:
            result = method(**params)
        else:
            result = method()
        
        return {
            'success': True,
            'result': str(result) if result else '执行成功',
            'error': None
        }
    
    except Exception as e:
        logger.error(f"执行任务失败: {module_path}, 错误: {str(e)}")
        return {
            'success': False,
            'result': None,
            'error': f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"
        }


def run_scheduled_task(task_id: int, task_name: str, module_path: str, app_param: str):
    """
    执行调度任务的包装函数
    """
    db = get_db_session()
    start_time = datetime.now()
    
    try:
        # 创建运行中的日志记录
        log_entry = TaskExecutionLog(
            task_id=task_id,
            task_name=task_name,
            status='running',
            start_time=start_time
        )
        db.add(log_entry)
        db.commit()
        
        # 解析参数
        params = None
        if app_param:
            try:
                params = json.loads(app_param)
            except json.JSONDecodeError:
                params = {'raw_param': app_param}
        
        # 执行任务
        result = execute_task_method(module_path, params)
        
        end_time = datetime.now()
        
        # 更新日志
        log_entry.status = 'success' if result['success'] else 'failed'
        log_entry.end_time = end_time
        log_entry.result = result['result']
        log_entry.error_message = result['error']
        
        db.commit()
        logger.info(f"任务执行完成: {task_name}, 状态: {log_entry.status}")
        
    except Exception as e:
        end_time = datetime.now()
        log_entry.status = 'failed'
        log_entry.end_time = end_time
        log_entry.error_message = f"{type(e).__name__}: {str(e)}\n{traceback.format_exc()}"
        db.commit()
        logger.error(f"任务执行异常: {task_name}, 错误: {str(e)}")
    
    finally:
        db.close()


def run_task_in_background(task_id: int, task_name: str, module_path: str, app_param: str):
    """
    在后台线程池中执行任务，确保不影响主进程
    """
    logger.info(f"提交任务到后台线程池：{task_name} (ID: {task_id})")
    # 使用线程池异步执行任务
    future = executor.submit(run_scheduled_task, task_id, task_name, module_path, app_param)
    return future

# ==================== API 接口 ====================

@app.route('/api/tasks', methods=['GET'])
def get_tasks():
    """获取所有任务列表（支持分页）"""
    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 20))
    
    db = get_db_session()
    try:
        query = db.query(ScheduledTask).order_by(ScheduledTask.created_at.desc())
        
        total = query.count()
        tasks = query.offset((page - 1) * page_size).limit(page_size).all()
        
        task_list = []
        for task in tasks:
            task_list.append({
                'id': task.id,
                'task_name': task.task_name,
                'module_path': task.module_path,
                'app_param': task.app_param,
                'cron_expression': task.cron_expression,
                'interval_seconds': task.interval_seconds,
                'run_once_at': task.run_once_at.isoformat() if task.run_once_at else None,
                'is_active': task.is_active,
                'created_at': task.created_at.isoformat() if task.created_at else None,
                'updated_at': task.updated_at.isoformat() if task.updated_at else None
            })
        
        return jsonify({
            'code': 200,
            'data': {
                'list': task_list,
                'total': total,
                'page': page,
                'page_size': page_size
            },
            'message': 'success'
        })
    finally:
        db.close()


@app.route('/api/tasks', methods=['POST'])
def create_task():
    """创建新任务"""
    data = request.get_json()
    
    if not data or not data.get('task_name') or not data.get('module_path'):
        return jsonify({'code': 400, 'message': '任务名称和模块路径不能为空'}), 400
    
    db = get_db_session()
    try:
        # 验证至少有一种调度方式
        if not any([
            data.get('cron_expression'),
            data.get('interval_seconds'),
            data.get('run_once_at')
        ]):
            return jsonify({'code': 400, 'message': '必须指定一种调度方式（Cron、Interval 或 RunOnce）'}), 400
        
        task = ScheduledTask(
            task_name=data['task_name'],
            module_path=data['module_path'],
            app_param=data.get('app_param'),
            cron_expression=data.get('cron_expression'),
            interval_seconds=data.get('interval_seconds'),
            run_once_at=datetime.fromisoformat(data['run_once_at']) if data.get('run_once_at') else None,
            is_active=data.get('is_active', 1)
        )
        
        db.add(task)
        db.commit()
        db.refresh(task)
        
        # 如果任务激活，添加到调度器
        if task.is_active:
            add_task_to_scheduler(task)
        
        return jsonify({
            'code': 200,
            'data': {'id': task.id},
            'message': '任务创建成功'
        })
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'创建任务失败: {str(e)}'}), 500
    finally:
        db.close()


@app.route('/api/tasks/<int:task_id>', methods=['PUT'])
def update_task(task_id):
    """更新任务"""
    data = request.get_json()
    
    db = get_db_session()
    try:
        task = db.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
        if not task:
            return jsonify({'code': 404, 'message': '任务不存在'}), 404
        
        # 更新字段
        if 'task_name' in data:
            task.task_name = data['task_name']
        if 'module_path' in data:
            task.module_path = data['module_path']
        if 'app_param' in data:
            task.app_param = data['app_param']
        if 'cron_expression' in data:
            task.cron_expression = data['cron_expression']
        if 'interval_seconds' in data:
            task.interval_seconds = data['interval_seconds']
        if 'run_once_at' in data:
            task.run_once_at = datetime.fromisoformat(data['run_once_at']) if data['run_once_at'] else None
        if 'is_active' in data:
            old_active = task.is_active
            task.is_active = data['is_active']
            
            # 如果状态改变，需要重新配置调度器
            if old_active != task.is_active:
                remove_task_from_scheduler(task_id)
                if task.is_active:
                    add_task_to_scheduler(task)
        
        task.updated_at = datetime.now()
        db.commit()
        
        return jsonify({'code': 200, 'message': '任务更新成功'})
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'更新任务失败: {str(e)}'}), 500
    finally:
        db.close()


@app.route('/api/tasks/<int:task_id>', methods=['DELETE'])
def delete_task(task_id):
    """删除任务"""
    db = get_db_session()
    try:
        task = db.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
        if not task:
            return jsonify({'code': 404, 'message': '任务不存在'}), 404
        
        # 从调度器中移除
        remove_task_from_scheduler(task_id)
        
        # 删除任务
        db.delete(task)
        db.commit()
        
        return jsonify({'code': 200, 'message': '任务删除成功'})
    except Exception as e:
        db.rollback()
        return jsonify({'code': 500, 'message': f'删除任务失败: {str(e)}'}), 500
    finally:
        db.close()


@app.route('/api/tasks/<int:task_id>/run', methods=['POST'])
def run_task_now(task_id):
    """立即执行任务（使用后台线程池，不影响主进程）"""
    db = get_db_session()
    try:
        task = db.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
        if not task:
            return jsonify({'code': 404, 'message': '任务不存在'}), 404

        # 使用后台线程池执行任务，不影响主进程
        run_task_in_background(task.id, task.task_name, task.module_path, task.app_param or '')

        return jsonify({'code': 200, 'message': '任务已加入后台执行队列'})
    except Exception as e:
        return jsonify({'code': 500, 'message': f'执行任务失败：{str(e)}'}), 500
    finally:
        db.close()



@app.route('/api/logs', methods=['GET'])
def get_logs():
    """获取任务执行日志"""
    task_id = request.args.get('task_id')
    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 20))
    
    db = get_db_session()
    try:
        query = db.query(TaskExecutionLog).order_by(TaskExecutionLog.created_at.desc())
        
        if task_id:
            query = query.filter(TaskExecutionLog.task_id == task_id)
        
        total = query.count()
        logs = query.offset((page - 1) * page_size).limit(page_size).all()
        
        log_list = []
        for log in logs:
            log_list.append({
                'id': log.id,
                'task_id': log.task_id,
                'task_name': log.task_name,
                'status': log.status,
                'start_time': log.start_time.isoformat() if log.start_time else None,
                'end_time': log.end_time.isoformat() if log.end_time else None,
                'result': log.result,
                'error_message': log.error_message,
                'created_at': log.created_at.isoformat() if log.created_at else None
            })
        
        return jsonify({
            'code': 200,
            'data': {
                'list': log_list,
                'total': total,
                'page': page,
                'page_size': page_size
            },
            'message': 'success'
        })
    finally:
        db.close()


@app.route('/api/tasks/<int:task_id>/logs', methods=['GET'])
def get_task_logs(task_id):
    """获取指定任务的执行日志"""
    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 20))
    
    db = get_db_session()
    try:
        query = db.query(TaskExecutionLog).filter(
            TaskExecutionLog.task_id == task_id
        ).order_by(TaskExecutionLog.created_at.desc())
        
        total = query.count()
        logs = query.offset((page - 1) * page_size).limit(page_size).all()
        
        log_list = []
        for log in logs:
            log_list.append({
                'id': log.id,
                'task_id': log.task_id,
                'task_name': log.task_name,
                'status': log.status,
                'start_time': log.start_time.isoformat() if log.start_time else None,
                'end_time': log.end_time.isoformat() if log.end_time else None,
                'result': log.result,
                'error_message': log.error_message,
                'created_at': log.created_at.isoformat() if log.created_at else None
            })
        
        return jsonify({
            'code': 200,
            'data': {
                'list': log_list,
                'total': total,
                'page': page,
                'page_size': page_size
            },
            'message': 'success'
        })
    finally:
        db.close()


# ==================== 调度器管理 ====================

def add_task_to_scheduler(task: ScheduledTask):
    """将任务添加到调度器"""
    try:
        job_id = f"task_{task.id}"
        
        # 移除已存在的相同任务
        if scheduler.get_job(job_id):
            scheduler.remove_job(job_id)
        
        # 根据调度类型添加任务
        if task.cron_expression:
            # 解析 Cron 表达式 (格式：分 时 日 月 周)
            parts = task.cron_expression.split()
            if len(parts) == 5:
                trigger = CronTrigger(
                    minute=parts[0],
                    hour=parts[1],
                    day=parts[2],
                    month=parts[3],
                    day_of_week=parts[4]
                )
                scheduler.add_job(
                    run_scheduled_task,
                    trigger=trigger,
                    id=job_id,
                    args=[task.id, task.task_name, task.module_path, task.app_param or ''],
                    replace_existing=True
                )
        elif task.interval_seconds:
            trigger = IntervalTrigger(seconds=task.interval_seconds)
            scheduler.add_job(
                run_scheduled_task,
                trigger=trigger,
                id=job_id,
                args=[task.id, task.task_name, task.module_path, task.app_param or ''],
                replace_existing=True
            )
        elif task.run_once_at:
            trigger = DateTrigger(run_date=task.run_once_at)
            scheduler.add_job(
                run_scheduled_task,
                trigger=trigger,
                id=job_id,
                args=[task.id, task.task_name, task.module_path, task.app_param or ''],
                replace_existing=True
            )
        
        logger.info(f"任务已添加到调度器: {task.task_name} (ID: {task.id})")
    except Exception as e:
        logger.error(f"添加任务到调度器失败: {task.task_name}, 错误: {str(e)}")


def remove_task_from_scheduler(task_id: int):
    """从调度器中移除任务"""
    try:
        job_id = f"task_{task_id}"
        if scheduler.get_job(job_id):
            scheduler.remove_job(job_id)
            logger.info(f"任务已从调度器移除: {task_id}")
    except Exception as e:
        logger.error(f"从调度器移除任务失败: {task_id}, 错误: {str(e)}")


def load_tasks_to_scheduler():
    """启动时加载所有激活的任务到调度器"""
    db = get_db_session()
    try:
        tasks = db.query(ScheduledTask).filter(ScheduledTask.is_active == 1).all()
        for task in tasks:
            add_task_to_scheduler(task)
        logger.info(f"已加载 {len(tasks)} 个任务到调度器")
    finally:
        db.close()


# ==================== 应用启动 ====================

@app.before_request
def before_first_request():
    """首次请求前初始化"""
    init_db()
    if not scheduler.running:
        scheduler.start()
        load_tasks_to_scheduler()


if __name__ == '__main__':
    # 初始化数据库
    init_db()
    
    # 启动调度器
    if not scheduler.running:
        scheduler.start()
        load_tasks_to_scheduler()
    
    # 启动 Flask 应用
    app.run(host='0.0.0.0', port=5000, debug=True)
