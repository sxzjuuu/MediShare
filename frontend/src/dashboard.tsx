import { Boxes, CalendarClock, ChevronRight, ClipboardCheck, ClipboardList, FlaskConical, PackageCheck, ShieldCheck, Truck } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { dateLabel, label, number, useData, type Data, type User } from './api'
import { Badge, DataState, Empty, Head, MoreLink, Panel, RowLink, Table } from './ui'

interface Summary {
  metrics: Record<string, number>
  expiry: Record<string, number>
  eligibility: Record<string, number>
  upcoming: Data[]
  fulfillment: {requested: number; received: number}
  activity: {date: string; received: number}[]
  simulated_receipts: {unit: string; quantity: number}[]
  allocation_benchmark: {id: number; dataset_size: number; strategies: Record<string, number>} | null
  as_of: string
}
const bands = [
  ['EXPIRED', 'Expired', '#b74f42'], ['CRITICAL', 'Critical', '#cd783e'], ['EXPIRING_SOON', 'Expiring soon', '#e7ad68'],
  ['MONITOR', 'Monitor', '#7c9b8d'], ['HEALTHY', 'Healthy', '#3e7858'], ['UNKNOWN', 'Unknown', '#b9c1b2'],
] as const

export const expiryColumns = [
  {name: 'Medicine / batch', render: (row: Data) => <RowLink to={`/inventory/${row.id}`} detail={String(row.batch_number)}>{String(row.medicine)}</RowLink>},
  {name: 'Organization', render: (row: Data) => String(row.organization)},
  {name: 'Expiry date', render: (row: Data) => dateLabel(row.expiry)},
  {name: 'Days left', render: (row: Data) => typeof row.days_remaining === 'number' ? <span className="tabular">{row.days_remaining}</span> : '—'},
  {name: 'Unreserved', render: (row: Data) => number(row.free)},
  {name: 'Expiry status', render: (row: Data) => <Badge value={row.expiry_status}/>},
]

export function ExpiryChart({counts, filter}: {counts: Record<string, number>; filter?: (band: string) => void}) {
  const chart = bands.map(([key, name, color]) => ({key, name, color, count: counts[key] ?? 0}))
  const total = chart.reduce((sum, item) => sum + item.count, 0)
  return <div className="expiry-graphic">
    {total > 0 && <div className="expiry-stack" aria-hidden="true">{chart.filter(item => item.count > 0).map(item =>
      <span key={item.key} style={{flex:item.count, background:item.color}}/>)}</div>}
    <ul className="expiry-legend">{chart.map(item => {
      const content = <><i style={{background:item.color}}/><span>{item.name}</span><strong>{number(item.count)}</strong></>
      return <li key={item.key}>{filter
        ? <button type="button" onClick={() => filter(item.key)}>{content}</button>
        : <Link to={`/expiry?status=${item.key}`}>{content}</Link>}</li>
    })}</ul>
  </div>
}

function ReceiptChart({activity}: {activity: Summary['activity']}) {
  if (!activity.length) return <Empty title="No simulated receipts yet" text="Receipt confirmations will appear here."/>
  if (activity.length === 1) {
    const last = activity[0]!
    return <div className="receipt-day"><span>{dateLabel(last.date)}</span><strong>{number(last.received)} confirmed {last.received === 1 ? 'receipt' : 'receipts'}</strong></div>
  }
  return <div className="chart" role="img" aria-label={activity.map(item => `${dateLabel(item.date)}: ${item.received} receipts`).join(', ')}>
    <ResponsiveContainer width="100%" height={130}>
      <BarChart data={activity} margin={{top:8,right:8,left:-18,bottom:0}}>
        <CartesianGrid stroke="#e2e9e0" vertical={false}/>
        <XAxis dataKey="date" tickFormatter={dateLabel} tick={{fill:'#53675d',fontSize:11}} axisLine={false} tickLine={false}/>
        <YAxis allowDecimals={false} tick={{fill:'#53675d',fontSize:11}} axisLine={false} tickLine={false}/>
        <Tooltip labelFormatter={dateLabel}/><Bar dataKey="received" name="Receipts" fill="#3e7858" maxBarSize={40} isAnimationActive={false}/>
      </BarChart>
    </ResponsiveContainer>
  </div>
}

function DemandProgress({data}: {data:Summary['fulfillment']}) {
  const percent = data.requested > 0 ? 100 * data.received / data.requested : 0
  return <div className="demand-progress">
    <div><strong>{percent.toLocaleString(undefined,{maximumFractionDigits:1})}%</strong><span>fulfilled</span></div>
    <progress aria-label="Request fulfillment" max={Math.max(data.requested,1)} value={data.received}/>
    <p>{number(data.received)} received / {number(data.requested)} requested in the current view</p>
  </div>
}

