/**
 * CRM LIRAH - API Service
 * Centralise toutes les requêtes API
 */
import axios from 'axios';

const API_URL = process.env.REACT_APP_BACKEND_URL || '';

// Instance Axios configurée
const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Intercepteur pour ajouter le token JWT
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Intercepteur pour gérer les erreurs
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token');
      localStorage.removeItem('user');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

// ============================================================
// Auth Service
// ============================================================
export const authService = {
  login: async (username, password) => {
    const response = await api.post('/api/v1/auth/login', { username, password });
    return response.data;
  },
  
  getMe: async () => {
    const response = await api.get('/api/v1/auth/me');
    return response.data;
  },
  
  getUsers: async () => {
    const response = await api.get('/api/v1/auth/users');
    return response.data;
  },
  
  createUser: async (userData) => {
    const response = await api.post('/api/v1/auth/users', userData);
    return response.data;
  },
  
  updateUser: async (userId, userData) => {
    const response = await api.patch(`/api/v1/auth/users/${userId}`, userData);
    return response.data;
  },
  
  deleteUser: async (userId) => {
    const response = await api.delete(`/api/v1/auth/users/${userId}`);
    return response.data;
  },
};

// ============================================================
// Documents Service
// ============================================================
export const documentsService = {
  list: async (folderId = null) => {
    const params = folderId ? `?folder_id=${folderId}` : '';
    const response = await api.get(`/api/v1/documents${params}`);
    return response.data;
  },
  
  get: async (id) => {
    const response = await api.get(`/api/v1/documents/${id}`);
    return response.data;
  },
  
  upload: async (file, folderId = null) => {
    const formData = new FormData();
    formData.append('file', file);
    if (folderId) {
      formData.append('folder_id', folderId);
    }
    const response = await api.post('/api/v1/documents', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  },
  
  delete: async (id) => {
    const response = await api.delete(`/api/v1/documents/${id}`);
    return response.data;
  },
  
  share: async (id, expiresHours = 48, maxUsage = 3) => {
    const response = await api.post(`/api/v1/documents/${id}/share`, null, {
      params: { expires_hours: expiresHours, max_usage: maxUsage },
    });
    return response.data;
  },
  
  download: (id) => {
    return `${API_URL}/api/v1/documents/${id}/download`;
  },
  
  // Dossiers
  listFolders: async (parentId = null) => {
    const params = parentId ? `?parent_id=${parentId}` : '';
    const response = await api.get(`/api/v1/documents/folders${params}`);
    return response.data;
  },
  
  createFolder: async (name, parentId = null) => {
    const response = await api.post('/api/v1/documents/folders', { name, parent_id: parentId });
    return response.data;
  },
};

// ============================================================
// Authorizations Service
// ============================================================
export const authorizationsService = {
  list: async (status = null) => {
    const params = status ? `?status_filter=${status}` : '';
    const response = await api.get(`/api/v1/authorizations${params}`);
    return response.data;
  },
  
  get: async (id) => {
    const response = await api.get(`/api/v1/authorizations/${id}`);
    return response.data;
  },
  
  create: async (data) => {
    const response = await api.post('/api/v1/authorizations', data);
    return response.data;
  },
  
  update: async (id, status) => {
    const response = await api.patch(`/api/v1/authorizations/${id}`, { status });
    return response.data;
  },
  
  delete: async (id) => {
    const response = await api.delete(`/api/v1/authorizations/${id}`);
    return response.data;
  },
};

// ============================================================
// Stats Service
// ============================================================
export const statsService = {
  get: async () => {
    const response = await api.get('/api/v1/stats');
    return response.data;
  },
  
  getLogs: async (limit = 50) => {
    const response = await api.get(`/api/v1/stats/logs?limit=${limit}`);
    return response.data;
  },
};

export default api;
