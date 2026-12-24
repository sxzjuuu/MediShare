import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Building2, Check, Download, MapPin, Plus, ShieldCheck } from 'lucide-react'
import { dateLabel, endpoint, label, number, useData, useWrite, type Data, type Page, type User } from './api'
import { Back, Badge, DataState, Fields, Head, Panel, Paging, ResearchNotice, RowLink, Searchbox, Table, useFilters, values, type FieldSpec } from './ui'
import { ExpiryChart } from './dashboard'

const orgFields: FieldSpec[] = [
  {key:'name',label:'Organization name',required:true}, {key:'registration',label:'Registration identifier',required:true},
  {key:'kind',label:'Organization type',required:true,options:['Hospital','Pharmacy','Clinic','Authorized healthcare institution','Authorized charitable organization']},
  {key:'contact',label:'Contact person'}, {key:'email',label:'Email',type:'email'}, {key:'phone',label:'Phone'},
  {key:'city',label:'City'}, {key:'state',label:'State'}, {key:'postal_code',label:'Postal code'}, {key:'address',label:'Address',type:'textarea'},
]
const orgStatuses = ['PENDING','VERIFIED','REJECTED','SUSPENDED']
function GenericForm({specs,data,path,method,button,onSaved,extra}: {specs: FieldSpec[];data?: Data;path: string;method?: string;button: string;onSaved?: () => void;extra?: (form:HTMLFormElement) => Data}) {
  const write = useWrite('Record saved')
  const [error,setError] = useState('')
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();setError('')
    const form = event.currentTarget
    write.mutate({path,method,body:{...values(form,specs),...extra?.(form)}},{onSuccess:onSaved,onError:err => setError(err.message)})
  }
  return <form className="form" onSubmit={submit}><Fields specs={specs} data={data}/>{error && <p className="form-error" role="alert">{error}</p>}
    <div className="actions end"><button className="btn primary" disabled={write.isPending}>{button}</button></div></form>
}
export function Organizations({user}: {user: User}) {
  const filter = useFilters()
  const query = useData<Page<Data>>('/organizations' + filter.query)
  const [create,setCreate] = useState(false)
  return <><Head eyebrow="Governance" title="Organizations" description="Maintain synthetic member records and administrative verification status."
    actions={user.role === 'PLATFORM_ADMIN' && <button className="btn primary" onClick={() => setCreate(!create)}><Plus size={17}/>{create ? 'Close registration' : 'Register organization'}</button>}/>
    {create && <Panel title="Register organization" variant="form" className="editing-panel"><GenericForm specs={orgFields} path="/organizations" button="Register organization" onSaved={() => setCreate(false)}/></Panel>}
    <Panel><div className="toolbar"><Searchbox value={filter.filters.q} placeholder="Search name or registration" onChange={value => filter.set('q',value)}/>
      <select aria-label="Organization status" value={filter.filters.status ?? ''} onChange={event => filter.set('status',event.target.value)}><option value="">All organizations</option>
        {orgStatuses.map(item => <option key={item} value={item}>{label(item)}</option>)}</select></div>
      <DataState query={query}>{data => <><Table rows={data.items} columns={[
        {name:'Organization',render:r => <div className="entity-cell"><span><Building2 size={15}/></span><RowLink to={`/organizations/${r.id}`} detail={String(r.registration)}>{String(r.name)}</RowLink></div>},
        {name:'Type',render:r => String(r.kind)}, {name:'Location',render:r => <span className="location">{[r.city,r.state].filter(Boolean).join(', ') || '—'}</span>}, {name:'Status',render:r => <Badge value={r.status}/>}]}/>
        <Paging data={data} onPage={p => filter.set('page',p)}/></>}</DataState></Panel>
  </>
}
export function OrganizationDetail({user}: {user: User}) {
  const {id} = useParams()
  const query = useData<Data>(`/organizations/${id}`)
  const [edit,setEdit] = useState(false)
  return <><Back to="/organizations">Organizations</Back><DataState query={query}>{row => <>
    <Head eyebrow="Governance" title={String(row.name)} description={`${row.kind} · ${row.registration}`}
      actions={user.role === 'PLATFORM_ADMIN' && <button className="btn" onClick={() => setEdit(!edit)}>{edit ? 'Close edit' : 'Edit organization'}</button>}/>
    {edit && <Panel title="Organization details" variant="form" className="editing-panel"><GenericForm specs={orgFields} data={row} path={`/organizations/${id}`} method="PATCH" button="Save changes" onSaved={() => setEdit(false)}/></Panel>}
    <div className="record-grid"><Panel title="Organization profile" variant="inspector" side={<Badge value={row.status}/>}>
      <div className="profile-location"><MapPin size={16}/><span>{[row.city,row.state].filter(Boolean).join(', ') || 'Location unspecified'}</span>
        {String(row.registration).startsWith('DEMO-ORG-') && <small>Fictional demonstration profile</small>}</div>
      <dl className="details">{orgFields.slice(3).filter(field => row[field.key]).map(field => <div key={field.key}><dt>{field.label}</dt><dd>{String(row[field.key])}</dd></div>)}</dl></Panel>
    {user.role === 'PLATFORM_ADMIN' && <Panel title="Administrative verification" variant="form" subtitle="Verification records approval within the synthetic workspace.">
      <GenericForm key={String(row.updated_at)} specs={[{key:'status',label:'Decision',options:orgStatuses,required:true},{key:'notes',label:'Decision notes',type:'textarea',required:true}]}
        data={row} path={`/organizations/${id}/verify`} button="Record decision"/></Panel>}
    </div><Panel title="Review history" variant="register"><Table rows={row.reviews as Data[]} columns={[
      {name:'Decision',render:r => <Badge value={r.status}/>},{name:'Notes',render:r => String(r.notes)},{name:'Date',render:r => dateLabel(r.created_at)}]}/></Panel>
  </>}</DataState></>
}

