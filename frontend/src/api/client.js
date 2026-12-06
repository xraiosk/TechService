let csrfToken = null

export class ApiError extends Error {
  constructor(message, status = 0, code = 'network_error', fields) {
    super(message)
    this.status = status
    this.code = code
    this.fields = fields
  }
}

async function send(path, { method = 'GET', body, token, signal } = {}) {
  const relative = new URL(path, window.location.origin)
  if (relative.origin !== window.location.origin || !relative.pathname.startsWith('/api/')) {
    throw new ApiError('Некорректный адрес запроса.')
  }
  let response
  try {
    response = await fetch(relative.pathname + relative.search, {
      method,
      signal,
      credentials: 'same-origin',
      headers: {
        Accept: 'application/json',
        ...(body !== undefined && { 'Content-Type': 'application/json' }),
        ...(token && { 'X-CSRFToken': token }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError('Не удалось связаться с сервером. Проверьте подключение и повторите запрос.')
  }

  if (response.status === 204) return null
  const payload = await response.json().catch(() => null)
  if (response.ok && payload !== null) return payload

  const messages = {
    400: 'Проверьте введённые данные.',
    403: 'Доступ запрещён.',
    404: 'Запись не найдена или больше недоступна.',
    409: 'Данные изменились. Обновите страницу и повторите операцию.',
    503: 'База данных временно занята. Повторите операцию позже.',
  }
  throw new ApiError(
    typeof payload?.detail === 'string' ? payload.detail : messages[response.status] || 'Сервер не смог обработать запрос.',
    response.status, payload?.code || 'server_error', payload?.fields,
  )
}

async function refreshCsrf() {
  const data = await send('/api/auth/csrf/')
  csrfToken = data.csrf_token
  return csrfToken
}

export async function api(path, options = {}) {
  const method = options.method || 'GET'
  const mutable = !['GET', 'HEAD', 'OPTIONS'].includes(method)
  try {
    if (!mutable) return await send(path, options)
    try {
      return await send(path, { ...options, token: csrfToken || await refreshCsrf() })
    } catch (error) {
      if (error.code !== 'csrf_failed') throw error
      return await send(path, { ...options, token: await refreshCsrf() })
    }
  } catch (error) {
    if (error.code === 'authentication_required' && !path.startsWith('/api/auth/')) {
      csrfToken = null
      window.dispatchEvent(new Event('session-expired'))
    }
    throw error
  }
}

export const auth = {
  me: () => api('/api/auth/me/'),
  async login(body) {
    const user = await api('/api/auth/login/', { method: 'POST', body })
    csrfToken = null
    // A session already exists even if this follow-up request is interrupted.
    await refreshCsrf().catch(() => {})
    return user
  },
  async logout() {
    await api('/api/auth/logout/', { method: 'POST' })
    csrfToken = null
  },
}

export function endpoint(resource, id) {
  return '/api/' + resource + '/' + (id ? id + '/' : '')
}

export function query(path, params) {
  const search = new URLSearchParams(Object.entries(params).filter(([, value]) => value !== ''))
  return path + (search.size ? '?' + search : '')
}

export async function allOptions(path, signal) {
  const result = []
  let next = query(path, { page_size: 100 })
  while (next) {
    const page = await api(next, { signal })
    result.push(...page.results)
    const link = page.next && new URL(page.next, window.location.origin)
    next = link ? link.pathname + link.search : null
  }
  return result
}
