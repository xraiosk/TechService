import { cloneElement, useEffect, useId, useRef, useState } from 'react'
import { fieldLabels } from '../labels'
import { useAction } from '../state'

export function PageHeader({ title, description, children }) {
  return <header className="page-heading">
    <div><h1>{title}</h1>{description && <p>{description}</p>}</div>
    {children && <div className="page-actions">{children}</div>}
  </header>
}

export function Status({ value, labels }) {
  return <span className={'state state-' + value}>{labels[value] || value || '—'}</span>
}

export function ErrorNotice({ error, retry }) {
  if (!error) return null
  const fields = error.fields && !Array.isArray(error.fields) ? Object.entries(error.fields) : []
  const headline = {
    authentication_required: 'Сессия завершилась.',
    role_forbidden: 'Недостаточно прав.',
    csrf_failed: 'Запрос не прошёл проверку CSRF. Обновите страницу и повторите действие.',
    not_found: 'Запись не найдена или больше недоступна.',
  }
  return <div className="alert alert-danger" role="alert">
    {headline[error.code] || error.message || 'Не удалось выполнить операцию.'}
    {fields.length > 0 && <ul className="mb-0 mt-2">
      {fields.map(([name, messages]) => <li key={name}>
        {fieldLabels[name] ? fieldLabels[name] + ' — ' : ''}{Array.isArray(messages) ? messages.join(' ') : String(messages)}
      </li>)}
    </ul>}
    {retry && <button className="btn btn-sm btn-outline-danger mt-2" onClick={retry}>Повторить запрос</button>}
  </div>
}

export function Load({ result, children }) {
  if (result.loading) return <div className="surface quiet" role="status">Загрузка…</div>
  if (result.error) return <ErrorNotice error={result.error} retry={result.refresh} />
  return result.data === undefined ? null : children(result.data)
}

export function Table({ columns, rows, empty = 'Записей нет.', label }) {
  const tableRegion = useRef(null)
  const hintId = useId()
  const [overflow, setOverflow] = useState(false)
  useEffect(() => {
    const node = tableRegion.current
    if (!node) return
    const measure = () => setOverflow(node.scrollWidth > node.clientWidth)
    const observer = new ResizeObserver(measure)
    observer.observe(node)
    observer.observe(node.firstElementChild)
    measure()
    return () => observer.disconnect()
  }, [rows.length])
  if (!rows.length) return <div className="surface quiet">{empty}</div>
  return <>
    {overflow && <p className="table-hint" id={hintId}>Прокрутите таблицу вправо, чтобы увидеть остальные столбцы.</p>}
    <div ref={tableRegion} className="table-responsive surface" tabIndex={overflow ? 0 : undefined}
      role="region" aria-label={label || 'Таблица данных'} aria-describedby={overflow ? hintId : undefined}>
    <table className="table table-hover align-middle result-table mb-0">
      <thead><tr>{columns.map(column => <th key={column.name} scope="col">{column.name}</th>)}</tr></thead>
      <tbody>{rows.map(row => <tr key={row.id}>{columns.map(column =>
        <td key={column.name} className={column.className}>{column.render(row)}</td>
      )}</tr>)}</tbody>
    </table>
    </div>
  </>
}

export function Pager({ list, data }) {
  const id = useId()
  return <nav className="pagination-bar" aria-label="Страницы списка">
    <span>Всего: <strong>{data.count}</strong></span>
    <div className="pagination-controls">
      <label htmlFor={id}>На странице</label>
      <select id={id} className="form-select form-select-sm" value={list.size} onChange={event => list.resize(Number(event.target.value))}>
        {[5, 10, 20, 50].map(size => <option key={size}>{size}</option>)}
      </select>
      <button className="btn btn-sm btn-outline-secondary" disabled={!data.previous} onClick={() => list.setPage(list.page - 1)}>Назад</button>
      <span className="text-nowrap" aria-current="page">{list.page} / {Math.max(1, Math.ceil(data.count / list.size))}</span>
      <button className="btn btn-sm btn-outline-secondary" disabled={!data.next} onClick={() => list.setPage(list.page + 1)}>Вперёд</button>
    </div>
  </nav>
}

