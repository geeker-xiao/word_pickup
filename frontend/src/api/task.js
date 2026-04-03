import request from '@/utils/request'

// 获取任务列表（支持分页）
export function getTasks(page = 1, pageSize = 20) {
  return request({
    url: '/tasks',
    method: 'get',
    params: { page, page_size: pageSize }
  })
}

// 创建任务
export function createTask(data) {
  return request({
    url: '/tasks',
    method: 'post',
    data
  })
}

// 更新任务
export function updateTask(id, data) {
  return request({
    url: `/tasks/${id}`,
    method: 'put',
    data
  })
}

// 删除任务
export function deleteTask(id) {
  return request({
    url: `/tasks/${id}`,
    method: 'delete'
  })
}

// 立即执行任务
export function runTaskNow(id) {
  return request({
    url: `/tasks/${id}/run`,
    method: 'post'
  })
}

// 获取任务日志
export function getTaskLogs(taskId, page = 1, pageSize = 20) {
  return request({
    url: `/tasks/${taskId}/logs`,
    method: 'get',
    params: { page, page_size: pageSize }
  })
}

// 获取所有日志
export function getAllLogs(page = 1, pageSize = 20) {
  return request({
    url: '/logs',
    method: 'get',
    params: { page, page_size: pageSize }
  })
}
