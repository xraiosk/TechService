import { useEffect, useState } from 'react'
import { auth } from './api/client'
import { roles } from './labels'
import { go, useAction, useRoute } from './state'
import { ErrorNotice, Field, Input, MutationForm, PageHeader } from './components/ui'
import { Dashboard, UserManagement } from './pages/Overview'
import { EquipmentCard, EquipmentForm, EquipmentList } from './pages/Equipment'
import { RequestCard, RequestForm, RequestsList } from './pages/Requests'
import { History, References } from './pages/Registry'

const links = [
  ['/', 'Главная'],
  ['/equipment', 'Техника'],
  ['/requests', 'Заявки'],
  ['/history', 'История обслуживания'],
  ['/references', 'Справочники', true],
  ['/users', 'Управление пользователями', true],
]

function Brand() {
  return <a className="brand" href="#/"><span className="brand-mark" aria-hidden="true">TS</span><span>TechService</span></a>
}

function Login({ onLogin, message }) {
  return <main className="login-screen">
    <div className="surface login-panel">
      <Brand />
      <h1>Вход в систему</h1>
      {message && <div role="status" className="alert alert-warning">{message}</div>}
      <MutationForm submit={auth.login} onSuccess={onLogin} label="Войти">
        <Field label="Логин"><Input name="username" required autoComplete="username" /></Field>
        <Field label="Пароль"><Input name="password" type="password" required autoComplete="current-password" /></Field>
      </MutationForm>
    </div>
  </main>
}

function AccessDenied() {
  return <>
    <PageHeader title="Доступ запрещён" />
    <div className="alert alert-warning" role="alert">Эта страница недоступна вашей роли.</div>
    <a className="btn btn-primary" href="#/">На главную</a>
  </>
}

function Content({ pathname, params, user, notify }) {
  const segments = pathname.split('/').filter(Boolean)
  const [section, detail, action] = segments
  const admin = user.role === 'Administrator'
  const formProps = { user, notify }
  if (!section) return <Dashboard />
  if (section === 'equipment') {
    if (!detail) return <EquipmentList admin={admin} />
    if (detail === 'new' && !action) return admin ? <EquipmentForm notify={notify} /> : <AccessDenied />
    if (/^[1-9]\d*$/.test(detail)) {
      if (!action) return <EquipmentCard id={detail} {...formProps} />
      if (action === 'edit' && segments.length === 3) return admin ? <EquipmentForm id={detail} notify={notify} /> : <AccessDenied />
    }
  }
  if (section === 'requests') {
    if (!detail) return <RequestsList user={user} />
    if (detail === 'new' && !action) return user.role === 'Mechanic' ? <AccessDenied /> :
      <RequestForm selectedMachine={params.get('equipment')} {...formProps} />
    if (/^[1-9]\d*$/.test(detail)) {
      if (!action) return <RequestCard id={detail} {...formProps} />
      if (action === 'edit' && segments.length === 3) return user.role === 'Mechanic' ? <AccessDenied /> :
        <RequestForm id={detail} {...formProps} />
    }
  }
  if (section === 'history' && !detail) return <History />
  if (section === 'users' && !detail) return admin ? <UserManagement /> : <AccessDenied />
  if (section === 'references' && !action && (!detail || ['equipment-categories', 'maintenance-types'].includes(detail))) {
    return admin ? <References resource={detail || 'equipment-categories'} notify={notify} /> : <AccessDenied />
  }
  return <><PageHeader title="Страница не найдена" /><a className="btn btn-primary" href="#/">На главную</a></>
}

function Shell({ user, route, onLogout }) {
  const [notice, setNotice] = useState(null)
  const logout = useAction()
  const [pathname, rawParams] = route.split('?')
  const activeSection = '/' + (pathname.split('/').filter(Boolean)[0] || '')
  const title = links.find(([href]) => href === activeSection)?.[1] || 'TechService'

  useEffect(() => { window.scrollTo(0, 0) }, [route])
  useEffect(() => {
    if (!notice) return
    const id = setTimeout(() => setNotice(null), 6500)
    return () => clearTimeout(id)
  }, [notice])

  return <div className="shell">
    <aside className="sidebar">
      <Brand />
      <nav aria-label="Основная навигация" className="navigation">
        {links.filter(([, , adminOnly]) => !adminOnly || user.role === 'Administrator').map(([href, label]) =>
          <a href={'#' + href} key={href} aria-current={activeSection === href ? 'page' : undefined}>{label}</a>
        )}
      </nav>
    </aside>
    <div className="workspace">
      <header className="topbar">
        <span className="topbar-title">{title}</span>
        <div className="identity">
          <div className="identity-text"><strong>{user.display_name || user.username}</strong><span>{roles[user.role]}</span></div>
          <button className="btn btn-sm btn-outline-secondary" onClick={() => logout.run(auth.logout, onLogout)} disabled={logout.busy}>
            {logout.busy ? 'Выход…' : 'Выйти'}
          </button>
        </div>
      </header>
      <main className="workspace-main">
        <ErrorNotice error={logout.error} />
        {notice && <div className="alert alert-success banner" role="status">
          {notice.message}<button className="btn-close" aria-label="Закрыть сообщение" onClick={() => setNotice(null)} />
        </div>}
        <Content key={route} pathname={pathname} params={new URLSearchParams(rawParams)} user={user}
          notify={message => setNotice({ message })} />
      </main>
    </div>
  </div>
}

export default function App() {
  const route = useRoute()
  const [session, setSession] = useState({ loading: true })
  const [attempt, setAttempt] = useState(0)
  const recovery = useAction()

  useEffect(() => {
    let current = true
    auth.me().then(
      user => { if (current) setSession({ user }) },
      error => {
        if (current) setSession(error.code === 'authentication_required' ? {} : { error })
      },
    )
    return () => { current = false }
  }, [attempt])
  useEffect(() => {
    const expire = () => setSession({ message: 'Сессия завершилась. Войдите снова.' })
    window.addEventListener('session-expired', expire)
    return () => window.removeEventListener('session-expired', expire)
  }, [])

  if (session.loading) return <main className="login-screen"><div role="status">Проверка сессии…</div></main>
  if (session.error) return <main className="login-screen">
    <div className="surface login-panel">
      <Brand /><h1>Проверка доступа</h1>
      <ErrorNotice error={session.error} retry={() => { setSession({ loading: true }); setAttempt(value => value + 1) }} />
      <ErrorNotice error={recovery.error} />
      {session.error.code === 'role_forbidden' &&
        <button className="btn btn-outline-secondary" disabled={recovery.busy}
          onClick={() => recovery.run(auth.logout, () => setSession({}))}>Выйти</button>}
    </div>
  </main>
  if (!session.user) return <Login message={session.message} onLogin={user => {
    go('/')
    setSession({ user })
  }} />
  return <Shell route={route} user={session.user} onLogout={() => { go('/'); setSession({}) }} />
}
