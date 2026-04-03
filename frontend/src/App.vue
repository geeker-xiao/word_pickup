<template>
  <div class="app-container">
    <el-header class="header">
      <h1>任务调度管理系统</h1>
    </el-header>

    <el-main class="main-content">
      <!-- 任务列表 -->
      <el-card class="task-card">
        <template #header>
          <div class="card-header">
            <span>任务列表</span>
            <el-button type="primary" @click="openCreateDialog">新建任务</el-button>
          </div>
        </template>

        <el-table :data="taskList" style="width: 100%" border>
          <el-table-column prop="id" label="ID" width="80" />
          <el-table-column prop="task_name" label="任务名称" />
          <el-table-column prop="module_path" label="模块路径" show-overflow-tooltip />
          <el-table-column label="调度类型" width="120">
            <template #default="scope">
              <span v-if="scope.row.cron_expression">Cron</span>
              <span v-else-if="scope.row.interval_seconds">Interval</span>
              <span v-else-if="scope.row.run_once_at">RunOnce</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="scope">
              <el-tag :type="scope.row.is_active === 1 ? 'success' : 'info'">
                {{ scope.row.is_active === 1 ? '启用中' : '禁用' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="350" fixed="right">
            <template #default="scope">
              <el-button size="small" @click="runTask(scope.row)">运行</el-button>
              <el-button 
                size="small" 
                :type="scope.row.is_active === 1 ? 'warning' : 'success'"
                @click="toggleTaskStatus(scope.row)"
              >
                {{ scope.row.is_active === 1 ? '暂停' : '启动' }}
              </el-button>
              <el-button size="small" @click="openEditDialog(scope.row)">编辑</el-button>
              <el-button size="small" @click="viewLogs(scope.row)">日志</el-button>
              <el-button size="small" type="danger" @click="deleteTask(scope.row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <div class="pagination">
          <el-pagination
            v-model:current-page="taskPage"
            v-model:page-size="taskPageSize"
            :total="taskTotal"
            @current-change="loadTasks"
            layout="prev, pager, next"
          />
        </div>
      </el-card>

      <!-- 日志面板 -->
      <el-card v-if="showLogs" class="log-card">
        <template #header>
          <div class="card-header">
            <span>任务日志 - {{ currentTask?.task_name }}</span>
            <el-button size="small" @click="closeLogs">关闭</el-button>
          </div>
        </template>
        <el-table :data="logList" style="width: 100%" border max-height="400">
          <el-table-column prop="id" label="ID" width="80" />
          <el-table-column prop="status" label="状态" width="100">
            <template #default="scope">
              <el-tag :type="getStatusType(scope.row.status)">
                {{ scope.row.status }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="start_time" label="开始时间" width="180" />
          <el-table-column prop="end_time" label="结束时间" width="180" />
          <el-table-column prop="result" label="结果" show-overflow-tooltip />
          <el-table-column prop="error_message" label="错误信息" show-overflow-tooltip />
        </el-table>
        <div class="pagination">
          <el-pagination
            v-model:current-page="logPage"
            v-model:page-size="logPageSize"
            :total="logTotal"
            @current-change="loadLogs"
            layout="prev, pager, next"
          />
        </div>
      </el-card>
    </el-main>

    <!-- 创建/编辑任务对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑任务' : '新建任务'"
      width="600px"
    >
      <el-form :model="formData" label-width="120px">
        <el-form-item label="任务名称" required>
          <el-input v-model="formData.task_name" placeholder="请输入任务名称" />
        </el-form-item>
        <el-form-item label="模块路径" required>
          <el-input v-model="formData.module_path" placeholder="例如：module_task.llm_rag.fetch_pdf" />
        </el-form-item>
        <el-form-item label="任务参数 (JSON)">
          <el-input
            v-model="formData.app_param"
            type="textarea"
            :rows="3"
            placeholder='例如：{"key": "value"}'
          />
        </el-form-item>
        <el-form-item label="Cron表达式">
          <el-input v-model="formData.cron_expression" placeholder="例如：*/5 * * * * (每5分钟)" />
          <div class="form-tip">格式：分 时 日 月 周</div>
        </el-form-item>
        <el-form-item label="间隔秒数">
          <el-input-number v-model="formData.interval_seconds" :min="1" placeholder="间隔执行秒数" />
        </el-form-item>
        <el-form-item label="一次性执行时间">
          <el-date-picker
            v-model="formData.run_once_at"
            type="datetime"
            placeholder="选择执行时间"
            format="YYYY-MM-DD HH:mm:ss"
            value-format="YYYY-MM-DDTHH:mm:ss"
          />
        </el-form-item>
        <el-form-item label="是否激活">
          <el-switch v-model="formData.is_active" :active-value="1" :inactive-value="0" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitForm">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getTasks, createTask, updateTask, deleteTask as deleteTaskApi, runTaskNow, getTaskLogs } from '@/api/task'

// 任务列表
const taskList = ref([])
const taskPage = ref(1)
const taskPageSize = ref(20)
const taskTotal = ref(0)

// 日志相关
const showLogs = ref(false)
const currentTask = ref(null)
const logList = ref([])
const logPage = ref(1)
const logPageSize = ref(20)
const logTotal = ref(0)

// 对话框
const dialogVisible = ref(false)
const isEdit = ref(false)

// 表单数据
const formData = reactive({
  id: null,
  task_name: '',
  module_path: '',
  app_param: '',
  cron_expression: '',
  interval_seconds: null,
  run_once_at: '',
  is_active: 1
})

// 加载任务列表
const loadTasks = async () => {
  try {
    const res = await getTasks(taskPage.value, taskPageSize.value)
    if (res.code === 200) {
      taskList.value = res.data.list || []
      taskTotal.value = res.data.total || 0
    }
  } catch (error) {
    ElMessage.error('加载任务列表失败：' + error.message)
  }
}

// 打开创建对话框
const openCreateDialog = () => {
  isEdit.value = false
  Object.assign(formData, {
    id: null,
    task_name: '',
    module_path: '',
    app_param: '',
    cron_expression: '',
    interval_seconds: null,
    run_once_at: '',
    is_active: 1
  })
  dialogVisible.value = true
}

// 打开编辑对话框
const openEditDialog = (row) => {
  isEdit.value = true
  Object.assign(formData, {
    id: row.id,
    task_name: row.task_name,
    module_path: row.module_path,
    app_param: row.app_param || '',
    cron_expression: row.cron_expression || '',
    interval_seconds: row.interval_seconds,
    run_once_at: row.run_once_at,
    is_active: row.is_active
  })
  dialogVisible.value = true
}

// 提交表单
const submitForm = async () => {
  if (!formData.task_name || !formData.module_path) {
    ElMessage.warning('请填写任务名称和模块路径')
    return
  }

  try {
    if (isEdit.value) {
      await updateTask(formData.id, formData)
      ElMessage.success('任务更新成功')
    } else {
      await createTask(formData)
      ElMessage.success('任务创建成功')
    }
    dialogVisible.value = false
    taskPage.value = 1
    loadTasks()
  } catch (error) {
    ElMessage.error((isEdit.value ? '更新' : '创建') + '任务失败：' + error.message)
  }
}

// 运行任务
const runTask = async (row) => {
  try {
    await runTaskNow(row.id)
    ElMessage.success('任务已加入后台执行队列')
  } catch (error) {
    ElMessage.error('执行任务失败：' + error.message)
  }
}

// 切换任务状态（启用/禁用）
const toggleTaskStatus = async (row) => {
  const newStatus = row.is_active === 1 ? 0 : 1
  const actionText = newStatus === 1 ? '启动' : '暂停'
  
  try {
    await updateTask(row.id, { is_active: newStatus })
    ElMessage.success(`任务已${actionText}`)
    loadTasks()
  } catch (error) {
    ElMessage.error('操作失败：' + error.message)
  }
}

// 删除任务确认
const deleteTaskConfirm = async (row) => {
  try {
    await deleteTaskApi(row.id)
    ElMessage.success('任务删除成功')
    taskPage.value = 1
    loadTasks()
  } catch (error) {
    ElMessage.error('删除任务失败：' + error.message)
  }
}

const deleteTask = (row) => {
  ElMessageBox.confirm('确定要删除该任务吗？', '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(() => {
    deleteTaskConfirm(row)
  })
}

// 查看日志
const viewLogs = (row) => {
  currentTask.value = row
  showLogs.value = true
  logPage.value = 1
  loadLogs()
}

// 加载日志
const loadLogs = async () => {
  if (!currentTask.value) return
  
  try {
    const res = await getTaskLogs(currentTask.value.id, logPage.value, logPageSize.value)
    if (res.code === 200) {
      logList.value = res.data.list || []
      logTotal.value = res.data.total || 0
    }
  } catch (error) {
    ElMessage.error('加载日志失败：' + error.message)
  }
}

// 关闭日志
const closeLogs = () => {
  showLogs.value = false
  currentTask.value = null
}

// 获取状态类型
const getStatusType = (status) => {
  switch (status) {
    case 'success':
      return 'success'
    case 'failed':
      return 'danger'
    case 'running':
      return 'warning'
    default:
      return 'info'
  }
}

onMounted(() => {
  loadTasks()
})
</script>

<style scoped>
.app-container {
  min-height: 100vh;
  background-color: #f5f7fa;
}

.header {
  background-color: #409EFF;
  color: white;
  display: flex;
  align-items: center;
  padding: 0 20px;
}

.header h1 {
  margin: 0;
  font-size: 24px;
}

.main-content {
  padding: 20px;
}

.task-card, .log-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.form-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 5px;
}

.pagination {
  margin-top: 20px;
  text-align: right;
}
</style>
