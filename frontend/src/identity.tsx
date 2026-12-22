import { ArrowRight, Building2, ClipboardCheck, PackageSearch, ShieldCheck, Truck } from 'lucide-react'

export const projectTitle = 'MediShare: Medicine Redistribution & Expiry Prevention'
const path = [
  {name:'Capture', description:'Read package evidence', icon:PackageSearch},
  {name:'Verify', description:'Check policy and expiry', icon:ClipboardCheck},
  {name:'Allocate', description:'Match eligible stock', icon:ShieldCheck},
  {name:'Transfer', description:'Confirm simulated receipt', icon:Truck},
]

export function HandoverMap() {
  return <section className="handover-map" aria-label="Simulated redistribution workflow">
    <div className="map-title"><Building2 size={17}/><span>From donor to recipient</span><span className="map-simulated">Simulation</span></div>
    <svg className="map-graphic" viewBox="0 0 600 220" fill="none" role="img" aria-labelledby="map-caption">
      <title id="map-caption">A medicine batch enters from the donor, passes a verification gate, and follows an accountable route to receipt. Unresolved evidence branches to hold.</title>
      <defs><pattern id="map-grid" width="22" height="22" patternUnits="userSpaceOnUse"><path d="M22 0H0v22" fill="none" stroke="#31493e" strokeWidth="1"/></pattern></defs>
      <rect width="600" height="220" fill="url(#map-grid)"/>
      <path d="M220 88V59m0 70v13c0 12 6 22 18 22h16" stroke="#8ca492" strokeWidth="1.5" strokeDasharray="5 5"/>
      <path d="M108 109h343m-18-7 9 7-9 7" stroke="#d7ec87" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"/>
      <g stroke="#d7ec87" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
        <rect x="50" y="79" width="60" height="60" rx="9" fill="#223c30"/>
        <rect x="64" y="94" width="32" height="30" rx="4"/><path d="M64 104h32m-21-10v10m12 8h3m-15 0h6"/>
        <path d="M198 109l22-22 22 22-22 22z" fill="#304a3a"/><path d="m213 109 5 5 10-11"/>
        <rect x="329" y="86" width="48" height="46" rx="7" fill="#223c30"/><path d="M342 102h22m-22 8h22m-22 8h13"/>
        <rect x="465" y="79" width="60" height="60" rx="9" fill="#d7ec87"/>
      </g>
      <path d="M480 122V100h30v22m-22 0v-9h14v9m-7-26v-6m-3 3h6" stroke="#233c31" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"/>
      <circle cx="220" cy="56" r="4" fill="#d7ec87"/><circle cx="254" cy="164" r="4" fill="#e9ac71"/>
      <g fill="#c6d5ca" fontSize="12" fontFamily="Segoe UI, sans-serif">
        <text x="51" y="159">Donor batch</text><text x="468" y="159">Recipient</text><text x="233" y="60">Verified evidence</text>
        <text x="265" y="169" fill="#f0bd8d">Hold for review</text>
      </g>
    </svg>
    <ol className="map-steps">{path.map(({name, description,icon:Icon}, index) =>
      <li key={name}><Icon size={17}/><div><strong>{name}</strong><span>{description}</span></div>{index < path.length-1 && <ArrowRight className="map-arrow" size={14}/>}</li>)}</ol>
  </section>
}
