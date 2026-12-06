import { api, endpoint } from '../api/client'
import { equipmentStatuses, options } from '../labels'
import { go, useList, useNames, useOptions, useQuery } from '../state'
import { Paged, RecordTable, RequestTable } from '../components/tables'
import {
  DeleteDialog, Details, ErrorNotice, Field, Filters, Input, ListResult, Load, MutationForm,
  PageHeader, Select, Status, TextArea,
} from '../components/ui'
import { useState } from 'react'

export function EquipmentList({ admin }) {
  const categories = useOptions('equipment-categories')
  const names = useNames(categories)
  const list = useList('equipment')
  const columns = [
    { name: 'Техника', render: row => <a className="row-link" href={'#/equipment/' + row.id}>{row.name}</a> },
    { name: 'Модель', render: row => row.model },
    { name: 'Категория', render: row => names[row.category] || '№ ' + row.category },
    { name: 'Инв. номер', className: 'text-nowrap', render: row => row.inventory_number },
    { name: 'Производитель', render: row => row.manufacturer },
    { name: 'Год', render: row => row.year },
    { name: 'Состояние', render: row => <Status value={row.status} labels={equipmentStatuses} /> },
  ]
  return <>
    <PageHeader title="Техника" description="Каталог сельскохозяйственной техники">
      {admin && <a className="btn btn-primary" href="#/equipment/new">Добавить технику</a>}
    </PageHeader>
    <ErrorNotice error={categories.error} retry={categories.refresh} />
    <Filters list={list}>
      <Field label="Поиск"><Input name="search" type="search" placeholder="Название, модель или номер" /></Field>
      <Field label="Категория"><Select name="category" choices={categories.data} placeholder="Все категории" /></Field>
      <Field label="Состояние"><Select name="status" choices={options(equipmentStatuses)} placeholder="Все состояния" /></Field>
      <Field label="Сортировка"><Select name="ordering" placeholder="По названию" choices={[
        { id: 'inventory_number', name: 'Инвентарный номер' }, { id: '-year', name: 'Сначала новые' },
        { id: 'year', name: 'Сначала старые' }, { id: 'status', name: 'По состоянию' },
      ]} /></Field>
    </Filters>
    <ListResult list={list} columns={columns} label="Каталог техники" empty="Техника по этим условиям не найдена." />
  </>
}

export function EquipmentCard({ id, user, notify }) {
  const [remove, setRemove] = useState(false)
  const equipment = useQuery(endpoint('equipment', id))
  const categories = useOptions('equipment-categories')
  const categoryNames = useNames(categories)
  const types = useOptions('maintenance-types')
  const typeNames = useNames(types)
  const requests = useList('requests', { equipment: id })
  const history = useList('maintenance-records', { equipment: id })
  return <Load result={equipment}>{item => <>
    <PageHeader title={item.name} description={'Инвентарный номер · ' + item.inventory_number}>
      <a className="btn btn-outline-secondary" href="#/equipment">В каталог</a>
      {user.role !== 'Mechanic' && <a className="btn btn-primary" href={'#/requests/new?equipment=' + id}>Создать заявку</a>}
      {user.role === 'Administrator' && <>
        <a className="btn btn-outline-primary" href={'#/equipment/' + id + '/edit'}>Редактировать</a>
        <button className="btn btn-outline-danger" onClick={() => setRemove(true)}>Удалить</button>
      </>}
    </PageHeader>
    <section className="surface detail-panel">
      <h2>Инвентарная карточка</h2>
      <ErrorNotice error={categories.error} retry={categories.refresh} />
      <Details entries={[
        ['Модель', item.model], ['Категория', categoryNames[item.category] || '№ ' + item.category],
        ['Производитель', item.manufacturer], ['Год выпуска', item.year],
        ['Состояние', <Status key="status" value={item.status} labels={equipmentStatuses} />],
        ['Описание', item.description],
      ]} />
    </section>
    <section className="content-section">
      <h2>Доступные заявки</h2>
      <ErrorNotice error={types.error} retry={types.refresh} />
      <Load result={requests}>{data => <Paged list={requests} data={data}>
        <RequestTable rows={data.results} machines={{ [id]: item.name }} types={typeNames} />
      </Paged>}</Load>
    </section>
    <section className="content-section">
      <h2>История обслуживания</h2>
      <Load result={history}>{data => <Paged list={history} data={data}>
        <RecordTable rows={data.results} machineId={id} machines={{ [id]: item.name }} />
      </Paged>}</Load>
    </section>
    {remove && <DeleteDialog title="Удалить технику?" text={'Будет удалена карточка «' + item.name + '».'}
      close={() => setRemove(false)} remove={() => api(endpoint('equipment', id), { method: 'DELETE' })}
      onSuccess={() => { notify('Техника удалена.'); go('/equipment') }} />}
  </>}</Load>
}

export function EquipmentForm({ id, notify }) {
  const equipment = useQuery(id ? endpoint('equipment', id) : null)
  const categories = useOptions('equipment-categories')
  const back = id ? '/equipment/' + id : '/equipment'
  const item = equipment.data || {}
  function save(values) {
    const { status, ...fields } = values
    return api(endpoint('equipment', id), {
      method: id ? 'PATCH' : 'POST',
      body: { ...fields, category: Number(fields.category), year: Number(fields.year), ...(id && status && { status }) },
    })
  }
  return <>
    <PageHeader title={id ? 'Редактировать технику' : 'Добавить технику'}>
      <a className="btn btn-outline-secondary" href={'#' + back}>Назад</a>
    </PageHeader>
    <Load result={id && !equipment.data ? equipment : categories}>{() =>
      <div className="surface detail-panel form-panel">
        <MutationForm submit={save} cancel={() => go(back)} onSuccess={saved => {
          notify(id ? 'Карточка сохранена.' : 'Техника добавлена.')
          go('/equipment/' + saved.id)
        }}>
          <div className="form-grid">
            <Field label="Название"><Input name="name" required maxLength={150} defaultValue={item.name} /></Field>
            <Field label="Модель"><Input name="model" required maxLength={100} defaultValue={item.model} /></Field>
            <Field label="Категория"><Select name="category" required choices={categories.data} defaultValue={item.category || ''} placeholder="Выберите категорию" /></Field>
            <Field label="Инвентарный номер"><Input name="inventory_number" required maxLength={50} defaultValue={item.inventory_number} /></Field>
            <Field label="Производитель"><Input name="manufacturer" required maxLength={120} defaultValue={item.manufacturer} /></Field>
            <Field label="Год выпуска"><Input name="year" type="number" min={1900} max={new Date().getFullYear()} required defaultValue={item.year} /></Field>
            {id && <Field label="Изменить состояние"><Select name="status" placeholder="Оставить текущее" choices={options({
              operational: equipmentStatuses.operational, needs_service: equipmentStatuses.needs_service,
            })} /></Field>}
          </div>
          <Field label="Описание"><TextArea name="description" defaultValue={item.description} /></Field>
        </MutationForm>
      </div>
    }</Load>
  </>
}
