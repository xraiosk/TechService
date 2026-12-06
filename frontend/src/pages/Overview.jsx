import { endpoint } from '../api/client'
import { equipmentStatuses } from '../labels'
import { useNames, useOptions, useQuery } from '../state'
import { RequestTable } from '../components/tables'
import { ErrorNotice, Load, PageHeader, Status } from '../components/ui'

export function Dashboard() {
  const overview = useQuery(endpoint('dashboard'))
  const equipment = useOptions('equipment')
  const machines = useNames(equipment)
  return <>
    <PageHeader title="Главная" description="Сводка по технике и доступным вам заявкам" />
    <ErrorNotice error={equipment.error} retry={equipment.refresh} />
    <Load result={overview}>{data => <>
      <div className="metric-grid">
        {[
          ['Единиц техники', data.equipment_count, 'equipment'],
          ['Активных заявок', data.active_requests_count, 'active'],
          ['Выполненных заявок', data.completed_requests_count, 'completed'],
        ].map(([label, amount, tone]) => <section key={label} className={'surface metric metric-' + tone}>
          <div className="metric-label">{label}</div><strong>{amount}</strong>
        </section>)}
      </div>
      <section className="surface condition-strip" aria-label="Состояние техники">
        <h2>Состояние техники</h2>
        <div>{Object.keys(equipmentStatuses).map(status => <span className="condition-item" key={status}>
          <Status value={status} labels={equipmentStatuses} /><strong>{data.equipment_by_status[status] ?? 0}</strong>
        </span>)}</div>
      </section>
      <section className="content-section">
        <div className="section-heading"><h2>Последние заявки</h2><a href="#/requests">Все заявки</a></div>
        <RequestTable rows={data.recent_requests} machines={machines} compact />
      </section>
    </>}</Load>
  </>
}

export function UserManagement() {
  const url = new URL('/admin/', window.location.origin)
  const forwarded = /^(.*)-5173(\..+)$/.exec(url.hostname)
  if (forwarded) {
    url.hostname = forwarded[1] + '-8000' + forwarded[2]
    url.port = ''
  } else {
    url.port = '8000'
  }

  return <>
    <PageHeader title="Управление пользователями" />
    <section className="surface detail-panel">
      <h2>Панель администрирования Django</h2>
      <p>Учётные записи и роли управляются через Django Admin. Может потребоваться отдельный вход на порту 8000.</p>
      <a className="btn btn-primary" href={url.href} target="_blank" rel="noopener noreferrer">Открыть Django Admin</a>
    </section>
  </>
}
