import { useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { Archive, CalendarClock, Download, Plus, RefreshCw, RotateCw, ScanLine, Upload, ZoomIn } from 'lucide-react'
import { dateLabel, endpoint, label, number, useData, useWrite, type Data, type Page, type User } from './api'
import { Badge, Back, Confirm, DataState, Empty, FieldGroup, Fields, Head, Panel, Paging, ResearchNotice, RowLink, Searchbox, Table, useFilters, values, type Column, type FieldSpec } from './ui'
import { ExpiryChart, expiryColumns } from './dashboard'

const batchStatuses = ['DRAFT', 'PENDING', 'VERIFIED', 'REJECTED', 'CLARIFICATION', 'EVIDENCE_REQUIRED']
const bands = ['EXPIRED', 'CRITICAL', 'EXPIRING_SOON', 'MONITOR', 'HEALTHY', 'UNKNOWN']
const batchColumns: Column[] = [
  {name: 'Medicine / batch', sort:{key:'medicine',direction:'ascending'}, render: (row: Data) => <RowLink to={`/inventory/${row.id}`} detail={String(row.batch_number)}>{String(row.medicine)}</RowLink>},
  {name: 'Strength / form', render: (row: Data) => `${row.strength} · ${label(row.form)}`},
  {name: 'Expiry', sort:{key:'expiry',direction:'ascending'}, render: (row: Data) => dateLabel(row.expiry)},
  {name: 'On hand', align:'end', sort:{key:'quantity',direction:'descending'}, render: (row: Data) => <>{number(row.quantity)} <small>{label(row.unit)}</small><small className="stock-available">{number(row.free)} available</small></>},
  {name: 'Verification', render: (row: Data) => <Badge value={row.status}/>},
  {name: 'Eligibility', render: (row: Data) => <Badge value={row.eligibility}/>},
]
const queryString = (params: URLSearchParams, key: string) => params.get(key) ?? ''
export function Inventory({user}: {user: User}) {
  const [params] = useSearchParams()
  const filter = useFilters({status: queryString(params, 'status')})
  const query = useData<Page<Data>>('/medicines' + filter.query)
  return <>
    <Head eyebrow="Operations" title="Medicine inventory" description="Manage batches, evidence and current stock across your accessible organizations."
      actions={<><a className="btn" href={endpoint + '/medicines/export' + filter.query}><Download size={17}/>Export CSV</a>{user.role === 'DONOR' && <Link to="/inventory/new" className="btn primary"><Plus size={17}/>Add batch</Link>}</>}/>
    <Panel><div className="toolbar"><Searchbox value={filter.filters.q} onChange={value => filter.set('q', value)} placeholder="Search medicine or batch"/>
      <select aria-label="Verification status" value={filter.filters.status ?? ''} onChange={e => filter.set('status', e.target.value)}><option value="">All verification statuses</option>{batchStatuses.map(state => <option key={state} value={state}>{label(state)}</option>)}</select>
      <select aria-label="Sort inventory" value={filter.filters.sort ?? ''} onChange={e => filter.set('sort', e.target.value)}><option value="">Newest intake</option><option value="expiry">Earliest expiry</option><option value="quantity">Largest on-hand quantity</option><option value="medicine">Medicine name</option></select></div>
      <DataState query={query}>{data => <><Table rows={data.items} columns={batchColumns} order={{value:filter.filters.sort,onChange:sort => filter.set('sort',sort)}}
        empty={filter.filters.q || filter.filters.status ? 'Change the search or verification status to find more batches.' : 'Batches will appear here when stock is registered.'}/><Paging data={data} onPage={page => filter.set('page', page)}/></>}</DataState>
    </Panel>
  </>
}

export const identityFields: FieldSpec[] = [
  {key:'name', label:'Medicine name', required:true}, {key:'strength', label:'Strength', required:true},
  {key:'form', label:'Dosage form', required:true, options:['Tablet','Capsule','Solution','Powder','Cream','Injection','Other']},
  {key:'unit', label:'Quantity unit', required:true, options:['Strip','Bottle','Box','Sachet','Vial','Tablet','Pack']},
]
const batchFields: FieldSpec[] = [...identityFields,
  {key:'batch_number',label:'Batch number',required:true}, {key:'quantity',label:'Quantity',type:'number',required:true,min:1,max:1_000_000},
  {key:'generic_name',label:'Generic name'}, {key:'manufacturer',label:'Manufacturer'},
  {key:'manufactured',label:'Manufacturing date',type:'date'}, {key:'expiry',label:'Normalized expiry date',type:'date'},
  {key:'original_expiry',label:'Printed expiry text'}, {key:'expiry_precision',label:'Expiry precision',options:['UNKNOWN','DAY','MONTH'],required:true,fallback:'UNKNOWN'},
  {key:'storage_declaration',label:'Storage declaration',type:'textarea'},
]
function normalizedBatch(row: Data) {
  return {...row, name: row.medicine ?? row.name, form: label(row.form ?? ''), unit: label(row.unit ?? '')}
}
function BatchForm({initial = {}, edit = false, id}: {initial?: Data; edit?: boolean; id?: string}) {
  const navigate = useNavigate()
  const write = useWrite<Data>(edit ? 'Batch updated' : 'Batch saved')
  const [error, setError] = useState('')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    try {
      const row = await write.mutateAsync({path: edit ? `/medicines/${id}` : '/medicines', method: edit ? 'PATCH' : 'POST',
        body: {...values(event.currentTarget, batchFields), extraction_id: initial.extraction_id ?? null}})
      navigate(`/inventory/${row.id}`)
    } catch (err) { setError((err as Error).message) }
  }
  const batch = normalizedBatch(initial)
  return <Panel title="Batch information" className="editing-panel" variant="form">
    <form className="form" onSubmit={submit}>
      {Boolean(initial.extraction_id) && <p className="inline-note evidence-tag"><ScanLine size={15}/>OCR evidence #{String(initial.extraction_id)} will be preserved with this batch.</p>}
      <FieldGroup title="Medicine and stock"><Fields specs={batchFields.slice(0,8)} data={batch}/></FieldGroup>
      <FieldGroup title="Printed evidence and storage">
        <p className="field-hint">Use the last day of the printed month for month-only expiry. A reviewer must confirm it.</p>
        <Fields specs={batchFields.slice(8)} data={batch}/>
      </FieldGroup>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="actions end"><Link className="btn" to={edit ? `/inventory/${id}` : '/inventory'}>Cancel</Link><button className="btn primary" disabled={write.isPending}>{edit ? 'Save changes' : 'Save batch'}</button></div>
    </form>
  </Panel>
}
export function BatchEntry({edit = false}: {edit?: boolean}) {
  const {id} = useParams()
  const state = useLocation().state as Data | null
  const query = useData<Data>(`/medicines/${id}`, edit)
  return <><Back to={edit ? `/inventory/${id}` : '/inventory'}>Inventory</Back>
    <Head eyebrow="Operations" title={edit ? 'Edit batch' : 'Add medicine batch'} description="Record package fields and declare storage for authorized verification."
      actions={!edit && <Link className="btn" to="/scanner"><ScanLine size={17}/>Scan package</Link>}/>
    <ResearchNotice/>{edit ? <DataState query={query}>{data => <BatchForm initial={data} edit id={id}/>}</DataState> : <BatchForm initial={state ?? undefined}/>}
  </>
}
interface Evaluation {status: string; policy_id: number; rules: Data[]; history: Data[]}
export function BatchDetail({user}: {user: User}) {
  const {id} = useParams()
  const query = useData<Data>(`/medicines/${id}`)
  const eligibility = useData<Evaluation>(`/eligibility/${id}`)
  const history = useData<Page<Data>>(`/medicines/${id}/history`)
  const write = useWrite('Batch record updated')
  const [dialog, setDialog] = useState('')
  const [tab, setTab] = useState('eligibility')
  return <><Back to="/inventory">Inventory</Back><DataState query={query}>{row => <>
    <Head eyebrow={`Batch ${row.batch_number}`} title={String(row.medicine)} description={`${row.organization} · ${row.strength} ${row.form}`}
      actions={user.role === 'DONOR' && !row.archived && <><Link className="btn" to={`/inventory/${id}/edit`}>Edit batch</Link>
        {['DRAFT','CLARIFICATION','EVIDENCE_REQUIRED','REJECTED'].includes(String(row.status)) && <button className="btn primary" onClick={() => setDialog('submit')}>Submit for verification</button>}
        <button className="btn" onClick={() => setDialog('archive')}><Archive size={16}/>Archive</button></>}/>
    <Panel title="Batch details" side={<Badge value={row.status}/>}>
      <dl className="details">{[['Batch number',row.batch_number],['Printed expiry',row.original_expiry],['Normalized expiry',dateLabel(row.expiry)],
        ['On hand',number(row.quantity)],['Reserved',number(row.reserved)],['Unreserved',number(row.free)],['Manufacturer',row.manufacturer],['Storage declaration',row.storage_declaration]].map(([heading,value]) =>
        <div key={String(heading)}><dt>{String(heading)}</dt><dd>{String(value || '—')}</dd></div>)}</dl>
    </Panel>
    <div className="tabs" aria-label="Batch information">{['eligibility','stock movements','review history'].map(name => <button key={name} aria-pressed={tab === name} onClick={() => setTab(name)}>{label(name)}</button>)}</div>
    {tab === 'eligibility' && <DataState query={eligibility}>{info => <Panel title="Eligibility checks" subtitle={`Policy version ${info.policy_id}`}
      side={user.role === 'DONOR' ? <Badge value={info.status}/> : <button className="btn" disabled={write.isPending} onClick={() => write.mutate({path:`/eligibility/evaluate/${id}`})}><RefreshCw size={15}/>Record evaluation</button>}>
      <Table rows={info.rules} columns={[{name:'Mandatory check',render:r => label(r.rule)}, {name:'Decision',render:r => <Badge value={r.status}/>}, {name:'Rule',render:r => String(r.explanation)}]}/>
      {info.history.length > 0 && <details className="disclosure"><summary>Recorded evaluations ({info.history.length})</summary><Table rows={info.history} columns={[{name:'Date',render:r => dateLabel(r.created_at)}, {name:'Policy',render:r => String(r.policy_id)}, {name:'Status',render:r => <Badge value={r.status}/>}]}/></details>}
    </Panel>}</DataState>}
    {tab === 'stock movements' && <DataState query={history}>{data => <Panel title="Stock movements"><Table rows={data.items} columns={[{name:'Movement',render:r => label(r.kind)}, {name:'On-hand change',render:r => String(r.quantity_delta)}, {name:'Reservation change',render:r => String(r.reserved_delta)}, {name:'Date',render:r => dateLabel(r.created_at)}]}/></Panel>}</DataState>}
    {tab === 'review history' && <Panel title="Review history"><Table rows={row.reviews as Data[] ?? []} columns={[{name:'Decision',render:r => <Badge value={r.status}/>}, {name:'Reviewer',render:r => `User #${r.actor_id}`}, {name:'Notes',render:r => String(r.notes || '—')}, {name:'Date',render:r => dateLabel(r.created_at)}]}/>
      {Boolean(row.extraction_id) && <div className="prose"><a href={endpoint + `/ocr/${row.extraction_id}/image`} target="_blank" rel="noreferrer">Open captured package</a></div>}</Panel>}
    {dialog && <Confirm title={dialog === 'submit' ? 'Submit this batch?' : 'Archive this batch?'} text={dialog === 'submit' ? 'An independent verifier will review the critical fields and evidence.' : 'The batch will leave active inventory and its history will be retained.'}
      action={dialog === 'submit' ? 'Submit for verification' : 'Archive batch'} busy={write.isPending} onClose={() => setDialog('')}
      onConfirm={() => write.mutate({path:`/medicines/${id}/${dialog}`},{onSuccess:() => setDialog('')})}/>}
  </>}</DataState></>
}

interface ScanField {raw: string | null; value: string | null; precision?: string | null; confidence: number | null; state: string}
interface Scan {id: number; raw: string; milliseconds: number; fields: Record<string, ScanField>}
function ScanEvidence({result}: {result: Scan}) {
  return <><Table rows={Object.entries(result.fields).map(([id, field]) => ({id, ...field}))} columns={[
    {name:'Field',render:r => label(r.id)}, {name:'Printed text',render:r => String(r.raw ?? '—')}, {name:'Candidate',render:r => String(r.value ?? '—')},
    {name:'OCR confidence',render:r => typeof r.confidence === 'number' ? `${r.confidence.toFixed(1)} / 100` : '—'},
    {name:'Review status',render:r => <Badge value={r.state}/>}]}/>
    <details className="disclosure" open><summary>Raw OCR text</summary><pre>{result.raw || 'No text detected.'}</pre></details></>
}
export function Scanner() {
  const [file, setFile] = useState<File>()
  const [url, setUrl] = useState('')
  const [rotate, setRotate] = useState(0)
  const [result, setResult] = useState<Scan>()
  const [error, setError] = useState('')
  const write = useWrite<Scan>('OCR extraction saved')
  const navigate = useNavigate()
  useEffect(() => {
    if (!file) { setUrl(''); return }
    const preview = URL.createObjectURL(file)
    setUrl(preview)
    return () => URL.revokeObjectURL(preview)
  }, [file])
  function run() {
    if (!file) return
    setError('')
    const body = new FormData()
    body.append('file', file)
    body.append('rotate', String(rotate))
    write.mutate({path:'/ocr/extract',body},{onSuccess:setResult,onError:err => setError(err.message)})
  }
  function useResult() {
    if (!result) return
    const fields = result.fields
    navigate('/inventory/new',{state:{name:fields.name?.value ?? '', batch_number:fields.batch?.value ?? '',
      manufacturer:fields.manufacturer?.value ?? '', original_expiry:fields.expiry?.raw ?? '', expiry:fields.expiry?.value ?? '',
      expiry_precision: fields.expiry?.value ? fields.expiry.precision : 'UNKNOWN',
      manufactured:fields.manufactured?.value ?? '', extraction_id:result.id}})
  }
  return <><Head eyebrow="Operations" title="Smart Scanner" description="Extract visible package fields and send the retained evidence through independent verification."
    actions={<Link className="btn" to="/inventory/new">Enter manually</Link>}/><ResearchNotice/>
    <div className="work-grid scanner-grid"><Panel title="Package image" variant="inspector" subtitle="JPEG, PNG or WEBP · up to 8 MB">
      <div className="scanner-controls"><label className="file-picker"><Upload size={19}/><span>Select package image</span>
        <input type="file" aria-label="Select package image" accept="image/jpeg,image/png,image/webp" onChange={event => {
          setFile(event.target.files?.[0]); setResult(undefined); setError(''); setRotate(0)
        }}/></label>
      {url && <div className="image-frame"><img src={url} alt="Selected package" style={{transform:`rotate(${rotate}deg)`}}/></div>}
      <div className="actions"><button className="btn" disabled={!file || write.isPending} onClick={() => {setRotate((rotate + 90) % 360);setResult(undefined)}}><RotateCw size={16}/>Rotate</button>
        <button className="btn primary" disabled={!file || write.isPending} onClick={run}><ScanLine size={16}/>{write.isPending ? 'Extracting text…' : 'Run OCR'}</button></div>
      {error && <div className="form-error" role="alert">{error}</div>}</div>
    </Panel><Panel title="Extracted evidence" variant="register" className="evidence-results" subtitle={result ? `Scan #${result.id} · ${number(result.milliseconds)} ms` : undefined}>
      {result ? <><ScanEvidence result={result}/><div className="prose"><button className="btn primary" onClick={useResult}>Review fields in batch form</button></div></>
        : <Empty title="No extraction yet" text="Select a package image and run OCR to inspect the visible text."/>}
    </Panel></div>
  </>
}

export function VerificationQueue() {
  const filter = useFilters()
  const query = useData<Page<Data>>('/verifications/pending' + filter.query)
  return <><Head eyebrow="Operations" title="Verification queue" description="Review package evidence and record an independent decision for each submitted batch."/>
    <Panel title="Submitted batches" variant="register"><DataState query={query}>{data => <><Table rows={data.items} columns={[
      {name:'Medicine / batch',render:r => <RowLink to={`/verification/${r.id}`} detail={String(r.batch_number)}>{String(r.medicine)}</RowLink>},
      {name:'Organization',render:r => String(r.organization)}, {name:'Expiry candidate',render:r => dateLabel(r.expiry)},
      {name:'Status',render:r => <Badge value={r.status}/>}, {name:'Review',render:r => <Link className="btn" to={`/verification/${r.id}`}>Open review</Link>} ]}/>
      <Paging data={data} onPage={p => filter.set('page',p)}/></>}</DataState></Panel>
  </>
}
const reviewFields: FieldSpec[] = [
  {key:'package',label:'Package condition',options:['UNKNOWN','INTACT','DAMAGED'],fallback:'UNKNOWN',required:true},
  ...['seal','source','storage'].map(key => ({key,label:label(key)+' evidence',options:['UNKNOWN','VERIFIED','FAILED'],fallback:'UNKNOWN',required:true})),
  {key:'recall',label:'Recall status',options:['UNKNOWN','CLEAR','RECALLED'],fallback:'UNKNOWN',required:true},
  {key:'category',label:'Prototype category',options:['UNKNOWN','STANDARD','PROHIBITED'],fallback:'UNKNOWN',required:true},
  {key:'notes',label:'Reviewer notes',type:'textarea'},
]
function VerifyForm({row, user}: {row: Data; user: User}) {
  const [rotate, setRotate] = useState(0)
  const [zoom, setZoom] = useState(1)
  const query = useData<Scan>(`/ocr/${row.extraction_id}`, Boolean(row.extraction_id))
  const write = useWrite('Verification recorded')
  const navigate = useNavigate()
  const [error,setError] = useState('')
  const readOnly = user.role !== 'VERIFIER' || row.status !== 'PENDING'
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const clicked = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null
    const decision = clicked?.value ?? 'confirm'
    const fields = values(event.currentTarget, reviewFields)
    const corrections = values(event.currentTarget, batchFields)
    const critical = new FormData(event.currentTarget).has('critical_confirmed')
    setError('')
    try {
      await write.mutateAsync({path:`/verifications/${row.id}/${decision}`, body:decision === 'confirm'
        ? {...fields, critical_confirmed:critical, corrected:{...corrections, quantity:row.quantity, extraction_id:row.extraction_id ?? null}}
        : {notes:fields.notes}})
      navigate(`/inventory/${row.id}`)
    } catch(err) { setError((err as Error).message) }
  }
  return <div className="work-grid verification-grid"><Panel title="Evidence" variant="inspector" className="evidence-results" subtitle="Original capture and extraction are preserved">
    {Boolean(row.extraction_id) ? <><div className="scanner-controls"><div className="image-frame zoomable"><img src={endpoint + `/ocr/${row.extraction_id}/image`} alt="Captured medicine package" style={{transform:`rotate(${rotate}deg) scale(${zoom})`}}/></div>
      <div className="actions"><button className="btn" onClick={() => setRotate(rotate + 90)}><RotateCw size={16}/>Rotate</button>
        <button className="btn" onClick={() => setZoom(zoom >= 2 ? 1 : zoom + 0.25)}><ZoomIn size={16}/>{zoom >= 2 ? 'Reset zoom' : 'Zoom in'}</button></div></div>
      <DataState query={query}>{result => <ScanEvidence result={result}/>}</DataState></>
      : <Empty title="Manual submission" text="No OCR image was attached. Review the declared fields and supporting information."/>}
  </Panel>
  <Panel title="Review decision" variant="form" subtitle="Confirm critical fields and record the evidence checklist.">
    {readOnly ? <div className="prose"><p>Status <Badge value={row.status}/></p><Link className="btn" to={`/inventory/${row.id}`}>View batch record</Link></div>
      : <form className="form" onSubmit={save}>
        <FieldGroup title="Batch fields"><Fields specs={batchFields.map(field => field.key === 'quantity' ? {...field,readOnly:true} : field)} data={normalizedBatch(row)}/></FieldGroup>
        <label className="checkbox"><input name="critical_confirmed" type="checkbox"/>I independently confirmed identity, strength, form, batch number and the original and normalized expiry.</label>
        <FieldGroup title="Eligibility evidence"><Fields specs={reviewFields}/></FieldGroup>
        {error && <div className="form-error" role="alert">{error}</div>}
        <div className="actions end"><button formNoValidate className="btn" value="clarification" disabled={write.isPending}>Request clarification</button><button formNoValidate className="btn" value="evidence" disabled={write.isPending}>Request evidence</button><button formNoValidate className="btn danger" value="reject" disabled={write.isPending}>Reject</button><button value="confirm" className="btn primary" disabled={write.isPending}>Confirm review</button></div>
      </form>}
  </Panel></div>
}
export function Verification({user}: {user: User}) {
  const {id} = useParams()
  const query = useData<Data>(`/medicines/${id}`)
  return <><Back to="/verification">Verification queue</Back><DataState query={query}>{row => <>
    <Head eyebrow={`Verification · ${row.batch_number}`} title={String(row.medicine)} description={String(row.organization)} actions={<Badge value={row.status}/>}/><ResearchNotice/><VerifyForm key={String(row.updated_at)} row={row} user={user}/>
  </>}</DataState></>
}
export function Expiry() {
  const [params] = useSearchParams()
  const filter = useFilters({status: queryString(params,'status')})
  const summary = useData<{counts: Record<string, number>; as_of: string}>('/expiry/summary')
  const upcoming = useData<Page<Data>>('/expiry/upcoming' + filter.query)
  const write = useWrite('Expiry alerts refreshed')
  const [calendar,setCalendar] = useState(false)
  return <><Head eyebrow="Operations" title="Expiry Monitor" description="Track date-based urgency separately from redistribution eligibility."
    actions={<button className="btn primary" disabled={write.isPending} onClick={() => write.mutate({path:'/expiry/refresh'})}><RefreshCw size={16}/>Refresh alerts</button>}/>
    <div className="expiry-layout"><DataState query={summary}>{data => <Panel title="Expiry distribution" variant="inspector" subtitle={`Verified records · ${dateLabel(data.as_of)} UTC`}><ExpiryChart counts={data.counts} active={filter.filters.status} filter={band => filter.set('status',band)}/></Panel>}</DataState>
    <Panel title={calendar ? 'Expiry calendar' : 'Batch expiry dates'} variant="register" side={<button className="btn" onClick={() => setCalendar(!calendar)}><CalendarClock size={16}/>{calendar ? 'Table view' : 'Calendar view'}</button>}>
      <div className="toolbar"><select aria-label="Expiry band" value={filter.filters.status ?? ''} onChange={e => filter.set('status',e.target.value)}><option value="">All expiry bands</option>{bands.map(band => <option key={band} value={band}>{label(band)}</option>)}</select></div>
      <DataState query={upcoming}>{data => <>{calendar && data.items.length ? <div className="calendar">{Object.entries(data.items.reduce<Record<string,Data[]>>((groups,row) => {
        const group = String(row.expiry ?? 'Unconfirmed'); (groups[group] ??= []).push(row); return groups
      },{})).map(([day,rows]) => <section key={day}><h3>{day === 'Unconfirmed' ? day : dateLabel(day)}<small>{rows.length} {rows.length === 1 ? 'batch' : 'batches'}</small></h3><ul>{rows.map(row => <li key={String(row.id)}><RowLink to={`/inventory/${row.id}`} detail={String(row.batch_number)}>{String(row.medicine)}</RowLink><Badge value={row.expiry_status}/></li>)}</ul></section>)}</div>
        : <Table rows={data.items} columns={expiryColumns}/>}<Paging data={data} onPage={page => filter.set('page',page)}/></>}</DataState>
    </Panel></div>
  </>
}