export function UsersPage({user}: {user: User}) {
  const filter = useFilters()
  const query = useData<Page<Data>>('/users' + filter.query)
  const orgs = useData<Page<Data>>('/organizations?limit=100')
  const [open,setOpen] = useState(false)
  const write = useWrite('Account status updated')
  return <><Head eyebrow="System" title="User management" description="Provision accounts and manage role and organization access." actions={<button className="btn primary" onClick={() => setOpen(!open)}><Plus size={16}/>{open ? 'Close form' : 'Create account'}</button>}/>
    {open && <Panel title="New account" variant="form" className="editing-panel" subtitle="Membership roles require an organization. Staff roles are independent.">
      <GenericForm path="/users" button="Create account" onSaved={() => setOpen(false)} specs={[
        {key:'name',label:'Full name',required:true},{key:'email',label:'Email',type:'email',required:true},
        {key:'password',label:'Initial password (12 characters minimum)',type:'password',required:true},
        {key:'role',label:'Role',options:['PLATFORM_ADMIN','DONOR','RECIPIENT','VERIFIER'],required:true},
        {key:'org_id',label:'Organization ID, when applicable',type:'number',min:1} ]}/>
      <DataState query={orgs}>{data => <details className="disclosure"><summary>Organization identifiers</summary><ul>{data.items.map(row => <li key={String(row.id)}>#{String(row.id)} · {String(row.name)}</li>)}</ul></details>}</DataState>
    </Panel>}
    <Panel><div className="toolbar"><Searchbox placeholder="Search name or email" value={filter.filters.q} onChange={v => filter.set('q',v)}/></div>
      <DataState query={query}>{data => <><Table rows={data.items} columns={[
        {name:'Name',render:r => String(r.name)},{name:'Email',render:r => String(r.email)},{name:'Role',render:r => label(r.role)},
        {name:'Organization',render:r => String(r.organization ?? 'Independent staff')},{name:'Status',render:r => <Badge value={r.active ? 'ACTIVE' : 'SUSPENDED'}/>},
        {name:'Account',render:r => r.id === user.id ? 'Current account' : <button className="btn" disabled={write.isPending} onClick={() => write.mutate({path:`/users/${r.id}`,method:'PATCH',body:{active:!r.active}})}>{r.active ? 'Disable' : 'Enable'}</button>}]}/>
        <Paging data={data} onPage={p => filter.set('page',p)}/></>}</DataState></Panel>
  </>
}
export function Policy() {
  const query = useData<Data>('/policy')
  const fields: FieldSpec[] = [
    {key:'min_days',label:'Minimum stock shelf life (days)'},{key:'transit_days',label:'Expected transit (days)'},
    {key:'critical_days',label:'Critical band maximum (days)'},{key:'soon_days',label:'Expiring soon maximum (days)'},
    {key:'monitor_days',label:'Monitor band maximum (days)'},
  ].map(item => ({...item,type:'number',min:0,max:1095,required:true}))
  return <><Head eyebrow="System" title="Eligibility policy" description="Version the demonstration thresholds used by eligibility, expiry and allocation."/><ResearchNotice/>
    <DataState query={query}>{row => <Panel title={`Policy version ${row.id}`} variant="form" className="editing-panel" subtitle="Thresholds are demonstration parameters. A new version takes effect immediately.">
      <GenericForm key={String(row.id)} specs={[...fields,{key:'require_seal',label:'Require verified seal evidence',options:['YES','NO'],required:true}]}
        data={{...row,require_seal:row.require_seal ? 'YES' : 'NO'}} path="/policy" button="Publish new policy version"
        extra={form => ({require_seal:new FormData(form).get('require_seal') === 'YES'})}/>
    </Panel>}</DataState></>
}

export function Audit() {
  const filter = useFilters()
  const query = useData<Page<Data>>('/audit/events' + filter.query)
  const [selected,setSelected] = useState<number>()
  const event = useData<Data>(`/audit/events/${selected}`,selected !== undefined)
  const verify = useWrite<Data>()
  const detail = useRef<HTMLDivElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (selected !== undefined) detail.current?.focus()
  }, [selected])
  return <><Head eyebrow="Governance" title="Audit Ledger" description="Inspect recorded business events and verify the SHA-256 hash chain."
    actions={<><a className="btn" href={endpoint + '/audit/export'}><Download size={16}/>Export CSV</a><button className="btn primary" disabled={verify.isPending} onClick={() => verify.mutate({path:'/audit/verify'})}><ShieldCheck size={16}/>Verify chain</button></>}/>
    {verify.data && <div className={verify.data.valid ? 'notice good' : 'notice'} role="status"><ShieldCheck size={19}/><div><strong>{verify.data.valid ? 'Chain integrity verified' : 'Integrity check failed'}</strong><p>{verify.data.valid ? `${verify.data.events} events checked.` : `Invalid sequence ${verify.data.first_invalid_sequence}.`}</p></div></div>}
    <div className={selected === undefined ? undefined : 'audit-layout'}><Panel><div className="toolbar"><Searchbox value={filter.filters.q} placeholder="Search event or entity" onChange={v => filter.set('q',v)}/></div>
      <DataState query={query}>{data => <><Table rows={data.items} columns={[
        {name:'Sequence',render:r => <button className="text-button" aria-expanded={selected === r.id} onClick={e => {trigger.current=e.currentTarget;setSelected(Number(r.id))}}>#{String(r.id)}</button>},
        {name:'Event',render:r => label(r.event)},{name:'Entity',render:r => `${label(r.entity)} #${r.entity_id}`},
        {name:'Actor',render:r => `#${r.actor_id} · ${label(r.role)}`},{name:'Date',render:r => dateLabel(r.timestamp)},
        {name:'SHA-256',render:r => <code>{String(r.digest).slice(0,12)}</code>} ]}/><Paging data={data} onPage={p => filter.set('page',p)}/></>}</DataState></Panel>
    {selected !== undefined && <div className="audit-detail" ref={detail} tabIndex={-1} role="region" aria-label="Selected audit event"><Panel title={`Event #${selected}`} variant="inspector" side={<button className="btn" onClick={() => {setSelected(undefined);trigger.current?.focus()}}>Close details</button>}>
      <DataState query={event}>{row => <pre className="padded">{JSON.stringify(row,null,2)}</pre>}</DataState></Panel></div>}</div>
  </>
}
export function Notifications() {
  const filter = useFilters()
  const query = useData<Page<Data> & {unread:number}>('/notifications' + filter.query)
  const write = useWrite()
  return <><Head eyebrow="Workspace" title="Notifications" description="Review expiry alerts, verification outcomes and transfer updates."
    actions={<button className="btn" disabled={write.isPending || !query.data?.unread} onClick={() => write.mutate({path:'/notifications/read-all'})}><Check size={16}/>Mark all as read</button>}/>
    <Panel><DataState query={query}>{data => <><Table rows={data.items} columns={[
      {name:'Notification',render:r => <RowLink to={String(r.link)}>{String(r.message)}</RowLink>},
      {name:'Date',render:r => dateLabel(r.created_at)},{name:'Status',render:r => <Badge value={r.read ? 'READ' : 'UNREAD'}/>},
      {name:'Action',render:r => !r.read && <button className="btn" disabled={write.isPending} onClick={() => write.mutate({path:`/notifications/${r.id}/read`})}>Mark read</button>}]}/>
      <Paging data={data} onPage={p => filter.set('page',p)}/></>}</DataState></Panel>
  </>
}
export function Reports() {
  const query = useData<{counts:Record<string,number>;as_of:string}>('/expiry/summary')
  const expired = useData<Page<Data>>('/expiry/upcoming?status=EXPIRED&limit=100')
  return <><Head eyebrow="Research" title="Inventory reports" description="Export scoped batch records and inspect verified expiry counts."
    actions={<a className="btn primary" href={endpoint + '/medicines/export'}><Download size={17}/>Download inventory CSV</a>}/>
    <div className="expiry-layout"><Panel title="Expiry count by band" variant="inspector"><DataState query={query}>{data => <ExpiryChart counts={data.counts}/>}</DataState></Panel>
    <Panel title="Expired stock" variant="register" side={<Link to="/expiry?status=EXPIRED" className="btn">Open expiry monitor</Link>}><DataState query={expired}>{data => <Table rows={data.items} columns={[
      {name:'Medicine / batch',render:r => <RowLink to={`/inventory/${r.id}`} detail={String(r.batch_number)}>{String(r.medicine)}</RowLink>},
      {name:'Expired on',render:r => dateLabel(r.expiry)},{name:'Quantity',align:'end',render:r => number(r.quantity)}]}/>}</DataState></Panel></div>
  </>
}
