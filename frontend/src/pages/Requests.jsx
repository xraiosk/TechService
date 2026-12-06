import { useState } from 'react'
import { api, endpoint } from '../api/client'
import { dateTime, machineChoices, options, priorities, requestStatuses, results, userName } from '../labels'
import { go, useList, useNames, useOptions, useQuery } from '../state'
import { Paged, RequestTable } from '../components/tables'
import {
  DeleteDialog, Details, Dialog, ErrorNotice, Field, Filters, Input, Load, MutationForm,
  PageHeader, Select, Status, TextArea,
} from '../components/ui'

export function RequestsList({ user }) {
  const equipment = useOptions('equipment')
  const types = useOptions('maintenance-types')
  const machines = useNames(equipment)
  const typeNames = useNames(types)
  const list = useList('requests')
  const titles = { Employee: 'Ваши заявки на обслуживание', Mechanic: 'Заявки, назначенные вам', Administrator: 'Все заявки предприятия' }
  return <>
    <PageHeader title="Заявки" description={titles[user.role]}>
      {user.role !== 'Mechanic' && <a className="btn btn-primary" href="#/requests/new">Создать заявку</a>}
    </PageHeader>
    <ErrorNotice error={equipment.error} retry={equipment.refresh} />
    <ErrorNotice error={types.error} retry={types.refresh} />
    <Filters list={list}>
      <Field label="Поиск"><Input name="search" type="search" placeholder="Название или номер техники" /></Field>
      <Field label="Статус"><Select name="status" placeholder="Все статусы" choices={options(requestStatuses)} /></Field>
      <Field label="Приоритет"><Select name="priority" placeholder="Все приоритеты" choices={options(priorities)} /></Field>
      <Field label="Техника"><Select name="equipment" placeholder="Вся техника" choices={machineChoices(equipment.data)} /></Field>
      <Field label="Вид обслуживания"><Select name="maintenance_type" placeholder="Все виды" choices={types.data} /></Field>
      <Field label="Сортировка"><Select name="ordering" placeholder="Сначала новые" choices={[
        { id: 'created_at', name: 'Сначала старые' }, { id: '-updated_at', name: 'По обновлению' },
        { id: '-priority', name: 'По приоритету' }, { id: 'status', name: 'По статусу' },
      ]} /></Field>
    </Filters>
    <Load result={list}>{data => <Paged list={list} data={data}>
      <RequestTable rows={data.results} machines={machines} types={typeNames} />
    </Paged>}</Load>
  </>
}

function canEdit(item, user) {
  return item.status === 'new' && (user.role === 'Administrator' ||
    (user.role === 'Employee' && item.created_by?.id === user.id))
}

export function RequestForm({ id, selectedMachine, user, notify }) {
  const request = useQuery(id ? endpoint('requests', id) : null)
  const equipment = useOptions(id ? null : 'equipment')
  const types = useOptions('maintenance-types')
  const back = id ? '/requests/' + id : selectedMachine ? '/equipment/' + selectedMachine : '/requests'
  const item = request.data || {}
  let resource = types
  if (id && !request.data) resource = request
  else if (!id && !equipment.data) resource = equipment
  function save(values) {
    return api(endpoint('requests', id), {
      method: id ? 'PATCH' : 'POST',
      body: { ...values, maintenance_type: Number(values.maintenance_type), ...(!id && { equipment: Number(values.equipment) }) },
    })
  }
  return <>
    <PageHeader title={id ? 'Редактировать заявку №' + id : 'Создать заявку'}>
      <a className="btn btn-outline-secondary" href={'#' + back}>Назад</a>
    </PageHeader>
    <Load result={resource}>{() => id && !canEdit(item, user) ?
      <div className="alert alert-warning" role="alert">Эту заявку можно только просматривать.</div> :
      <div className="surface detail-panel form-panel">
        <MutationForm submit={save} cancel={() => go(back)} onSuccess={saved => {
          notify(id ? 'Заявка обновлена.' : 'Заявка создана.')
          go('/requests/' + saved.id)
        }} label={id ? 'Сохранить' : 'Создать заявку'}>
          <div className="form-grid">
            {!id && <Field label="Техника"><Select name="equipment" required placeholder="Выберите технику"
              defaultValue={selectedMachine || ''} choices={machineChoices(equipment.data)} /></Field>}
            <Field label="Вид обслуживания"><Select name="maintenance_type" required placeholder="Выберите вид"
              defaultValue={item.maintenance_type || ''} choices={types.data} /></Field>
            <Field label="Приоритет"><Select name="priority" defaultValue={item.priority || 'normal'} choices={options(priorities)} /></Field>
          </div>
          <Field label="Название заявки"><Input name="title" required maxLength={200} defaultValue={item.title} /></Field>
          <Field label="Описание"><TextArea name="description" rows={5} required defaultValue={item.description} /></Field>
        </MutationForm>
      </div>
    }</Load>
  </>
}

const operations = {
  assign: { title: 'Назначить механика', message: 'Механик назначен.' },
  reassign: { title: 'Переназначить механика', message: 'Механик переназначен.' },
  reject: { title: 'Отклонить заявку', message: 'Заявка отклонена.' },
  accept: { title: 'Принять в работу', message: 'Заявка принята в работу.' },
  complete: { title: 'Завершить обслуживание', message: 'Обслуживание завершено.' },
}

