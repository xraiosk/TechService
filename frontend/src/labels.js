export const equipmentStatuses = {
  operational: 'Исправна',
  needs_service: 'Требует обслуживания',
  in_service: 'На обслуживании',
}

export const requestStatuses = {
  new: 'Новая',
  assigned: 'Назначена',
  in_progress: 'В работе',
  completed: 'Выполнена',
  rejected: 'Отклонена',
}

export const priorities = { low: 'Низкий', normal: 'Обычный', high: 'Высокий' }

export const results = {
  restored: 'Работоспособность восстановлена',
  needs_service: 'Требуется дополнительное обслуживание',
}

export const roles = { Employee: 'Сотрудник', Mechanic: 'Механик', Administrator: 'Администратор' }

export const fieldLabels = {
  username: 'Логин', password: 'Пароль', name: 'Название', title: 'Название заявки',
  description: 'Описание', inventory_number: 'Инвентарный номер', manufacturer: 'Производитель',
  model: 'Модель', year: 'Год выпуска', category: 'Категория', status: 'Статус',
  equipment: 'Техника', maintenance_type: 'Вид обслуживания', priority: 'Приоритет',
  mechanic_id: 'Механик', rejection_reason: 'Причина отклонения', work_description: 'Описание работ',
  result: 'Результат', performed_to: 'Конец периода', performed_from: 'Начало периода',
}

const russianDate = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'medium', timeStyle: 'short' })

export function dateTime(value) {
  return value ? russianDate.format(new Date(value)) : '—'
}

export function userName(user) {
  return user?.display_name || user?.username || '—'
}

export function machineChoices(machines = []) {
  return machines.map(item => ({ id: item.id, name: item.name + ' · ' + item.inventory_number }))
}

export function options(labels) {
  return Object.entries(labels).map(([id, name]) => ({ id, name }))
}
