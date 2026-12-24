import { expect, test, type Page } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'

const directory = resolve('../review/screenshots')
const origin = 'http://localhost:5174'
const desktop = {width:1440,height:900}
const otherSizes = [
  ['laptop',{width:1280,height:800}], ['tablet',{width:1024,height:768}], ['mobile',{width:390,height:844}],
] as const
const roles = ['Admin','Donor','Recipient','Verifier'] as const
type Role = typeof roles[number]
type Row = {id:number; kind?:string; status?:string; state?:string; ref?:string}
type Shot = {file:string;path:string;role:string;width:number;height:number}
const shots: Shot[] = []
const signals: {role:string;kind:string;detail:string}[] = []
const issues: string[] = []

function observe(page: Page, role: string) {
  page.on('pageerror', error => issues.push(`${role} uncaught ${error.message}`))
  page.on('response', response => {
    if (response.status() < 400) return
    const urls = new URL(response.url())
    const status = response.status()
    const context = `${status} ${urls.pathname}`
    signals.push({role,kind:'HTTP',detail:context})
    const expected = (status === 401 && urls.pathname.endsWith('/auth/me'))
      || (status === 503 && urls.searchParams.get('q') === 'review-error-fixture')
    if (!expected) issues.push(`${role} unexpected response ${context}`)
  })
  page.on('requestfailed', request => {
    const failure = request.failure()?.errorText ?? ''
    signals.push({role,kind:'Request',detail:`${failure} ${new URL(request.url()).pathname}`})
    // Browser navigations cancel in-flight requests; connection and other transport failures are unexpected.
    if (failure !== 'net::ERR_ABORTED') issues.push(`${role} request failed ${failure} ${request.url()}`)
  })
  page.on('console', message => {
    if (!['warning','error'].includes(message.type())) return
    signals.push({role,kind:message.type(),detail:message.text()})
    if (message.type() === 'error' && !message.text().startsWith('Failed to load resource:')) {
      issues.push(`${role} console ${message.text()}`)
    }
  })
}

async function ready(page: Page) {
  await expect(page.getByRole('main').getByRole('heading',{level:1})).toBeVisible()
  await expect(page.getByRole('status',{name:'Loading',exact:true})).toHaveCount(0)
  await expect.poll(() => page.evaluate(() => document.fonts.status)).toBe('loaded')
}
async function capture(page: Page, role: string, key: string, device = 'desktop') {
  const view = page.viewportSize()!
  const width = await page.evaluate(() => {
    window.scrollTo(0, 0)
    return document.documentElement.scrollWidth
  })
  expect(width, `Page overflow on ${key} at ${view.width}px`).toBeLessThanOrEqual(view.width + 1)
  const file = `${device}/${role.toLowerCase()}/${key}.png`
  await page.screenshot({path:resolve(directory,file), fullPage:true, animations:'disabled'})
  shots.push({file,path:new URL(page.url()).pathname,role,width:view.width,height:view.height})
}
async function signIn(page: Page, role: Role) {
  await page.goto('/login')
  await page.getByRole('button',{name:role,exact:true}).click()
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await expect(page.getByRole('heading',{name:'Dashboard',exact:true})).toBeVisible()
  await ready(page)
}
async function go(page: Page, path: string) {
  await page.goto(path)
  await ready(page)
}
async function list(page: Page, path: string): Promise<Row[]> {
  const response = await page.request.get('/api/v1' + path)
  expect(response.ok(), path).toBeTruthy()
  return (await response.json()).items
}
async function navScreens(page: Page, role: Role) {
  const nav = page.getByRole('navigation',{name:'Main navigation'})
  const links = await nav.locator('a').evaluateAll(items => items.map(node => node.getAttribute('href')!))
  expect(links.length).toBeGreaterThan(5)
  for (const path of links) {
    await nav.locator(`a[href="${path}"]`).click()
    await expect(page).toHaveURL(origin + path)
    await ready(page)
    await capture(page,role,path.slice(1) || 'dashboard')
  }
  for (const path of ['/account','/notifications']) {
    if (path === '/account') {
      await page.getByRole('button',{name:/Account menu for/}).click()
      await page.getByRole('link',{name:'Account',exact:true}).click()
    } else {
      await page.getByRole('button',{name:/Notifications, /}).click()
      await capture(page,role,'notifications-dropdown')
      await page.getByRole('link',{name:'View all notifications'}).click()
    }
    await ready(page)
    await capture(page,role,path.slice(1))
  }
}

