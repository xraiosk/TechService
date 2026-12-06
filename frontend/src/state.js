import { useEffect, useRef, useState } from 'react'
import { allOptions, api, endpoint, query } from './api/client'

export function go(path) {
  window.location.hash = path
}

export function useRoute() {
  const [route, setRoute] = useState(() => window.location.hash.slice(1) || '/')
  useEffect(() => {
    const change = () => setRoute(window.location.hash.slice(1) || '/')
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  return route
}

function useResource(key, load) {
  const [revision, setRevision] = useState(0)
  const [settled, setSettled] = useState(null)
  const loadRef = useRef(load)
  useEffect(() => { loadRef.current = load }, [load])
  useEffect(() => {
    if (!key) return
    const controller = new AbortController()
    Promise.resolve().then(() => loadRef.current(controller.signal)).then(
      data => { if (!controller.signal.aborted) setSettled({ key, revision, data }) },
      error => { if (!controller.signal.aborted) setSettled({ key, revision, error }) },
    )
    return () => controller.abort()
  }, [key, revision])
  const result = settled?.key === key && settled.revision === revision ? settled : null
  return {
    data: result?.data,
    error: result?.error,
    loading: Boolean(key && !result),
    refresh: () => setRevision(value => value + 1),
  }
}

export function useQuery(path) {
  return useResource(path, signal => api(path, { signal }))
}

export function useOptions(resource) {
  const path = resource ? endpoint(resource) : null
  return useResource(path, signal => allOptions(path, signal))
}

export function useNames(options) {
  return Object.fromEntries((options.data || []).map(item => [item.id, item.name]))
}

export function useRecordMachines(records) {
  const ids = [...new Set((records || []).map(item => item.request))]
  const key = ids.join(',')
  return useResource(key, async signal => {
    const requests = await Promise.all(ids.map(async id => {
      try {
        return await api(endpoint('requests', id), { signal })
      } catch (error) {
        if ([403, 404].includes(error.status)) return null
        throw error
      }
    }))
    return Object.fromEntries(requests.filter(Boolean).map(item => [item.id, item.equipment]))
  })
}

export function useList(resource, initial = {}, enabled = true) {
  const [filters, setFilters] = useState(initial)
  const [page, setPage] = useState(1)
  const [size, setSize] = useState(10)
  const path = enabled ? query(endpoint(resource), { ...filters, page, page_size: size }) : null
  const response = useQuery(path)
  function apply(values) {
    setFilters(values)
    setPage(1)
  }
  function resize(value) {
    setSize(value)
    setPage(1)
  }
  function afterDelete() {
    if (page > 1 && response.data?.results.length === 1) setPage(page - 1)
    else response.refresh()
  }
  return { ...response, filters, apply, page, setPage, size, resize, afterDelete }
}

export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const lock = useRef(false)
  async function run(job, onSuccess) {
    if (lock.current) return
    lock.current = true
    setBusy(true)
    setError(null)
    try {
      const result = await job()
      onSuccess?.(result)
    } catch (failure) {
      setError(failure)
    } finally {
      lock.current = false
      setBusy(false)
    }
  }
  return { busy, error, run }
}
