import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { Badge, Fields, Searchbox, Table, values } from './ui'
import { api } from './api'
import { transferActions } from './distribution'

afterEach(() => {cleanup();vi.unstubAllGlobals()})

describe('operational views', () => {
  it('renders a distinct hold state', () => {
    render(<Badge value="UNKNOWN_HOLD"/>)
    expect(screen.getByText('On hold').className).toContain('amber')
  })
  it('renders empty results without leaving a blank table', () => {
    render(<Table rows={[]} columns={[]} empty="No matching batches"/>)
    expect(screen.getByText('No matching batches')).toBeTruthy()
  })
  it('reports changes from the medicine search field', () => {
    const change = vi.fn()
    render(<Searchbox value="" onChange={change} placeholder="Search medicine"/>)
    fireEvent.change(screen.getByRole('textbox',{name:'Search medicine'}),{target:{value:'batch-26'}})
    expect(change).toHaveBeenCalledWith('batch-26')
  })
  it('serializes quantities as numbers and unset dates as null', () => {
    const specs = [{key:'quantity',label:'Quantity',type:'number'},{key:'expiry',label:'Expiry',type:'date'}]
    const result = vi.fn()
    render(<form onSubmit={event => {event.preventDefault();result(values(event.currentTarget,specs))}}><Fields specs={specs}/><button>Save</button></form>)
    fireEvent.change(screen.getByLabelText('Quantity'),{target:{value:'15'}})
    fireEvent.click(screen.getByRole('button',{name:'Save'}))
    expect(result).toHaveBeenCalledWith({quantity:15,expiry:null})
  })
  it('limits dispatch and receipt actions to the correct role and state', () => {
    const transfer = {source_id:1,destination_id:2,state:'RESERVED'}
    const donor = {id:2,role:'DONOR',org_id:1} as const
    const recipient = {id:3,role:'RECIPIENT',org_id:2} as const
    expect(transferActions(transfer,donor)).toContain('dispatch')
    expect(transferActions(transfer,recipient)).not.toContain('dispatch')
    expect(transferActions({...transfer,state:'DISPATCHED'},recipient)).toEqual(['receive','exception'])
    expect(transferActions({...transfer,state:'RECEIVED'},recipient)).toEqual([])
  })
  it('surfaces structured backend validation errors without leaking request data', async () => {
    vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response(JSON.stringify({detail:'Invalid',issues:[{field:'body.quantity',message:'Must be positive'}]}),
      {status:422,headers:{'content-type':'application/json'}})))
    await expect(api('/medicines','POST',{quantity:0})).rejects.toMatchObject({status:422,message:'quantity · Must be positive'})
  })
})
