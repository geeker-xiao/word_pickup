"""
示例任务模块：fetch_pdf
演示如何从指定路径获取 PDF 文件并处理
"""
import os
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


def fetch_pdf(source_path: str = None, output_path: str = None, **kwargs):
    """
    示例任务：获取并处理 PDF 文件
    
    参数:
        source_path: PDF 源文件路径
        output_path: 输出路径
        **kwargs: 其他参数
    
    返回:
        dict: 处理结果
    """
    logger.info(f"开始执行 fetch_pdf 任务，时间：{datetime.now()}")
    logger.info(f"参数：source_path={source_path}, output_path={output_path}, kwargs={kwargs}")
    
    try:
        # 模拟 PDF 处理逻辑
        result = {
            'status': 'success',
            'message': 'PDF 处理完成',
            'processed_at': datetime.now().isoformat(),
            'source_path': source_path,
            'output_path': output_path,
            'extra_params': kwargs
        }
        
        # 如果提供了实际路径，可以执行真实的文件操作
        if source_path and os.path.exists(source_path):
            file_size = os.path.getsize(source_path)
            result['file_size'] = file_size
            logger.info(f"找到文件：{source_path}, 大小：{file_size} bytes")
        
        logger.info(f"fetch_pdf 任务执行成功：{result}")
        return result
        
    except Exception as e:
        logger.error(f"fetch_pdf 任务执行失败：{str(e)}")
        raise


def sample_task(param1: str = "default", param2: int = 0, **kwargs):
    """
    另一个示例任务函数
    
    参数:
        param1: 字符串参数
        param2: 整数参数
        **kwargs: 其他参数
    
    返回:
        dict: 执行结果
    """
    logger.info(f"执行 sample_task, param1={param1}, param2={param2}")
    
    result = {
        'task': 'sample_task',
        'param1': param1,
        'param2': param2,
        'extra': kwargs,
        'timestamp': datetime.now().isoformat()
    }
    
    logger.info(f"sample_task 完成：{result}")
    return result
