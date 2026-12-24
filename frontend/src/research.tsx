import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Activity, CalendarClock, Download, GitCompareArrows, Play, ScanLine } from 'lucide-react'
import { dateLabel, endpoint, label, number, useData, useWrite, type Data, type Page } from './api'
import { Back, DataState, Head, Panel, Paging, RowLink, Table, useFilters } from './ui'

const experiments = [
  {kind:'allocation',title:'Allocation benchmark',description:'Compare FIFO, EEFO and MediShare on identical feasible stock and demand.',method:'Fixed-seed scenarios use shared feasibility constraints. Fulfillment is allocated quantity divided by eligible demand.',icon:GitCompareArrows},
  {kind:'ocr',title:'OCR extraction',description:'Compare native OCR output with annotated synthetic labels.',method:'Tesseract extracts printed fields from generated English labels. Annotations define every expected value and ambiguous case.',icon:ScanLine},
  {kind:'eligibility',title:'Eligibility and expiry',description:'Check rule decisions and expiry alerts against known cases.',method:'Manually specified cases exercise expiry boundaries, explicit failures and missing evidence against a fixed clock and policy.',icon:CalendarClock},
  {kind:'audit',title:'Audit integrity',description:'Measure hash-chain checks and detect changes in isolated copies.',method:'Verify a generated chain, modify isolated payload copies and measure detection. API timings use serial in-process liveness requests.',icon:Activity},
]
interface AllocationMetrics {fulfillment_pct: number; allocated: number; eligible_demand: number; eligibility_violations: number; fragmentation: number; mean_ms: number}
const strategyName = (strategy: string) => strategy === 'MEDISHARE' ? 'MediShare' : strategy
const experimentName = (kind: unknown) => experiments.find(item => item.kind === kind)?.title ?? label(kind)

function Baselines({metrics}: {metrics: Record<string,AllocationMetrics>}) {
  return <div className="baseline-view">
    <div className="benchmark-inline">{Object.entries(metrics).map(([strategy,result]) =>
      <div key={strategy}><span>{strategyName(strategy)}</span><progress max={100} value={result.fulfillment_pct} aria-label={strategyName(strategy) + ' eligible-demand fulfillment'}/><strong>{result.fulfillment_pct}%</strong></div>)}</div>
    {metrics.MEDISHARE && metrics.EEFO && metrics.MEDISHARE.fulfillment_pct === metrics.EEFO.fulfillment_pct &&
      <p className="baseline-note">MediShare and EEFO matched on eligible-demand fulfillment in this run.</p>}
  </div>
}

