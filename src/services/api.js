import { getToken } from './session'

const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')

async function request(path, { method = 'GET', body, authenticated = true } = {}) {
  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (authenticated) {
    const token = getToken()
    if (token) headers.Authorization = `Bearer ${token}`
  }

  const response = await fetch(`${API_URL}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  })

  if (response.status === 204) return undefined

  const responseText = await response.text()
  let payload = {}
  if (responseText) {
    try {
      payload = JSON.parse(responseText)
    } catch {
      payload = { detail: responseText }
    }
  }
  if (!response.ok) {
    const detail = payload.detail
    const error = new Error(
      typeof detail === 'object' && detail !== null
        ? detail.message || 'The request could not be completed.'
        : detail || 'The request could not be completed.',
    )
    error.code = typeof detail === 'object' && detail !== null ? detail.code : undefined
    throw error
  }
  return payload
}

export function login(email, password) {
  return request('/auth/login', {
    method: 'POST',
    body: { email, password },
    authenticated: false,
  })
}

export function getProfile() {
  return request('/auth/profile')
}

export function getRoles() {
  return request('/roles')
}

export function getOpenRoles() {
  return request('/roles/open')
}

export function getRoleForTest(roleId) {
  return request(`/roles/${Number(roleId)}/test`)
}

export function createRole(role) {
  return request('/roles', { method: 'POST', body: role })
}

export function deleteRole(roleId) {
  return request(`/roles/${Number(roleId)}`, { method: 'DELETE' })
}

export function getLeaderboard(roleId = null) {
  const query = roleId ? `?roleId=${encodeURIComponent(roleId)}` : ''
  return request(`/applications/leaderboard${query}`)
}

export function getMyApplications() {
  return request('/applications/mine')
}

export function submitApplication(application) {
  return request('/applications', { method: 'POST', body: application })
}

export function updateApplicationStatus(applicationId, status) {
  return request(`/applications/${Number(applicationId)}/status`, {
    method: 'PATCH',
    body: { status },
  })
}