test('visual review of the role workspaces, interaction states and responsive routes', async ({browser}) => {
  mkdirSync(directory,{recursive:true})
  const pages = {} as Record<Role,Page>
  const sessions = await Promise.all(roles.map(() => browser.newContext({viewport:desktop, acceptDownloads:true})))
  try {
    for (const [index,role] of roles.entries()) {
      const page = await sessions[index]!.newPage()
      pages[role] = page
      observe(page,role)
      if (role === 'Admin') {
        await page.goto('/login')
        await page.getByRole('button',{name:'Admin',exact:true}).waitFor()
        await capture(page,'public','login')
        await page.getByRole('button',{name:'Sign in',exact:true}).click()
        await expect(page.getByRole('alert').filter({hasText:'Enter your email'})).toBeVisible()
        await capture(page,'public','login-validation')
      }
      await signIn(page,role)
    }
    const {Admin:admin,Donor:donor,Verifier:verifier} = pages

    // Create an actual OCR-backed intake only in the disposable review database.
    await go(donor,'/scanner')
    await capture(donor,'Donor','scanner-empty')
    await donor.getByLabel('Select package image').setInputFiles('../research/fixtures/label-01.png')
    await expect(donor.getByAltText('Selected package')).toBeVisible()
    await capture(donor,'Donor','scanner-preview')
    await donor.getByRole('button',{name:'Run OCR'}).click()
    await expect(donor.getByRole('cell',{name:'AT2601',exact:true}).first()).toBeVisible()
    await capture(donor,'Donor','scanner-result')
    await donor.getByRole('button',{name:'Review fields in batch form'}).click()
    await expect(donor.getByLabel('Batch number')).toHaveValue('AT2601')
    await donor.getByLabel('Strength').fill('5 mg')
    await donor.getByLabel('Dosage form').selectOption('Tablet')
    await donor.getByLabel('Quantity unit').selectOption('Strip')
    await donor.getByRole('spinbutton',{name:'Quantity',exact:false}).fill('25')
    await capture(donor,'Donor','batch-add-from-scan')
    await donor.getByRole('button',{name:'Save batch'}).click()
    await expect(donor.getByRole('button',{name:'Submit for verification',exact:true})).toBeVisible()
    const capturedBatch = Number(donor.url().split('/').at(-1))
    await donor.getByRole('button',{name:'Submit for verification',exact:true}).click()
    await expect(donor.getByRole('dialog',{name:'Submit this batch?'})).toBeVisible()
    await capture(donor,'Donor','verification-submit-dialog')
    await donor.getByRole('dialog').getByRole('button',{name:'Submit for verification'}).click()
    await expect(donor.getByRole('dialog')).toHaveCount(0)

    await go(verifier,`/verification/${capturedBatch}`)
    await expect(verifier.getByAltText('Captured medicine package')).toBeVisible()
    await verifier.getByRole('button',{name:'Zoom in'}).click()
    await verifier.getByRole('button',{name:'Rotate'}).click()
    await verifier.getByRole('button',{name:'Rotate'}).click()
    await verifier.getByRole('button',{name:'Rotate'}).click()
    await verifier.getByRole('button',{name:'Rotate'}).click()
    await capture(verifier,'Verifier','verification-evidence')
    await go(admin,`/verification/${capturedBatch}`)
    await capture(admin,'Admin','verification-readonly')

    // Generate measured results for the laboratory and report screens.
    await go(admin,'/research')
    for (const [title,resultHeading] of [
      ['OCR extraction','OCR results'], ['Eligibility and expiry','Eligibility results'],
      ['Allocation benchmark','Allocation results'], ['Audit integrity','Audit results'],
    ] as const) {
      const protocol = admin.getByRole('region',{name:title,exact:true})
      await protocol.getByRole('button',{name:'Run experiment'}).click()
      await expect(admin).toHaveURL(/\/research\/\d+$/)
      await expect(admin.getByRole('heading',{name:resultHeading,exact:true})).toBeVisible()
      await ready(admin)
      const run = admin.url().split('/').at(-1)!
      await capture(admin,'Admin',`experiment-${title.toLowerCase().replaceAll(' ','-')}`)
      const download = admin.waitForEvent('download')
      await admin.getByRole('link',{name:'CSV',exact:true}).click()
      expect((await download).suggestedFilename()).toBe(`experiment-${run}.csv`)
      await go(admin,'/research')
    }

    for (const role of roles) await navScreens(pages[role],role)

    const routes: Array<[Role,string,string]> = []
    for (const role of roles) {
      const page = pages[role]
      const organizations = await list(page,'/organizations')
      const transferRows = await list(page,'/transfers')
      if (organizations[0]) routes.push([role,`/organizations/${organizations[0].id}`,'organization-profile'])
      if (transferRows[0]) routes.push([role,`/transfers/${transferRows[0].id}`,'transfer-detail'])
      if (role !== 'Recipient') {
        const batch = (await list(page,'/medicines'))[0]!
        routes.push([role,`/inventory/${batch.id}`,'batch-detail'])
        if (role === 'Donor') routes.push([role,'/inventory/new','batch-add'],[role,`/inventory/${batch.id}/edit`,'batch-edit'])
      }
      if (role !== 'Donor') {
        const request = (await list(page,'/requests?status=OPEN'))[0]!
        routes.push([role,`/requests/${request.id}`,'request-detail'])
        if (role === 'Recipient') routes.push([role,'/requests/new','request-add'],[role,`/requests/${request.id}/edit`,'request-edit'])
      }
    }
    for (const [role,path,key] of routes) {
      await go(pages[role],path)
      await capture(pages[role],role,key)
    }
    await go(donor,`/inventory/${capturedBatch}`)
    for (const tab of ['Stock Movements','Review History']) {
      await donor.getByRole('button',{name:tab,exact:true}).click()
      await capture(donor,'Donor',tab.toLowerCase().replaceAll(' ','-'))
    }
    await go(admin,'/organizations')
    await admin.getByRole('button',{name:'Register organization',exact:true}).click()
    await expect(admin.getByLabel('Organization name')).toBeVisible()
    await capture(admin,'Admin','organization-register')
    await go(admin,'/users')
    await admin.getByRole('button',{name:'Create account',exact:true}).click()
    await expect(admin.getByLabel('Full name')).toBeVisible()
    await capture(admin,'Admin','user-create')

    await go(admin,'/allocations')
    const eligibleRequest = await admin.getByRole('checkbox',{name:/Select request/}).count()
    expect(eligibleRequest).toBeGreaterThan(0)
    await admin.getByRole('checkbox',{name:/Select request/}).first().check()
    await admin.getByRole('button',{name:'Preview allocation'}).click()
    await expect(admin.getByRole('heading',{name:'Allocation preview'})).toBeVisible()
    await capture(admin,'Admin','allocation-preview')
    await go(verifier,'/approvals')
    const proposal = (await list(verifier,'/transfers?status=PENDING_APPROVAL'))[0]!
    await go(verifier,`/transfers/${proposal.id}`)
    await verifier.getByRole('button',{name:'Approve',exact:true}).click()
    await expect(verifier.getByRole('dialog',{name:'Approve?'})).toBeVisible()
    await capture(verifier,'Verifier','approval-dialog')
    await verifier.keyboard.press('Escape')
    await expect(verifier.getByRole('dialog')).toHaveCount(0)
    await go(admin,'/audit')
    await admin.getByRole('button',{name:'Verify chain'}).click()
    await expect(admin.getByText('Chain integrity verified')).toBeVisible()
    await admin.getByRole('button',{name:/^#\d+$/}).first().click()
    await expect(admin.getByRole('heading',{name:/^Event #\d+$/})).toBeVisible()
    await capture(admin,'Admin','audit-verified')
    await go(donor,'/traceability')
    const delivery = (await list(donor,'/transfers')).find(row => row.ref)!
    await donor.getByLabel('Transfer reference').fill(delivery.ref!)
    await donor.getByRole('button',{name:'Look up transfer'}).click()
    await expect(donor.getByRole('heading',{name:'Event timeline'})).toBeVisible()
    await capture(donor,'Donor','traceability-result')
    const qrDownload = donor.waitForEvent('download')
    await go(donor,`/transfers/${delivery.id}`)
    await donor.getByRole('link',{name:'Download QR'}).click()
    expect((await qrDownload).suggestedFilename()).toMatch(/\.png$/)
    await go(admin,'/expiry')
    await admin.getByRole('button',{name:/^Critical/}).click()
    await admin.getByRole('button',{name:'Calendar view'}).click()
    await expect(admin.getByRole('heading',{name:'Expiry calendar'})).toBeVisible()
    await capture(admin,'Admin','expiry-calendar')

    await go(admin,'/inventory')
    await Promise.all([
      admin.waitForResponse(response => response.url().includes('/api/v1/medicines?') && response.url().includes('sort=expiry') && response.ok()),
      admin.getByRole('button',{name:'Expiry',exact:true}).click(),
    ])
    await expect(admin.getByRole('columnheader',{name:'Expiry',exact:true})).toHaveAttribute('aria-sort','ascending')
    await expect(admin.getByRole('combobox',{name:'Sort inventory'})).toHaveValue('expiry')
    const search = admin.getByRole('textbox',{name:'Search medicine or batch'})
    await search.fill('NoMatchingReviewBatch')
    await expect(admin.getByText('No records to show')).toBeVisible()
    await capture(admin,'Admin','inventory-empty')
    let releaseLoading: (() => void) | undefined
    const loadingGate = new Promise<void>(resolveGate => {releaseLoading = resolveGate})
    await admin.route('**/api/v1/medicines?**q=review-loading-fixture**',async route => {await loadingGate;await route.continue()})
    await search.fill('review-loading-fixture')
    try {
      await expect(admin.getByRole('status',{name:'Loading',exact:true})).toBeVisible()
      await capture(admin,'Admin','inventory-loading')
    } finally {releaseLoading?.()}
    await expect(admin.getByText('No records to show')).toBeVisible()
    await admin.route('**/api/v1/medicines?**q=review-error-fixture**',route =>
      route.fulfill({status:503,json:{detail:'Simulated unavailable inventory for the visual review.'}}))
    await search.fill('review-error-fixture')
    await expect(admin.getByRole('alert').getByText('Unable to load')).toBeVisible()
    await capture(admin,'Admin','inventory-error')
    await admin.unroute('**/api/v1/medicines?**q=review-error-fixture**')
    await admin.getByRole('button',{name:'Try again'}).click()
    await expect(admin.getByText('No records to show')).toBeVisible()
    await go(donor,'/research')
    await expect(donor.getByRole('heading',{name:'Unauthorized'})).toBeVisible()
    await capture(donor,'Donor','access-denied')
    await go(admin,'/missing-review-page')
    await capture(admin,'Admin','page-not-found')

    const responsive: Array<[Role,string,string]> = [
      ['Admin','/','dashboard'], ['Donor','/','dashboard'], ['Recipient','/','dashboard'], ['Verifier','/','dashboard'],
      ['Admin','/inventory','inventory'], ['Donor','/scanner','scanner'], ['Verifier',`/verification/${capturedBatch}`,'verification-evidence'],
      ['Recipient','/requests/new','request-form'], ['Admin','/expiry','expiry'], ['Admin','/research','research'], ['Donor',`/transfers/${delivery.id}`,'transfer-detail'],
    ]
    for (const [device,size] of otherSizes) {
      const login = await browser.newPage({viewport:size})
      observe(login,'public')
      await login.goto('/login')
      await login.getByRole('button',{name:'Admin',exact:true}).waitFor()
      await capture(login,'public','login',device)
      await login.close()
      for (const [role,path,key] of responsive) {
        const page = pages[role]
        await page.setViewportSize(size)
        await go(page,path)
        await capture(page,role,key,device)
      }
      if (device === 'mobile') {
        await admin.getByRole('button',{name:'Open navigation'}).click()
        await expect(admin.getByRole('button',{name:'Close navigation'})).toBeFocused()
        await capture(admin,'Admin','navigation-open',device)
        await admin.keyboard.press('Escape')
        await expect(admin.getByRole('button',{name:'Open navigation'})).toBeFocused()
        await go(admin,'/inventory')
        await expect(admin.getByRole('region',{name:'Horizontally scrollable table'})).toBeVisible()
      }
    }
    expect(issues).toEqual([])
  } finally {
    writeFileSync(resolve(directory,'manifest.json'),JSON.stringify({screenshots:shots,signals,issues},null,2)+'\n')
    await Promise.all(sessions.map(session => session.close()))
  }
})
