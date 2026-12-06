import { dateTime, priorities, requestStatuses, results, userName } from '../labels'
import { Pager, Status, Table } from './ui'

export function RequestTable({ rows, machines = {}, types = {}, compact = false }) {
  const columns = [
    { name: '№', render: row => <a className="id-link" href={'#/requests/' + row.id}>#{row.id}</a> },
    { name: 'Заявка', render: row => <a className="row-link" href={'#/requests/' + row.id}>{row.title}</a> },
    { name: 'Техника', render: row => machines[row.equipment] || '№ ' + row.equipment },
    ...(!compact ? [
      { name: 'Вид обслуживания', render: row => types[row.maintenance_type] || '№ ' + row.maintenance_type },
      { name: 'Автор', render: row => userName(row.created_by) },
      { name: 'Механик', render: row => userName(row.assigned_to) },
    ] : []),
    { name: 'Приоритет', render: row => <Status value={row.priority} labels={priorities} /> },
    { name: 'Статус', render: row => <Status value={row.status} labels={requestStatuses} /> },
    { name: 'Создана', className: 'text-nowrap', render: row => dateTime(row.created_at) },
  ]
  return <Table columns={columns} rows={rows} label="Заявки" empty="Заявок по этим условиям нет." />
}

export function RecordTable({ rows, machines = {}, requestMachines = {}, machineId }) {
  const columns = [
    { name: 'Заявка', render: row => <a className="id-link" href={'#/requests/' + row.request}>#{row.request}</a> },
    { name: 'Техника', render: row => {
      const equipment = machineId || requestMachines[row.request]
      return equipment ? <a href={'#/equipment/' + equipment}>{machines[equipment] || '№ ' + equipment}</a> : '—'
    } },
    { name: 'Исполнитель', render: row => userName(row.performed_by) },
    { name: 'Описание работ', className: 'record-description', render: row => row.work_description },
    { name: 'Дата выполнения', className: 'text-nowrap', render: row => dateTime(row.performed_at) },
    { name: 'Результат', render: row => <Status value={row.result} labels={results} /> },
  ]
  return <Table columns={columns} rows={rows} label="История обслуживания" empty="Записей об обслуживании нет." />
}

export function Paged({ list, data, children }) {
  return <>{children}<Pager list={list} data={data} /></>
}
