import { useEffect, useId, useMemo, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { ArrowDown, ArrowDownUp, ArrowLeft, ArrowRight, ArrowUp, Check, ChevronLeft, ChevronRight, CircleAlert, Inbox, Search, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { UseQueryResult } from '@tanstack/react-query'
import { flexRender, getCoreRowModel, useReactTable, type ColumnDef } from '@tanstack/react-table'
import { label, type Data, type Page } from './api'

export function Brand() {
  return <div className="brand"><img src="/medishare.svg" width={35} height={35} alt=""/><strong>MediShare</strong></div>
}
export function Head({ eyebrow, title, description, actions }: {eyebrow: string; title: string; description: string; actions?: ReactNode}) {
  return <div className="page-head"><div>{/(?:#| · |Batch )/.test(eyebrow) && <p className="record-context">{eyebrow}</p>}<h1>{title}</h1><p className="subtitle">{description}</p></div>{actions && <div className="actions">{actions}</div>}</div>
}
export function Panel({ title, subtitle, side, children, className = '', variant = title ? 'section' : 'register' }: {title?: string; subtitle?: string; side?: ReactNode; children: ReactNode; className?: string; variant?: 'section' | 'register' | 'form' | 'inspector'}) {
  const titleId = useId()
  return <section aria-labelledby={title ? titleId : undefined} className={`panel panel-${variant} ${className}`}>{title && <div className="panel-head"><div><h2 id={titleId}>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{side}</div>}{children}</section>
}
export function Badge({ value }: {value: unknown}) {
  const text = String(value ?? 'UNKNOWN')
  const tone = /^(PASS|VERIFIED|HEALTHY|RECEIVED|FULFILLED|APPROVED|CLEAR|INTACT|STANDARD)$/.test(text) ? 'green'
    : /^(FAIL|EXPIRED|REJECTED|DAMAGED|RECALLED|SUSPENDED|FAILED|PROHIBITED|EXCEPTION)$/.test(text) ? 'red'
    : /^(CRITICAL|EXPIRING_SOON|UNKNOWN_HOLD|PENDING|PENDING_APPROVAL|CLARIFICATION|EVIDENCE_REQUIRED)$/.test(text) ? 'amber' : 'slate'
  return <span className={'badge ' + tone}><i/>{text === 'UNKNOWN_HOLD' ? 'On hold' : label(text)}</span>
}
export function DataState<T>({ query, children }: {query: UseQueryResult<T, Error>; children: (value: T) => ReactNode}) {
  if (query.isPending) return <div className="loading" role="status" aria-label="Loading"><span>Loading records…</span><div/><div/></div>
  if (query.isError) return <div className="state" role="alert"><CircleAlert size={24}/><h3>Unable to load</h3><p>{query.error.message}</p><button className="btn" onClick={() => void query.refetch()}>Try again</button></div>
  return children(query.data)
}
export function Empty({ title = 'No records to show', text = 'Records will appear here when they are available.' }: {title?: string; text?: string}) {
  return <div className="state"><Inbox size={24}/><h3>{title}</h3><p>{text}</p></div>
}
export type Column = { name: string; render: (row: Data) => ReactNode; align?: 'end'; sort?: {key:string; direction:'ascending' | 'descending'} }
export function Table({ rows, columns, empty, order }: {rows: Data[]; columns: Column[]; empty?: string; order?: {value?:string; onChange:(key:string)=>void}}) {
  const definition = useMemo<ColumnDef<Data>[]>(() => columns.map(column => ({
    id: column.name, header: column.name, cell: info => column.render(info.row.original),
  })), [columns])
  const table = useReactTable({ data:rows, columns:definition, getCoreRowModel:getCoreRowModel(),
    getRowId: (row,index) => String(row.id ?? index) })
  const viewport = useRef<HTMLDivElement>(null)
  const [scrollable,setScrollable] = useState(false)
  useEffect(() => {
    const area = viewport.current
    if (!area || typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(() => setScrollable(area.scrollWidth > area.clientWidth + 1))
    observer.observe(area)
    if (area.firstElementChild) observer.observe(area.firstElementChild)
    return () => observer.disconnect()
  }, [rows.length])
  if (!rows.length) return <Empty text={empty}/>
  const specs = new Map(columns.map(column => [column.name,column]))
  return <div ref={viewport} className="table-scroll" tabIndex={scrollable ? 0 : undefined} role={scrollable ? 'region' : undefined}
    aria-label={scrollable ? 'Horizontally scrollable table' : undefined}><table><thead>{table.getHeaderGroups().map(group =>
    <tr key={group.id}>{group.headers.map(header => {
      const spec = specs.get(header.column.id)
      const sort = spec?.sort
      const direction = sort?.key === order?.value ? sort?.direction : undefined
      const Icon = direction === 'ascending' ? ArrowUp : direction === 'descending' ? ArrowDown : ArrowDownUp
      return <th scope="col" key={header.id} data-align={spec?.align} aria-sort={direction}>{sort && order ?
        <button className="column-sort" onClick={() => order.onChange(sort.key)}>{spec.name}<Icon size={13}/></button> :
        flexRender(header.column.columnDef.header,header.getContext())}</th>
    })}</tr>
  )}</thead><tbody>{table.getRowModel().rows.map(row =>
    <tr key={row.id}>{row.getVisibleCells().map(cell => <td key={cell.id} data-align={specs.get(cell.column.id)?.align}>{flexRender(cell.column.columnDef.cell,cell.getContext())}</td>)}</tr>
  )}</tbody></table></div>
}
export function RowLink({ to, children, detail }: {to: string; children: ReactNode; detail?: ReactNode}) {
  return <Link className="row-link" to={to}>{children}{detail && <small>{detail}</small>}</Link>
}
export function MoreLink({ to, children }: {to: string; children: ReactNode}) {
  return <Link className="more-link" to={to}>{children}<ArrowRight size={15}/></Link>
}
export function Back({to, children}: {to: string; children: ReactNode}) {
  return <Link className="back" to={to}><ArrowLeft size={17}/>{children}</Link>
}
export function useFilters(initial: Record<string, string> = {}) {
  const [filters, setFilters] = useState<Record<string, string>>({...initial, page: '1'})
  const set = (key: string, value: string) => setFilters(current => ({...current, [key]: value, ...(key === 'page' ? {} : {page: '1'})}))
  const query = new URLSearchParams(Object.entries(filters).filter(([, value]) => value !== ''))
  return {filters, set, query: '?' + query.toString()}
}
export function Searchbox({value, onChange, placeholder = 'Search records'}: {value?: string; onChange: (value: string) => void; placeholder?: string}) {
  return <label className="search"><Search size={17}/><input aria-label={placeholder} placeholder={placeholder} value={value ?? ''} onChange={e => onChange(e.target.value)}/></label>
}
export function Paging({ data, onPage }: {data: Page<unknown>; onPage: (page: string) => void}) {
  const from = data.total ? (data.page - 1) * data.limit + 1 : 0
  return <div className="pagination"><span>{from}–{Math.min(data.page * data.limit, data.total)} of {data.total}</span><div><button className="icon-btn" aria-label="Previous page" disabled={data.page <= 1} onClick={() => onPage(String(data.page - 1))}><ChevronLeft size={18}/></button><button className="icon-btn" aria-label="Next page" disabled={data.page * data.limit >= data.total} onClick={() => onPage(String(data.page + 1))}><ChevronRight size={18}/></button></div></div>
}
export interface FieldSpec { key: string; label: string; type?: string; options?: string[]; required?: boolean; min?: number; max?: number; fallback?: string | number; readOnly?: boolean }
export function Fields({ specs, data = {} }: {specs: FieldSpec[]; data?: Data}) {
  return <div className="form-grid">{specs.map(spec => {
    const value = String(data[spec.key] ?? spec.fallback ?? '')
    return <label className={'field ' + (spec.type === 'textarea' ? 'wide' : '')} key={spec.key}>
      <span>{spec.label}{spec.required && <i aria-hidden="true"> *</i>}</span>
      {spec.options ? <select name={spec.key} required={spec.required} defaultValue={value}><option value="">Select</option>{spec.options.map(option => <option key={option} value={option}>{label(option)}</option>)}</select>
        : spec.type === 'textarea' ? <textarea name={spec.key} rows={3} defaultValue={value} required={spec.required} maxLength={1500}/>
        : <input name={spec.key} type={spec.type ?? 'text'} required={spec.required} defaultValue={value} min={spec.min} max={spec.max} maxLength={160} readOnly={spec.readOnly}/>}
    </label>
  })}</div>
}
export function FieldGroup({title, children}: {title: string; children: ReactNode}) {
  return <fieldset className="field-group"><legend>{title}</legend>{children}</fieldset>
}
export function values(form: HTMLFormElement, specs: FieldSpec[]) {
  const formData = new FormData(form)
  return Object.fromEntries(specs.map(spec => {
    const value = String(formData.get(spec.key) ?? '')
    return [spec.key, spec.type === 'number' ? (value === '' ? null : Number(value)) : spec.type === 'date' ? value || null : value]
  }))
}
export function Confirm({title, text, action, reason, onConfirm, onClose, busy}: {title: string; text: string; action: string; reason?: boolean; onConfirm: (notes: string) => void; onClose: () => void; busy?: boolean}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  const textId = useId()
  useEffect(() => { dialog.current?.showModal() }, [])
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onConfirm(String(new FormData(event.currentTarget).get('notes') ?? ''))
  }
  return <dialog ref={dialog} onCancel={onClose} className="dialog" aria-labelledby={titleId} aria-describedby={textId}><form onSubmit={submit}><div className="dialog-head"><h2 id={titleId}>{title}</h2><button type="button" className="icon-btn" aria-label="Close" onClick={onClose}><X size={19}/></button></div>
    <p id={textId}>{text}</p>{reason && <label className="field"><span>Reason</span><textarea required name="notes" rows={3} maxLength={1500}/></label>}
    <div className="actions"><button type="button" className="btn" onClick={onClose}>Back</button><button className="btn primary" disabled={busy}><Check size={16}/>{action}</button></div>
  </form></dialog>
}
export function ResearchNotice() {
  return <div className="notice"><CircleAlert size={17}/><div><strong>Research prototype</strong><p>Use synthetic organizations and stock. Eligibility reflects the configured workflow rules. Clinical use and real-world transfers are outside this prototype’s scope.</p></div></div>
}
