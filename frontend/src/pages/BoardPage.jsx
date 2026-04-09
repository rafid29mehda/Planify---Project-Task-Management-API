import { useState, useEffect, useCallback } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { projectsApi, tasksApi } from '../api/client'
import { useProjectWebSocket } from '../hooks/useProjectWebSocket'

const COLUMNS = [
  { key: 'backlog', label: 'Backlog', color: 'bg-gray-100 text-gray-700' },
  { key: 'todo', label: 'To Do', color: 'bg-blue-100 text-blue-700' },
  { key: 'in_progress', label: 'In Progress', color: 'bg-yellow-100 text-yellow-700' },
  { key: 'in_review', label: 'In Review', color: 'bg-purple-100 text-purple-700' },
  { key: 'done', label: 'Done', color: 'bg-green-100 text-green-700' },
]

const PRIORITY_COLORS = {
  none: 'text-gray-400',
  low: 'text-blue-500',
  medium: 'text-yellow-500',
  high: 'text-orange-500',
  urgent: 'text-red-500',
}

const PRIORITY_ICONS = { none: '○', low: '↓', medium: '→', high: '↑', urgent: '‼' }

function TaskCard({ task, onStatusChange }) {
  return (
    <div className="bg-white rounded-lg border border-gray-200 p-3 shadow-sm hover:shadow-md transition cursor-default">
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-medium text-gray-900 leading-snug">{task.title}</p>
        <span className={`text-xs font-bold flex-shrink-0 ${PRIORITY_COLORS[task.priority]}`}>
          {PRIORITY_ICONS[task.priority]}
        </span>
      </div>
      {task.description && (
        <p className="text-xs text-gray-500 mt-1 line-clamp-2">{task.description}</p>
      )}
      {task.assignee && (
        <div className="flex items-center gap-1 mt-2">
          <div className="w-5 h-5 rounded-full bg-blue-500 flex items-center justify-center text-white text-xs font-bold flex-shrink-0">
            {task.assignee.username[0].toUpperCase()}
          </div>
          <span className="text-xs text-gray-500 truncate">@{task.assignee.username}</span>
        </div>
      )}
      {task.due_date && (
        <p className="text-xs text-gray-400 mt-1">
          Due: {new Date(task.due_date).toLocaleDateString()}
        </p>
      )}
      <div className="flex flex-wrap gap-1 mt-2">
        {COLUMNS.filter((c) => c.key !== task.status).map((col) => (
          <button
            key={col.key}
            onClick={() => onStatusChange(task.id, col.key)}
            className="text-xs px-2 py-0.5 rounded-full bg-gray-100 hover:bg-gray-200 text-gray-600 transition"
          >
            → {col.label}
          </button>
        ))}
      </div>
    </div>
  )
}