function OperationDialog({ item, operation, close, onSuccess }) {
  const selecting = ['assign', 'reassign'].includes(operation)
  const mechanics = useOptions(selecting ? 'mechanics' : null)
  const details = operations[operation]
  function submit(fields) {
    const body = selecting ? { mechanic_id: Number(fields.mechanic_id) } : fields
    return api(endpoint('requests', item.id) + operation + '/', { method: 'POST', body })
  }
  const fields = <MutationForm submit={submit} onSuccess={onSuccess} cancel={close} label={details.title} danger={operation === 'reject'}>
    {selecting && <Field label="Механик"><Select name="mechanic_id" required placeholder="Выберите механика"
      choices={mechanics.data?.filter(person => person.id !== item.assigned_to?.id).map(person => ({
        id: person.id, name: userName(person),
      }))} /></Field>}
    {operation === 'reject' && <Field label="Причина отклонения"><TextArea name="rejection_reason" required /></Field>}
    {operation === 'accept' && <p className="mb-0">Заявка перейдёт в работу, а техника будет отмечена как обслуживаемая.</p>}
    {operation === 'complete' && <>
      <Field label="Описание работ"><TextArea name="work_description" required /></Field>
      <Field label="Результат"><Select name="result" required placeholder="Выберите результат" choices={options(results)} /></Field>
    </>}
  </MutationForm>
  return <Dialog title={details.title} close={close}>{selecting ? <Load result={mechanics}>{data =>
    data.some(person => person.id !== item.assigned_to?.id) ? fields :
      <div className="quiet">Доступных механиков нет. <button className="btn btn-outline-secondary ms-2" onClick={close}>Закрыть</button></div>
  }</Load> : fields}</Dialog>
}

export function RequestCard({ id, user, notify }) {
  const [dialog, setDialog] = useState(null)
  const request = useQuery(endpoint('requests', id))
  const item = request.data
  const equipment = useQuery(item ? endpoint('equipment', item.equipment) : null)
  const type = useQuery(item ? endpoint('maintenance-types', item.maintenance_type) : null)
  const close = () => setDialog(null)
  return <Load result={request}>{data => {
    const edit = canEdit(data, user)
    const admin = user.role === 'Administrator'
    const assigned = user.role === 'Mechanic' && data.assigned_to?.id === user.id
    const available = [
      ...(admin && data.status === 'new' ? ['assign', 'reject'] : []),
      ...(admin && data.status === 'assigned' ? ['reassign'] : []),
      ...(assigned && data.status === 'assigned' ? ['accept'] : []),
      ...(assigned && data.status === 'in_progress' ? ['complete'] : []),
    ]
    return <>
      <PageHeader title={'Заявка №' + id} description={data.title}>
        <a className="btn btn-outline-secondary" href="#/requests">К заявкам</a>
        {edit && <>
          <a className="btn btn-outline-primary" href={'#/requests/' + id + '/edit'}>Редактировать</a>
          <button className="btn btn-outline-danger" onClick={() => setDialog('delete')}>Удалить</button>
        </>}
      </PageHeader>
      <div className="surface detail-panel">
        <div className="section-heading"><h2>Сведения о заявке</h2><Status value={data.status} labels={requestStatuses} /></div>
        <ErrorNotice error={equipment.error} retry={equipment.refresh} />
        <ErrorNotice error={type.error} retry={type.refresh} />
        <Details entries={[
          ['Техника', <a key='equipment' href={'#/equipment/' + data.equipment}>{equipment.data?.name || '№ ' + data.equipment}</a>],
          ['Вид обслуживания', type.data?.name || '№ ' + data.maintenance_type],
          ['Автор', userName(data.created_by)], ['Механик', userName(data.assigned_to)],
          ['Приоритет', <Status key="priority" value={data.priority} labels={priorities} />],
          ['Дата создания', dateTime(data.created_at)], ['Последнее изменение', dateTime(data.updated_at)],
          ['Дата завершения', dateTime(data.completed_at)], ['Описание', data.description],
          ...(data.rejection_reason ? [['Причина отклонения', data.rejection_reason]] : []),
        ]} />
        {available.length > 0 && <div className="form-actions operation-buttons">
          {available.map(name => <button key={name}
            className={'btn ' + (name === 'reject' ? 'btn-outline-danger' : 'btn-primary')}
            onClick={() => setDialog(name)}>{operations[name].title}</button>)}
        </div>}
      </div>
      {data.record && <section className="surface detail-panel content-section">
        <h2>Выполненные работы</h2>
        <Details entries={[
          ['Исполнитель', userName(data.record.performed_by)], ['Дата выполнения', dateTime(data.record.performed_at)],
          ['Результат', <Status key="result" value={data.record.result} labels={results} />], ['Описание работ', data.record.work_description],
        ]} />
      </section>}
      {dialog === 'delete' && <DeleteDialog title="Удалить заявку?" text={'Будет удалена новая заявка №' + id + '.'}
        close={close} remove={() => api(endpoint('requests', id), { method: 'DELETE' })}
        onSuccess={() => { notify('Заявка удалена.'); go('/requests') }} />}
      {operations[dialog] && <OperationDialog item={data} operation={dialog} close={close}
        onSuccess={() => {
          notify(operations[dialog].message)
          close()
          request.refresh()
        }} />}
    </>
  }}</Load>
}