export function Research() {
  const filter = useFilters()
  const query = useData<Page<Data>>('/research/experiments' + filter.query)
  const latest = useData<Page<Data>>('/research/experiments?kind=allocation&limit=1')
  const latestId = latest.data?.items[0]?.id
  const result = useData<Data>(`/research/experiments/${latestId}`, Boolean(latestId))
  const write = useWrite<Data>('Measured experiment saved')
  const navigate = useNavigate()
  const [running,setRunning] = useState('')
  const [error,setError] = useState('')
  function run(kind: string) {
    setRunning(kind);setError('')
    write.mutate({path:'/research/' + kind},{onSuccess:r => navigate(`/research/${r.id}`),onError:err => setError(err.message),onSettled:() => setRunning('')})
  }
  return <><Head eyebrow="Research" title="Research Laboratory" description="Reproduce the experiments, compare baselines and inspect the observations behind each result."/>
    <div className="lab-layout">
      <Panel title="Latest allocation comparison" variant="inspector" subtitle="Eligible-demand fulfillment measured on synthetic scenarios">
        <DataState query={latest}>{data => data.items.length ? <DataState query={result}>{runData =>
          <><Baselines metrics={runData.metrics as Record<string,AllocationMetrics>}/>
            <div className="lab-run"><span>{number(runData.dataset_size)} scenarios · Seed {String(runData.seed)}</span><Link className="btn" to={`/research/${runData.id}`}>Inspect run</Link></div>
          </>}</DataState> : <div className="prose">Run the allocation benchmark to generate the first measured comparison.</div>}</DataState>
      </Panel>
      <Panel title="Experiment protocols" className="protocols">{experiments.map(item => <section key={item.kind} className="protocol-row" aria-labelledby={`protocol-${item.kind}`}>
        <span className="protocol-icon"><item.icon size={16}/></span>
        <div><h3 id={`protocol-${item.kind}`}>{item.title}</h3><p>{item.description}</p></div>
        <button className="btn" disabled={Boolean(running)} onClick={() => run(item.kind)}><Play size={14}/>{running === item.kind ? 'Running…' : 'Run experiment'}</button>
      </section>)}</Panel>
    </div>
    {error && <div role="alert" className="form-error padded">{error}</div>}
    <Panel title="Saved experiment runs" variant="register"><DataState query={query}>{data => <><Table rows={data.items} columns={[
      {name:'Experiment',render:r => <RowLink to={`/research/${r.id}`} detail={String(r.dataset)}>{experimentName(r.kind)}</RowLink>},
      {name:'Sample count',render:r => number(r.dataset_size)},{name:'Seed',render:r => String(r.seed)},{name:'Completed',render:r => dateLabel(r.ended_at)}]}/>
      <Paging data={data} onPage={p => filter.set('page',p)}/></>}</DataState></Panel>
  </>
}
function format(value: unknown) {
  if (value === null || value === undefined) return '—'
  return typeof value === 'object' ? JSON.stringify(value) : String(value)
}
function RawCell({value}: {value: unknown}) {
  const content = format(value)
  if (content.length < 55) return <span>{content}</span>
  return <details className="raw-cell"><summary>{content.slice(0,44)}…</summary><pre>{typeof value === 'object' ? JSON.stringify(value,null,2) : content}</pre></details>
}

export function Experiment() {
  const {id} = useParams()
  const query = useData<Data>(`/research/experiments/${id}`)
  return <><Back to="/research">Research Laboratory</Back><DataState query={query}>{row => {
    const raw = row.raw as Data[]
    const names = [...new Set(raw.flatMap(item => Object.keys(item)))]
    const metrics = row.metrics as Data
    const kind = row.kind === 'ocr' ? 'OCR' : label(row.kind)
    return <><Head eyebrow={`Experiment #${id}`} title={`${kind} results`} description={`${row.dataset} · ${row.dataset_size} samples · seed ${row.seed}`}
      actions={<><a className="btn" href={endpoint + `/research/experiments/${id}/export?format=csv`}><Download size={16}/>CSV</a><a className="btn primary" href={endpoint + `/research/experiments/${id}/export`}><Download size={16}/>JSON</a></>}/>
      <Panel title="Measured metrics" variant="inspector">{
        row.kind === 'allocation' ? <><Baselines metrics={metrics as Record<string,AllocationMetrics>}/><Table rows={Object.entries(metrics).map(([id,group]) => ({id,...group as Data}))} columns={[
          {name:'Strategy',render:r => String(r.id)},{name:'Fulfillment',render:r => `${r.fulfillment_pct}%`},{name:'Allocated',render:r => number(r.allocated)},
          {name:'Eligible demand',render:r => number(r.eligible_demand)},{name:'Violations',render:r => number(r.eligibility_violations)},
          {name:'Fragments',render:r => number(r.fragmentation)},{name:'Mean ms',render:r => number(r.mean_ms)}]}/></>
        : <dl className="details">{Object.entries(metrics).map(([name,value]) => <div key={name}><dt>{label(name)}</dt><dd>{format(value)}</dd></div>)}</dl>}</Panel>
      <Panel title="Methodology and limitations"><div className="prose"><p>{experiments.find(item => item.kind === row.kind)?.method}</p><p>{String(row.limitations)}</p></div>
        <details className="disclosure"><summary>Run configuration</summary><pre>{JSON.stringify(row.configuration,null,2)}</pre></details></Panel>
      <Panel title="Raw observations" variant="register" subtitle={`${raw.length} observations · expand long fields to inspect their full value`}><Table rows={raw} columns={names.map(name => ({name:label(name),render:r => <RawCell value={r[name]}/>}))}/></Panel>
    </>
  }}</DataState></>
}