export default function BoardPage() {
  const { projectId } = useParams()
  const navigate = useNavigate()
  const [project, setProject] = useState(null)
  const [tasks, setTasks] = useState([])
  const [loading, setLoading] = useState(true)
  const [showCreate, setShowCreate] = useState(false)
  const [newTask, setNewTask] = useState({ title: '', description: '', status: 'backlog', priority: 'none' })
  const [creating, setCreating] = useState(false)
  const [notification, setNotification] = useState(null)

  useEffect(() => {
    Promise.all([
      projectsApi.get(projectId),
      tasksApi.list(projectId, { page_size: 100 }),
    ]).then(([projResp, tasksResp]) => {
      setProject(projResp.data)
      setTasks(tasksResp.data.items || [])
      setLoading(false)
    }).catch(() => {
      setLoading(false)
      navigate('/projects')
    })
  }, [projectId, navigate])

  // WebSocket handler — update task state live
  const handleWsMessage = useCallback((msg) => {
    const { event, data } = msg
    setNotification({ text: `Live update: ${event}`, id: Date.now() })
    setTimeout(() => setNotification(null), 3000)

    if (event === 'task.status_changed') {
      setTasks((prev) =>
        prev.map((t) =>
          t.id === data.task_id ? { ...t, status: data.payload?.to ?? t.status } : t
        )
      )
    } else if (event === 'task.created') {
      // Refetch to get full task data
      tasksApi.list(projectId, { page_size: 100 }).then((r) => setTasks(r.data.items || []))
    } else if (event === 'task.deleted') {
      setTasks((prev) => prev.filter((t) => t.id !== data.task_id))
    } else if (event === 'task.updated') {
      setTasks((prev) =>
        prev.map((t) => (t.id === data.task_id ? { ...t, ...data.payload } : t))
      )
    }
  }, [projectId])

  useProjectWebSocket(projectId, handleWsMessage)

  const handleStatusChange = async (taskId, newStatus) => {
    // Optimistic update
    setTasks((prev) => prev.map((t) => (t.id === taskId ? { ...t, status: newStatus } : t)))
    try {
      await tasksApi.updateStatus(projectId, taskId, newStatus)
    } catch {
      // Revert on error
      tasksApi.list(projectId, { page_size: 100 }).then((r) => setTasks(r.data.items || []))
    }
  }

  const handleCreateTask = async (e) => {
    e.preventDefault()
    setCreating(true)
    try {
      const { data } = await tasksApi.create(projectId, newTask)
      setTasks((prev) => [data, ...prev])
      setShowCreate(false)
      setNewTask({ title: '', description: '', status: 'backlog', priority: 'none' })
    } catch (err) {
      alert(err.response?.data?.message || 'Failed to create task')
    } finally {
      setCreating(false)
    }
  }

  if (loading) return (
    <div className="min-h-screen flex items-center justify-center">
      <div className="text-gray-500">Loading board…</div>
    </div>
  )

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col">
      {/* Navbar */}
      <nav className="bg-white border-b border-gray-200 px-6 py-3 flex items-center gap-4 flex-shrink-0">
        <Link to="/projects" className="text-gray-400 hover:text-gray-600 transition text-sm">
          ← Projects
        </Link>
        <div
          className="w-6 h-6 rounded"
          style={{ backgroundColor: project?.color || '#3b82f6' }}
        />
        <h1 className="font-semibold text-gray-900">{project?.name}</h1>
        <div className="ml-auto">
          <button
            onClick={() => setShowCreate(true)}
            className="bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium px-3 py-1.5 rounded-lg transition"
          >
            + New Task
          </button>
        </div>
      </nav>

      {/* Live notification toast */}
      {notification && (
        <div className="fixed top-4 right-4 bg-green-600 text-white px-4 py-2 rounded-lg shadow-lg text-sm z-50 transition">
          {notification.text}
        </div>
      )}

      {/* Kanban Board */}
      <div className="flex-1 overflow-x-auto p-6">
        <div className="flex gap-4 h-full min-w-max">
          {COLUMNS.map((col) => {
            const columnTasks = tasks.filter((t) => t.status === col.key)
            return (
              <div key={col.key} className="w-72 flex-shrink-0 flex flex-col">
                <div className={`flex items-center justify-between px-3 py-2 rounded-lg mb-3 ${col.color}`}>
                  <span className="font-medium text-sm">{col.label}</span>
                  <span className="text-xs font-bold bg-white bg-opacity-60 px-2 py-0.5 rounded-full">
                    {columnTasks.length}
                  </span>
                </div>
                <div className="flex-1 space-y-2 overflow-y-auto scrollbar-thin pr-1">
                  {columnTasks.length === 0 ? (
                    <div className="text-center py-8 text-gray-300 text-sm border-2 border-dashed border-gray-200 rounded-lg">
                      Empty
                    </div>
                  ) : (
                    columnTasks.map((task) => (
                      <TaskCard key={task.id} task={task} onStatusChange={handleStatusChange} />
                    ))
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </div>

      {/* Create Task Modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-2xl shadow-2xl w-full max-w-md">
            <div className="p-6">
              <h3 className="text-lg font-semibold text-gray-900 mb-4">Create New Task</h3>
              <form onSubmit={handleCreateTask} className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Title *</label>
                  <input
                    type="text"
                    required
                    value={newTask.title}
                    onChange={(e) => setNewTask({ ...newTask, title: e.target.value })}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 outline-none"
                    placeholder="Task title"
                    autoFocus
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Description</label>
                  <textarea
                    value={newTask.description}
                    onChange={(e) => setNewTask({ ...newTask, description: e.target.value })}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 outline-none resize-none"
                    rows={3}
                    placeholder="Optional description…"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Status</label>
                    <select
                      value={newTask.status}
                      onChange={(e) => setNewTask({ ...newTask, status: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 outline-none text-sm"
                    >
                      {COLUMNS.map((c) => (
                        <option key={c.key} value={c.key}>{c.label}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Priority</label>
                    <select
                      value={newTask.priority}
                      onChange={(e) => setNewTask({ ...newTask, priority: e.target.value })}
                      className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 outline-none text-sm"
                    >
                      {['none', 'low', 'medium', 'high', 'urgent'].map((p) => (
                        <option key={p} value={p}>{p.charAt(0).toUpperCase() + p.slice(1)}</option>
                      ))}
                    </select>
                  </div>
                </div>
                <div className="flex gap-3 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowCreate(false)}
                    className="flex-1 px-4 py-2 border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={creating}
                    className="flex-1 bg-blue-600 hover:bg-blue-700 text-white font-medium py-2 rounded-lg transition disabled:opacity-60"
                  >
                    {creating ? 'Creating…' : 'Create Task'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
