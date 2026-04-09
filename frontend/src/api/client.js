import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_URL || '/api/v1'

const apiClient = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
})

// Attach JWT token to every request
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Handle 401 → redirect to login
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export default apiClient

export const authApi = {
  register: (data) => apiClient.post('/auth/register', data),
  login: (data) => apiClient.post('/auth/login', data),
  logout: (refreshToken) => apiClient.post('/auth/logout', { refresh_token: refreshToken }),
  me: () => apiClient.get('/auth/me'),
}

export const projectsApi = {
  list: () => apiClient.get('/projects'),
  create: (data) => apiClient.post('/projects', data),
  get: (id) => apiClient.get(`/projects/${id}`),
  update: (id, data) => apiClient.patch(`/projects/${id}`, data),
  archive: (id) => apiClient.delete(`/projects/${id}`),
  getActivity: (id, page = 1) => apiClient.get(`/projects/${id}/activity?page=${page}`),
}

export const tasksApi = {
  list: (projectId, params = {}) => {
    const query = new URLSearchParams(
      Object.fromEntries(Object.entries(params).filter(([, v]) => v != null && v !== ''))
    ).toString()
    return apiClient.get(`/projects/${projectId}/tasks${query ? `?${query}` : ''}`)
  },
  create: (projectId, data) => apiClient.post(`/projects/${projectId}/tasks`, data),
  get: (projectId, taskId) => apiClient.get(`/projects/${projectId}/tasks/${taskId}`),
  update: (projectId, taskId, data) => apiClient.patch(`/projects/${projectId}/tasks/${taskId}`, data),
  updateStatus: (projectId, taskId, status) =>
    apiClient.patch(`/projects/${projectId}/tasks/${taskId}/status`, { status }),
  assign: (projectId, taskId, assigneeId) =>
    apiClient.patch(`/projects/${projectId}/tasks/${taskId}/assign`, { assignee_id: assigneeId }),
  delete: (projectId, taskId) => apiClient.delete(`/projects/${projectId}/tasks/${taskId}`),
}

export const commentsApi = {
  list: (projectId, taskId) => apiClient.get(`/projects/${projectId}/tasks/${taskId}/comments`),
  create: (projectId, taskId, body) =>
    apiClient.post(`/projects/${projectId}/tasks/${taskId}/comments`, { body }),
  delete: (projectId, taskId, commentId) =>
    apiClient.delete(`/projects/${projectId}/tasks/${taskId}/comments/${commentId}`),
}
