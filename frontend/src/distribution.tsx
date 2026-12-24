import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ArrowRight, Building2, Check, GitCompareArrows, Plus, Printer, QrCode, Search, Truck } from 'lucide-react'
import { api, dateLabel, endpoint, label, number, useData, useWrite, type Data, type Page, type User } from './api'
import { Back, Badge, Confirm, DataState, Empty, FieldGroup, Fields, Head, Panel, Paging, ResearchNotice, RowLink, Searchbox, Table, useFilters, values, type FieldSpec } from './ui'
import { identityFields } from './inventory'

const requestCols = [
  {name:'Medicine / request',render:(r: Data) => <RowLink to={`/requests/${r.id}`} detail={`Request #${r.id} · ${r.strength} ${r.form}`}>{String(r.medicine)}</RowLink>},
  {name:'Recipient',render:(r: Data) => String(r.organization)}, {name:'Required by',render:(r: Data) => dateLabel(r.due)},
  {name:'Fulfillment',render:(r: Data) => `${number(r.fulfilled)} / ${number(r.quantity)} ${r.unit}`},
  {name:'Priority',render:(r: Data) => ['','Routine','Normal','High'][Number(r.priority)] ?? '—'},
  {name:'Status',render:(r: Data) => <Badge value={r.status}/>},
]
const transferCols = [
  {name:'Transfer / medicine',render:(r: Data) => <RowLink to={`/transfers/${r.id}`} detail={`Transfer #${r.id} · ${r.batch_number}`}>{String(r.medicine)}</RowLink>},
  {name:'From',render:(r: Data) => String(r.source)}, {name:'To',render:(r: Data) => String(r.destination)},
  {name:'Quantity',render:(r: Data) => `${number(r.quantity)} ${r.unit}`}, {name:'Strategy',render:(r: Data) => String(r.strategy)},
  {name:'Status',render:(r: Data) => <Badge value={r.state}/>},
]
const requestFields: FieldSpec[] = [...identityFields,
  {key:'quantity',label:'Required quantity',type:'number',min:1,max:1_000_000,required:true}, {key:'due',label:'Required-by date',type:'date',required:true},
  {key:'utilization_days',label:'Expected utilization (days)',type:'number',min:0,max:1095,required:true,fallback:7},
  {key:'minimum_days',label:'Minimum shelf life at receipt (days)',type:'number',min:0,max:1095,required:true,fallback:10},
  {key:'priority',label:'Priority (1 routine, 3 high)',type:'number',min:1,max:3,required:true,fallback:2},
  {key:'notes',label:'Operational notes (no patient information)',type:'textarea'},
]
export function Requests({user}: {user: User}) {
  const [params] = useSearchParams()
  const filter = useFilters({status:params.get('status') ?? ''})
  const query = useData<Page<Data>>('/requests' + filter.query)
  return <><Head eyebrow="Redistribution" title="Medicine requests" description="Track organizational demand, deadlines and fulfillment."
    actions={user.role === 'RECIPIENT' && <Link className="btn primary" to="/requests/new"><Plus size={16}/>Create request</Link>}/>
    <Panel><div className="toolbar"><Searchbox value={filter.filters.q} placeholder="Search medicine requests" onChange={value => filter.set('q',value)}/>
    <select aria-label="Request status" value={filter.filters.status ?? ''} onChange={event => filter.set('status',event.target.value)}><option value="">All request statuses</option>
      {['OPEN','PARTIALLY_FULFILLED','FULFILLED','CANCELLED','EXPIRED'].map(state => <option value={state} key={state}>{label(state)}</option>)}</select></div>
      <DataState query={query}>{data => <><Table rows={data.items} columns={requestCols}/><Paging data={data} onPage={p => filter.set('page',p)}/></>}</DataState>
    </Panel>
  </>
}
function RequestForm({data = {}, edit = false}: {data?: Data; edit?: boolean}) {
  const write = useWrite<Data>(edit ? 'Request updated' : 'Request submitted')
  const navigate = useNavigate()
  const [error,setError] = useState('')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    try {
      const result = await write.mutateAsync({path:edit ? `/requests/${data.id}` : '/requests',method:edit ? 'PATCH' : 'POST',body:values(event.currentTarget,requestFields)})
      navigate(`/requests/${result.id}`)
    } catch(err) { setError((err as Error).message) }
  }
  const formData = {...data,name:data.medicine,unit:label(data.unit ?? ''),form:label(data.form ?? '')}
  return <Panel title="Request information" variant="form" className="editing-panel"><form className="form" onSubmit={submit}>
    <FieldGroup title="Medicine identity"><Fields specs={identityFields} data={formData}/></FieldGroup>
    <FieldGroup title="Demand and shelf life"><Fields specs={requestFields.slice(identityFields.length)} data={formData}/></FieldGroup>
    {error && <p className="form-error" role="alert">{error}</p>}
    <div className="actions end"><Link className="btn" to={edit ? `/requests/${data.id}` : '/requests'}>Cancel</Link>
      <button className="btn primary" disabled={write.isPending}>{edit ? 'Save changes' : 'Submit request'}</button></div>
  </form></Panel>
}
export function RequestEditor({edit = false}: {edit?: boolean}) {
  const {id} = useParams()
  const query = useData<Data>(`/requests/${id}`,edit)
  return <><Back to="/requests">Medicine requests</Back><Head eyebrow="Redistribution" title={edit ? 'Edit request' : 'Create medicine request'} description="Enter exact package identity and the expected utilization window."/>
    <ResearchNotice/>{edit ? <DataState query={query}>{data => <RequestForm data={data} edit/>}</DataState> : <RequestForm/>}</>
}
export function RequestDetail({user}: {user: User}) {
  const {id} = useParams()
  const query = useData<Data>(`/requests/${id}`)
  const write = useWrite('Request cancelled')
  const [open,setOpen] = useState(false)
  return <><Back to="/requests">Medicine requests</Back><DataState query={query}>{row => <>
    <Head eyebrow={`Request #${id}`} title={String(row.medicine)} description={`${row.organization} · ${row.strength} ${row.form}`}
      actions={user.role === 'RECIPIENT' && row.status === 'OPEN' && <><Link className="btn" to={`/requests/${id}/edit`}>Edit request</Link><button className="btn danger" onClick={() => setOpen(true)}>Cancel request</button></>}/>
    <div className="record-grid"><Panel title="Demand details" variant="inspector" side={<Badge value={row.status}/>}>
      <div className="request-progress"><strong>{number(row.fulfilled)} of {number(row.quantity)} {label(row.unit)} received</strong><progress aria-label="Request fulfillment" max={Number(row.quantity)} value={Number(row.fulfilled)}/></div>
      <dl className="details">{[['Requested',row.quantity],['Received',row.fulfilled],['Required by',dateLabel(row.due)],['Utilization days',row.utilization_days],['Minimum shelf life',row.minimum_days],['Notes',row.notes]].map(([key,value]) => <div key={String(key)}><dt>{String(key)}</dt><dd>{String(value ?? '—')}</dd></div>)}</dl>
    </Panel>
    <Panel title="Request transfers" variant="register"><Table rows={row.allocations as Data[]} columns={transferCols} empty="Transfers linked to this request will appear here."/></Panel></div>
    {open && <Confirm title="Cancel this request?" text="Cancelled requests are removed from allocation." action="Cancel request" busy={write.isPending} onClose={() => setOpen(false)}
      onConfirm={() => write.mutate({path:`/requests/${id}/cancel`},{onSuccess:() => setOpen(false)})}/>}
  </>}</DataState></>
}