export function Field({ label, children }) {
  const id = useId()
  return <div className="field"><label htmlFor={id}>{label}</label>{cloneElement(children, { id })}</div>
}

export function Select({ choices = [], placeholder, defaultValue = '', onChange, ...props }) {
  const ref = useRef(null)
  const [selection, setSelection] = useState(String(defaultValue))
  useEffect(() => {
    const form = ref.current?.form
    const reset = () => setSelection(String(defaultValue))
    form?.addEventListener('reset', reset)
    return () => form?.removeEventListener('reset', reset)
  }, [defaultValue])
  const label = choices.find(item => String(item.id) === selection)?.name || placeholder
  return <div className="field-select">
    <select ref={ref} className="form-select" defaultValue={defaultValue} {...props} onChange={event => {
      setSelection(event.currentTarget.value)
      onChange?.(event)
    }}>
      {placeholder !== undefined && <option value="">{placeholder}</option>}
      {choices.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
    </select>
    <span className="select-caption" aria-hidden="true">{label}</span>
  </div>
}

export function Input(props) {
  return <input className="form-control" {...props} />
}

export function TextArea(props) {
  return <textarea className="form-control" rows={3} {...props} />
}

function dataFrom(event) {
  return Object.fromEntries(new FormData(event.currentTarget))
}

export function Filters({ list, children, normalize = values => values, initial = {} }) {
  return <form className="surface filters" onSubmit={event => {
    event.preventDefault()
    list.apply(normalize(dataFrom(event)))
  }} onReset={() => list.apply(normalize(initial))}>
    <div className="filter-fields">{children}</div>
    <div className="filter-buttons">
      <button className="btn btn-primary" type="submit">Применить</button>
      <button className="btn btn-outline-secondary" type="reset">Сбросить</button>
    </div>
  </form>
}

export function ListResult({ list, columns, label, empty }) {
  return <Load result={list}>{data => <>
    <Table columns={columns} rows={data.results} empty={empty} label={label} />
    <Pager list={list} data={data} />
  </>}</Load>
}

export function Details({ entries }) {
  return <dl className="details">
    {entries.map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value || '—'}</dd></div>)}
  </dl>
}

export function MutationForm({ children, submit, onSuccess, cancel, label = 'Сохранить', danger = false }) {
  const action = useAction()
  return <form onSubmit={event => {
    event.preventDefault()
    const values = dataFrom(event)
    action.run(() => submit(values), onSuccess)
  }}>
    <ErrorNotice error={action.error} />
    <fieldset disabled={action.busy} className="form-stack">
      {children}
      <div className="form-actions">
        <button className={'btn ' + (danger ? 'btn-danger' : 'btn-primary')} type="submit">
          {action.busy ? 'Отправка…' : label}
        </button>
        {cancel && <button type="button" className="btn btn-outline-secondary" onClick={cancel}>Отмена</button>}
      </div>
    </fieldset>
  </form>
}

export function Dialog({ title, close, children }) {
  const ref = useRef()
  const id = useId()
  useEffect(() => {
    const dialog = ref.current
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return <dialog ref={ref} className="dialog-panel" aria-labelledby={id} onCancel={event => {
    event.preventDefault()
    if (!ref.current.querySelector('fieldset:disabled')) close()
  }}>
    <h2 id={id}>{title}</h2>
    {children}
  </dialog>
}

export function DeleteDialog({ title, text, close, remove, onSuccess }) {
  return <Dialog title={title} close={close}>
    <MutationForm submit={remove} onSuccess={onSuccess} cancel={close} label="Удалить" danger>
      <p className="mb-0">{text}</p>
    </MutationForm>
  </Dialog>
}