export function Dashboard({user}: {user: User}) {
  const query = useData<Summary>('/dashboard/summary')
  const recipient = user.role === 'RECIPIENT'
  const donor = user.role === 'DONOR'
  const command = recipient ? {to:'/requests/new', label:'Create request', icon:ClipboardList} : donor
    ? {to:'/inventory/new', label:'Add batch', icon:Boxes} : {to:'/allocations',label:'Plan allocation',icon:ClipboardCheck}

  return <>
    <Head eyebrow="Overview" title="Dashboard" description={user.organization ?? 'Medicine inventory and simulated redistribution across your workspace.'}
      actions={<Link className="btn primary" to={command.to}><command.icon size={16}/>{command.label}</Link>}/>
    <DataState query={query}>{data => {
      const m = data.metrics
      const activity = [
        ...(!recipient ? [{name:'Awaiting evidence review', note:'Submitted batches', icon:ClipboardCheck, value:m.pending_verification, to:donor ? '/inventory?status=PENDING' : '/verification'}] : []),
        ...(!recipient && !donor ? [{name:'Pending approval',note:'Proposed transfers',icon:ShieldCheck,value:m.pending_approvals,to:'/approvals'}] : []),
        ...(!donor ? [{name:'Open requests',note:'Demand awaiting fulfillment',icon:ClipboardList,value:m.open_requests,to:'/requests?status=OPEN'}] : []),
        {name:'Transfers in progress',note:'Approved, reserved or dispatched',icon:Truck,value:m.active_transfers,to:'/transfers'},
      ]
      return <>
        <div className="command-grid">
          {recipient ? <Panel title="Request fulfillment" subtitle="Recorded quantities for your organization" className="risk-panel"><DemandProgress data={data.fulfillment}/></Panel>
            : <Panel title="Expiry watch" subtitle={`Verified shelf-life bands · ${dateLabel(data.as_of)} UTC`} className="risk-panel"
              side={<MoreLink to="/expiry">Expiry monitor</MoreLink>}>
              <div className="risk-hero"><div><CalendarClock size={16}/><span>Batches nearing expiry</span><strong>{number(m.expiring)}</strong></div>
                <Link to="/expiry?status=EXPIRED"><Badge value="EXPIRED"/><strong>{number(m.expired)}</strong><ChevronRight size={15}/></Link></div>
              <ExpiryChart counts={data.expiry}/>
            </Panel>}
          <section className="decision-board" aria-labelledby="decision-heading">
            <div className="decision-head"><h2 id="decision-heading">Decision queue</h2><span>{label(user.role)}</span></div>
            <ul>{activity.map(item => <li key={item.name}><Link to={item.to}>
              <span className="decision-icon"><item.icon size={17}/></span><div><strong>{item.name}</strong><small>{item.note}</small></div>
              <span className="decision-value">{number(item.value)}</span><ChevronRight size={15}/>
            </Link></li>)}</ul>
          </section>
        </div>
        {!recipient && <section className="inventory-line" aria-label="Inventory position">
          <Link to="/inventory"><Boxes size={18}/><span>Active batches</span><strong>{number(m.batches)}</strong></Link>
          <Link to="/inventory"><PackageCheck size={18}/><span>Unreserved quantity</span><strong>{number(m.available)}</strong></Link>
          <Link to="/inventory"><ShieldCheck size={18}/><span>Eligible quantity</span><strong>{number(m.eligible)}</strong></Link>
          <div className="position-summary"><span>Eligibility by batch</span>
            {(['PASS','UNKNOWN_HOLD','FAIL'] as const).map(state => <span key={state}><Badge value={state}/><strong>{number(data.eligibility[state] ?? 0)}</strong></span>)}</div>
        </section>}
        <div className={`dashboard-grid${recipient ? ' recipient-board' : ''}`}>
          {!recipient && <div className="dashboard-stack">
            <Panel title="Next expiries" subtitle="Verified upcoming batches, earliest first" side={<MoreLink to="/expiry">All expiry dates</MoreLink>}>
              <Table rows={data.upcoming} columns={expiryColumns.filter(column => column.name !== 'Unreserved' && column.name !== 'Organization')}/>
            </Panel>
            {!donor && <Panel title="Request fulfillment" subtitle="Recorded demand and receipt quantities"><DemandProgress data={data.fulfillment}/></Panel>}
          </div>}
          <div className="dashboard-stack">
          <Panel title="Simulated redistribution" subtitle="Confirmed receipts recorded in this workspace" side={<MoreLink to="/transfers?status=RECEIVED">Receipts</MoreLink>}>
            <div className="receipt-figure"><strong>{number(m.completed_transfers)}</strong><span>completed simulated transfers</span></div>
            {!!data.simulated_receipts?.length && <ul className="receipt-units">{data.simulated_receipts.map(item => <li key={item.unit}>
              <strong>{number(item.quantity)}</strong> {label(item.unit)} <small>quantity received</small>
            </li>)}</ul>}
            <ReceiptChart activity={data.activity}/>
          </Panel>
          {user.role === 'PLATFORM_ADMIN' && <Panel title="Allocation research" subtitle={data.allocation_benchmark ? `${data.allocation_benchmark.dataset_size} synthetic scenarios · latest saved run` : 'Synthetic baseline comparison'}
            side={<MoreLink to={data.allocation_benchmark ? `/research/${data.allocation_benchmark.id}` : '/research'}>Research results</MoreLink>}>
            {data.allocation_benchmark ? <div className="benchmark-inline">{Object.entries(data.allocation_benchmark.strategies).map(([strategy,value]) =>
              <div key={strategy}><span>{strategy === 'MEDISHARE' ? 'MediShare' : strategy}</span><progress max={100} value={value} aria-label={strategy + ' fulfillment'}/><strong>{value}%</strong></div>)}</div>
              : <div className="receipt-day"><FlaskConical size={16}/><span>Run the allocation benchmark to compare all three strategies.</span></div>}
          </Panel>}
          </div>
        </div>
      </>
    }}</DataState>
  </>
}