interface Proposal extends Data {batch_id: number; request_id: number; quantity: number; explanation: string; shelf_life: number}
interface Preview {strategy: string; items: Proposal[]}
const matchColumns = [
  {name:'Batch',render:(r: Data) => <RowLink to={`/inventory/${r.batch_id}`}>{`#${r.batch_id}`}</RowLink>},
  {name:'Request',render:(r: Data) => <RowLink to={`/requests/${r.request_id}`}>{`#${r.request_id}`}</RowLink>},
  {name:'Proposed quantity',render:(r: Data) => number(r.quantity)}, {name:'Shelf life',render:(r: Data) => `${r.shelf_life} days`},
  {name:'Selection rationale',render:(r: Data) => String(r.explanation)},
]
export function Allocations({user}: {user: User}) {
  const filter = useFilters({status:'OPEN'})
  const req = useData<Page<Data>>('/requests' + filter.query)
  const proposals = useData<Page<Data>>('/allocations?limit=10')
  const [selected,setSelected] = useState<number[]>([])
  const [strategy,setStrategy] = useState('MEDISHARE')
  const [preview,setPreview] = useState<Preview>()
  const [requestKey,setRequestKey] = useState('')
  const [confirm,setConfirm] = useState(false)
  const write = useWrite<Page<Data>>('Proposals submitted for independent approval')
  const [error,setError] = useState('')
  const [loading,setLoading] = useState(false)
  const [submitted,setSubmitted] = useState<Data[]>([])
  function select(id: number) {
    setSelected(current => current.includes(id) ? current.filter(i => i !== id) : [...current,id])
    setPreview(undefined)
  }
  async function run() {
    setLoading(true); setError(''); setPreview(undefined); setSubmitted([])
    try {
      const plan = await api<Preview>('/allocations/preview','POST',{strategy,request_ids:selected})
      setPreview(plan)
      setRequestKey(crypto.randomUUID())
    } catch(err) {setError((err as Error).message)}
    finally {setLoading(false)}
  }
  return <><Head eyebrow="Redistribution" title="Smart allocation" description="Preview feasible matches for open requests and route selected plans for independent approval."/>
    <ResearchNotice/>
    {preview && <Panel className="allocation-result" title="Allocation preview" variant="register" subtitle={`${preview.strategy} · ${preview.items.reduce((sum,line) => sum + line.quantity,0)} units proposed`}
      side={user.role === 'PLATFORM_ADMIN' && preview.items.length > 0 && <button className="btn primary" onClick={() => setConfirm(true)}>Submit for approval</button>}>
      <Table rows={preview.items} columns={matchColumns} empty="No eligible stock meets the selected request constraints."/></Panel>}
    {submitted.length > 0 && <Panel className="allocation-result" title="Submitted proposals"><div className="action-list">{submitted.map(row => <Link key={String(row.id)} to={`/transfers/${row.id}`}>Transfer #{String(row.id)}<Badge value={row.state}/><ArrowRight size={16}/></Link>)}</div></Panel>}
    <Panel title="Plan allocation" variant="register" subtitle="Choose one or more requests. All strategies apply the same mandatory constraints.">
      <div className="toolbar"><Searchbox placeholder="Search open requests" value={filter.filters.q} onChange={value => filter.set('q',value)}/>
        <select aria-label="Demand status" value={filter.filters.status} onChange={e => filter.set('status',e.target.value)}><option value="OPEN">Open requests</option><option value="PARTIALLY_FULFILLED">Partially fulfilled</option></select>
        <select aria-label="Allocation strategy" value={strategy} disabled={loading} onChange={e => {setStrategy(e.target.value);setPreview(undefined)}}>
          <option value="MEDISHARE">MediShare constraint-aware</option><option value="FIFO">FIFO · first in, first out</option><option value="EEFO">EEFO · earliest expiry first</option></select>
      </div>
      <div className="toolbar planner-actions"><span className="muted" role="status">{selected.length} selected</span><button className="btn primary" disabled={!selected.length || loading} onClick={() => void run()}><GitCompareArrows size={16}/>{loading ? 'Calculating…' : 'Preview allocation'}</button>{selected.length > 0 && <button className="btn" onClick={() => {setSelected([]);setPreview(undefined)}} disabled={loading}>Clear selection</button>}</div>
      {error && <p className="form-error padded" role="alert">{error}</p>}
      <DataState query={req}>{data => <><Table rows={data.items} columns={[{name:'Select',render:r => <input type="checkbox" disabled={loading} aria-label={`Select request ${r.id}`} checked={selected.includes(Number(r.id))} onChange={() => select(Number(r.id))}/>},...requestCols]}/>
        <Paging data={data} onPage={p => filter.set('page',p)}/></>}</DataState>
    </Panel>
    <Panel title="Recent allocations" variant="register"><DataState query={proposals}>{data => <Table rows={data.items} columns={transferCols}/>}</DataState></Panel>
    {confirm && preview && <Confirm title="Submit this plan?" text="This creates pending proposals. An independent verifier must approve each transfer before reservation and dispatch." action="Submit for approval" busy={write.isPending} onClose={() => setConfirm(false)}
      onConfirm={() => write.mutate({path:'/allocations/commit',body:{strategy,request_ids:selected,idempotency_key:requestKey,
        expected:preview.items.map(line => [line.batch_id,line.request_id,line.quantity])}},{onSuccess:data => {setSubmitted(data.items);setConfirm(false);setPreview(undefined);setSelected([])}})}/>}
  </>
}
const transferStates = ['PENDING_APPROVAL','APPROVED','RESERVED','DISPATCHED','RECEIVED','REJECTED','CANCELLED','EXCEPTION']
export function Transfers({approvals = false}: {approvals?: boolean}) {
  const [params] = useSearchParams()
  const filter = useFilters({status:approvals ? 'PENDING_APPROVAL' : params.get('status') ?? ''})
  const query = useData<Page<Data>>('/transfers' + filter.query)
  return <><Head eyebrow="Redistribution" title={approvals ? 'Approval center' : 'Transfers'} description={approvals ? 'Review proposals that are awaiting an independent approval decision.' : 'Track authorized simulated transfers from approval through receipt.'}/>
    <Panel><div className="toolbar"><Searchbox placeholder="Search by medicine" value={filter.filters.q} onChange={value => filter.set('q',value)}/>
      {!approvals && <select aria-label="Transfer state" value={filter.filters.status} onChange={event => filter.set('status',event.target.value)}><option value="">All transfer states</option>
        {transferStates.map(state => <option key={state} value={state}>{label(state)}</option>)}</select>}</div>
      <DataState query={query}>{data => <><Table rows={data.items} columns={transferCols}/><Paging data={data} onPage={p => filter.set('page',p)}/></>}</DataState></Panel>
  </>
}
const actionName: Record<string,string> = {approve:'Approve',reject:'Reject',reserve:'Reserve stock',dispatch:'Confirm dispatch',
  receive:'Confirm receipt',exception:'Report discrepancy',cancel:'Cancel transfer'}
export function transferActions(row: Data, user: Pick<User,'id'|'role'|'org_id'>) {
  const staff = user.role === 'PLATFORM_ADMIN' || user.role === 'VERIFIER'
  const donor = user.role === 'DONOR' && user.org_id === row.source_id
  const recipient = user.role === 'RECIPIENT' && user.org_id === row.destination_id
  const a = row.allocation as Data | undefined
  const actions: string[] = []
  if (row.state === 'PENDING_APPROVAL' && user.role === 'VERIFIER' && a?.created_by !== user.id) actions.push('approve','reject')
  if (row.state === 'APPROVED' && staff) actions.push('reserve')
  if (row.state === 'RESERVED' && donor) actions.push('dispatch')
  if (row.state === 'DISPATCHED' && recipient) actions.push('receive','exception')
  if ((row.state === 'PENDING_APPROVAL' && staff) || (['APPROVED','RESERVED'].includes(String(row.state)) && (staff || donor || recipient))) actions.push('cancel')
  return actions
}
function TraceTimeline({row}: {row: Data}) {
  const timeline = row.timeline as Data[]
  return <Panel title="Event timeline" variant="inspector" subtitle="Recorded transfer states and acting accounts">
    <ol className="timeline">{timeline.map(item => <li key={String(item.id)}><div className="timeline-mark"><Check size={14}/></div>
      <div><strong>{label(item.state)}</strong><p>{dateLabel(item.created_at)} · User #{String(item.actor_id)}</p>{Boolean(item.notes) && <p>{String(item.notes)}</p>}</div></li>)}</ol>
  </Panel>
}
function TransferRecord({row,user}: {row: Data; user: User}) {
  const [action,setAction] = useState('')
  const write = useWrite('Transfer updated')
  const valid = transferActions(row,user)
  const line = (row.allocation as Data).constraints as Data
  const completed = new Set((row.timeline as Data[]).map(item => item.state))
  const stages = [
    ['PENDING_APPROVAL','Proposed'], ['APPROVED','Approved'], ['RESERVED','Reserved'], ['DISPATCHED','Dispatched'], ['RECEIVED','Received'],
  ] as const
  return <>
    <Head eyebrow={`Transfer #${row.id}`} title={String(row.medicine)} description="Simulated stock handover"
      actions={<><a className="btn" href={endpoint + `/transfers/${row.id}/qr`}><QrCode size={16}/>Download QR</a><button className="btn" onClick={() => window.print()}><Printer size={16}/>Print summary</button></>}/>
    <ResearchNotice/>
    <div className="transfer-layout"><Panel title="Transfer summary" variant="inspector" side={<Badge value={row.state}/>}>
      <div className="transfer-route">
        <div><Building2 size={18}/><span><small>Donor</small><strong>{String(row.source)}</strong></span></div>
        <ArrowRight size={18}/>
        <div><Building2 size={18}/><span><small>Recipient</small><strong>{String(row.destination)}</strong></span></div>
      </div>
      <ol className="transfer-progress" aria-label="Handover stages">{stages.map(([state,name]) =>
        <li key={state} data-completed={completed.has(state)} aria-current={row.state === state ? 'step' : undefined}>
          <i>{completed.has(state) && <Check size={10}/>}</i><span>{name}</span>
        </li>)}</ol>
      <dl className="details">{[['Batch',row.batch_number],['Quantity',`${row.quantity} ${row.unit}`],['Strategy',row.strategy],
        ['Request',`#${row.request_id}`],['Reference',row.ref],['Selection',line.explanation]].map(([name,value]) =>
        <div key={String(name)}><dt>{String(name)}</dt><dd>{String(value ?? '—')}</dd></div>)}</dl>
      {valid.length > 0 && <div className="toolbar record-actions"><strong>Next actions</strong><div className="actions">{valid.map(item => <button key={item} className={`btn ${['reject','cancel','exception'].includes(item) ? 'danger' : 'primary'}`} onClick={() => setAction(item)}>{actionName[item]}</button>)}</div></div>}
      {row.state === 'EXCEPTION' && <p className="padded muted">Receipt is on hold while the discrepancy is reviewed. Stock and fulfillment figures retain the dispatch record.</p>}
    </Panel><TraceTimeline row={row}/></div>
    {action && <Confirm title={`${actionName[action]}?`} text="This action records your identity and updates the simulated transfer timeline." action={actionName[action] ?? action}
      reason={['reject','cancel','exception'].includes(action)} busy={write.isPending} onClose={() => setAction('')}
      onConfirm={notes => write.mutate({path:`/transfers/${row.id}/${action}`,body:{notes}},{onSuccess:() => setAction('')})}/>}
  </>
}
export function TransferDetail({user}: {user: User}) {
  const {id} = useParams()
  const query = useData<Data>(`/transfers/${id}`)
  return <><Back to="/transfers">Transfers</Back><DataState query={query}>{row => <TransferRecord row={row} user={user}/>}</DataState></>
}
export function Traceability() {
  const [ref,setRef] = useState('')
  const [lookup,setLookup] = useState('')
  const query = useData<Data>(`/transfers/lookup/${encodeURIComponent(lookup)}`,Boolean(lookup))
  return <><Head eyebrow="Governance" title="Traceability Explorer" description="Look up an authorized transfer by its opaque reference."/>
    <Panel title="Transfer lookup" variant="form" className="editing-panel"><form className="toolbar" onSubmit={e => {e.preventDefault();setLookup(ref.trim())}}>
      <label className="search reference-input"><QrCode size={18}/><input aria-label="Transfer reference" placeholder="Paste transfer reference" minLength={32} maxLength={32} pattern="[a-f0-9]{32}" required value={ref} onChange={e => setRef(e.target.value)}/></label>
      <button className="btn primary"><Search size={17}/>Look up transfer</button></form>
      {lookup ? <DataState query={query}>{row => <div className="prose"><Link className="btn" to={`/transfers/${row.id}`}><Truck size={17}/>Open transfer #{String(row.id)}</Link></div>}</DataState>
        : <Empty title="Enter a transfer reference" text="A transfer QR contains the reference. Your account must have access to the transfer."/>}
    </Panel>
    {lookup && query.data && <TraceTimeline row={query.data}/>}
  </>
}
