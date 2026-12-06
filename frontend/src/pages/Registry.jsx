import { useState } from 'react'
import { api, endpoint } from '../api/client'
import { machineChoices, options, results } from '../labels'
import { useList, useNames, useOptions, useRecordMachines } from '../state'
import { Paged, RecordTable } from '../components/tables'
import {
  DeleteDialog, Dialog, ErrorNotice, Field, Filters, Input, ListResult, Load,
  MutationForm, PageHeader, Select, TextArea,
} from '../components/ui'

function historyFilters(values) {
  const since = values.performed_from
  const until = values.performed_to
  return {
    ...values,
    performed_from: since ? new Date(since + 'T00:00:00').toISOString() : '',
    performed_to: until ? new Date(until + 'T23:59:59.999').toISOString() : '',
  }
}

export function History() {
  const equipment = useOptions('equipment')
  const list = useList('maintenance-records')
  const linked = useRecordMachines(list.data?.results)
  const machines = useNames(equipment)
  return <>
    <PageHeader title="История обслуживания" description="Записи о выполненных работах" />
    <ErrorNotice error={equipment.error} retry={equipment.refresh} />
    <ErrorNotice error={linked.error} retry={linked.refresh} />
    <Filters list={list} normalize={historyFilters}>
      <Field label="Техника"><Select name="equipment" choices={machineChoices(equipment.data)} placeholder="Вся техника" /></Field>
      <Field label="Результат"><Select name="result" choices={options(results)} placeholder="Все результаты" /></Field>
      <Field label="Дата с"><Input name="performed_from" type="date" /></Field>
      <Field label="Дата по"><Input name="performed_to" type="date" /></Field>
      <Field label="Сортировка"><Select name="ordering" placeholder="Сначала новые" choices={[
        { id: 'performed_at', name: 'Сначала старые' }, { id: 'result', name: 'По результату' },
      ]} /></Field>
    </Filters>
    <Load result={list}>{data => <Paged list={list} data={data}>
      <RecordTable rows={data.results} machines={machines} requestMachines={linked.data} />
    </Paged>}</Load>
  </>
}

const references = {
  'equipment-categories': { title: 'Категории техники', single: 'категорию' },
  'maintenance-types': { title: 'Виды обслуживания', single: 'вид обслуживания' },
}

function ReferencePage({ resource, notify }) {
  const [dialog, setDialog] = useState(null)
  const list = useList(resource)
  const close = () => setDialog(null)
  const { title, single } = references[resource]
  const item = dialog?.item
  const columns = [
    { name: 'Название', render: row => <strong className="table-name">{row.name}</strong> },
    { name: 'Описание', render: row => row.description || '—' },
    { name: 'Действия', render: row => <div className="inline-buttons">
      <button className="btn btn-sm btn-outline-primary" onClick={() => setDialog({ mode: 'edit', item: row })}>Редактировать</button>
      <button className="btn btn-sm btn-outline-danger" onClick={() => setDialog({ mode: 'delete', item: row })}>Удалить</button>
    </div> },
  ]
  return <>
    <div className="section-heading reference-heading"><h2>{title}</h2>
      <button className="btn btn-primary" onClick={() => setDialog({ mode: 'create' })}>{'Добавить ' + single}</button>
    </div>
    <Filters list={list}>
      <Field label="Поиск по названию"><Input name="search" type="search" /></Field>
    </Filters>
    <ListResult list={list} columns={columns} label={title} />
    {dialog?.mode === 'delete' && <DeleteDialog title={'Удалить ' + single + '?'} text={'Запись «' + item.name + '» будет удалена.'}
      close={close} remove={() => api(endpoint(resource, item.id), { method: 'DELETE' })}
      onSuccess={() => { close(); notify('Запись удалена.'); list.afterDelete() }} />}
    {dialog && dialog.mode !== 'delete' && <Dialog title={(item ? 'Редактировать ' : 'Добавить ') + single} close={close}>
      <MutationForm submit={body => api(endpoint(resource, item?.id), { method: item ? 'PATCH' : 'POST', body })}
        cancel={close} onSuccess={() => { close(); notify('Справочник обновлён.'); list.refresh() }}>
        <Field label="Название"><Input name="name" required maxLength={100} defaultValue={item?.name} /></Field>
        <Field label="Описание"><TextArea name="description" defaultValue={item?.description} /></Field>
      </MutationForm>
    </Dialog>}
  </>
}

export function References({ resource, notify }) {
  return <>
    <PageHeader title="Справочники" />
    <nav className="reference-tabs" aria-label="Справочники">
      {Object.entries(references).map(([key, info]) => <a key={key} href={'#/references/' + key}
        aria-current={key === resource ? 'page' : undefined}>{info.title}</a>)}
    </nav>
    <ReferencePage key={resource} resource={resource} notify={notify} />
  </>
}
