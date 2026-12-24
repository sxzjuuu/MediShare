import { ClipboardCheck, PackageSearch, ShieldCheck, Truck } from 'lucide-react'
import { Panel } from './ui'

export const projectTitle = 'MediShare: Medicine Redistribution & Expiry Prevention'
const steps = [
  {name:'Capture', description:'Read package evidence and record donor stock.', icon:PackageSearch},
  {name:'Verify', description:'Confirm expiry, storage, seal, and source evidence.', icon:ClipboardCheck},
  {name:'Allocate', description:'Match eligible batches with open requests.', icon:ShieldCheck},
  {name:'Transfer', description:'Record dispatch and simulated receipt.', icon:Truck},
]

export function HandoverWorkflow() {
  return <Panel title="Redistribution workflow" variant="section">
    <ol className="workflow-list">{steps.map(({name,description,icon:Icon}) =>
      <li key={name}><Icon size={17}/><div><strong>{name}</strong><p>{description}</p></div></li>
    )}</ol>
  </Panel>
}
