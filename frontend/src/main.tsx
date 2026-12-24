import React, { lazy, Suspense } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider, useQueryClient } from '@tanstack/react-query'
import { BrowserRouter, Link, Navigate, NavLink, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { Activity, ArrowRight, Bell, Boxes, Building2, CalendarClock, ChevronDown, ClipboardCheck, ClipboardList, FlaskConical, GitCompareArrows, LayoutDashboard, LogOut, Menu, ScanLine, Settings, ShieldCheck, Truck, Users, X, FileBarChart2, QrCode, Info } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useForm } from 'react-hook-form'
import { Toaster } from 'sonner'
import { z } from 'zod'
import { api, ApiError, label, useData, type Data, type Role, type User } from './api'
import { Brand, DataState, Head, Panel, ResearchNotice } from './ui'
import { Dashboard } from './dashboard'
import { BatchDetail, BatchEntry, Expiry, Inventory, Scanner, Verification, VerificationQueue } from './inventory'
import { Allocations, RequestDetail, RequestEditor, Requests, Traceability, TransferDetail, Transfers } from './distribution'
import { Audit, Notifications, OrganizationDetail, Organizations, Policy, Reports, UsersPage } from './governance'
import { HandoverWorkflow, projectTitle } from './identity'
import './style.css'

const Research = lazy(() => import('./research').then(module => ({ default: module.Research })))
const Experiment = lazy(() => import('./research').then(module => ({ default: module.Experiment })))
const all = ['PLATFORM_ADMIN', 'DONOR', 'RECIPIENT', 'VERIFIER'] as Role[]
const staff = ['PLATFORM_ADMIN', 'VERIFIER'] as Role[]
const stock = ['PLATFORM_ADMIN', 'DONOR', 'VERIFIER'] as Role[]
const demand = ['PLATFORM_ADMIN', 'RECIPIENT', 'VERIFIER'] as Role[]
const admin = ['PLATFORM_ADMIN'] as Role[]
const emailAddress = z.email()
const nav = [
  {title: 'Overview', items: [{name: 'Dashboard', to: '/', icon: LayoutDashboard, roles: all}]},
  {title: 'Operations', items: [
    {name: 'Inventory', to: '/inventory', icon: Boxes, roles: stock}, {name: 'Smart Scanner', to: '/scanner', icon: ScanLine, roles: ['DONOR']},
    {name: 'Verification', to: '/verification', icon: ClipboardCheck, roles: staff}, {name: 'Expiry Monitor', to: '/expiry', icon: CalendarClock, roles: stock}]},
  {title: 'Redistribution', items: [
    {name: 'Requests', to: '/requests', icon: ClipboardList, roles: demand}, {name: 'Allocations', to: '/allocations', icon: GitCompareArrows, roles: staff},
    {name: 'Approvals', to: '/approvals', icon: ShieldCheck, roles: staff}, {name: 'Transfers', to: '/transfers', icon: Truck, roles: all}]},
  {title: 'Governance', items: [
    {name: 'Organizations', to: '/organizations', icon: Building2, roles: all}, {name: 'Traceability', to: '/traceability', icon: QrCode, roles: all},
    {name: 'Audit Ledger', to: '/audit', icon: Activity, roles: admin}]},
  {title: 'Research', items: [{name: 'Research Laboratory', to: '/research', icon: FlaskConical, roles: admin},
    {name: 'Reports', to: '/reports', icon: FileBarChart2, roles: stock}]},
  {title: 'System', items: [{name: 'User Management', to: '/users', icon: Users, roles: admin},
    {name: 'Policy Settings', to: '/policy', icon: Settings, roles: admin}, {name: 'About MediShare', to: '/about', icon: Info, roles: all}]},
]
export function visibleNav(role: Role) {
  return nav.map(group => ({...group, items: group.items.filter(item => item.roles.includes(role))})).filter(group => group.items.length)
}

function Login() {
  const { register, handleSubmit, setValue, formState: {isSubmitting, errors} } = useForm<{email: string; password: string}>()
  const client = useQueryClient()
  const navigate = useNavigate()
  const config = useData<{demo: boolean}>('/system/config')
  const [error, setError] = useState('')
  const [selectedRole, setSelectedRole] = useState('')
  async function signIn(body: {email: string; password: string}) {
    setError('')
    try {
      const user = await api<User>('/auth/login', 'POST', body)
      client.removeQueries({predicate: query => query.queryKey[0] !== '/auth/me'})
      client.setQueryData(['/auth/me'], user)
      navigate('/', { replace: true })
    } catch (err) {
      setError((err as Error).message)
    }
  }
  return <div className="login"><header className="login-top"><Brand/><span>KGiSL Institute of Technology</span></header>
    <main className="login-main"><div className="login-layout">
    <form className="login-form" onSubmit={handleSubmit(signIn)} noValidate><div><p className="section-label">Medicine redistribution</p><h1>Sign in to MediShare</h1><p className="subtitle">Enter your organization or reviewer credentials.</p></div>
      <label className="field"><span>Email</span><input type="email" autoComplete="username" aria-invalid={!!errors.email}
        aria-describedby={errors.email ? 'email-error' : undefined} {...register('email', {required: 'Enter your email.',
        validate: value => emailAddress.safeParse(value).success || 'Enter a valid email address.'})}/>{errors.email && <small id="email-error" role="alert">{errors.email.message}</small>}</label>
      <label className="field"><span>Password</span><input type="password" autoComplete="current-password" aria-invalid={!!errors.password}
        aria-describedby={errors.password ? 'password-error' : undefined} {...register('password', {required: 'Enter your password.'})}/>{errors.password && <small id="password-error" role="alert">{errors.password.message}</small>}</label>
      {error && <p className="form-error" role="alert">{error}</p>}
      <button className="btn primary login-submit" disabled={isSubmitting}>{isSubmitting ? 'Signing in…' : 'Sign in'} <ArrowRight size={17}/></button>
    </form>
    <aside className="login-context"><ResearchNotice/>
      {config.data?.demo && <section className="demo-logins" aria-labelledby="demo-heading"><h2 id="demo-heading">Demo access</h2><p>Choose a role to fill in the form.</p><div>{([
        ['Admin','Manage operations and policy',Settings], ['Donor','Register stock and evidence',Boxes],
        ['Recipient','Request and receive stock',Truck], ['Verifier','Review eligibility and approvals',ClipboardCheck],
      ] as const).map(([role, description, RoleIcon]) => {
        return <button type="button" aria-pressed={selectedRole === role} key={role} aria-label={role} onClick={() => {
        setSelectedRole(role)
        setValue('email', role.toLowerCase() + '@medishare.test', {shouldValidate: true})
        setValue('password', 'MediShareDemo!2026', {shouldValidate: true})
      }}><RoleIcon size={16}/><span><strong>{role}</strong><small>{description}</small></span><ArrowRight size={14}/></button>})}</div></section>}
    </aside></div></main>
    <footer className="login-footer"><span><i className="status-dot"/>{config.data?.demo ? 'Synthetic data · Simulated transfers' : 'Research prototype · Simulated transfers'}</span><span>Department of Computer Science and Engineering</span></footer>
  </div>
}

function Access({user, roles, children}: {user: User; roles: Role[]; children: React.ReactNode}) {
  return roles.includes(user.role) ? children : <Head eyebrow="Access control" title="Unauthorized" description="Your current role does not have access to this workspace." actions={<Link className="btn" to="/">Return to dashboard</Link>}/>
}

function Shell({user}: {user: User}) {
  const current = useLocation()
  const navigate = useNavigate()
  const client = useQueryClient()
  const notifications = useData<{unread: number; items: Data[]}>('/notifications?limit=4')
  const config = useData<{demo: boolean}>('/system/config')
  const [open, setOpen] = useState(false)
  const [account, setAccount] = useState(false)
  const [notices, setNotices] = useState(false)
  const [error, setError] = useState('')
  const navigationButton = useRef<HTMLButtonElement>(null)
  const closeNavigationButton = useRef<HTMLButtonElement>(null)
  useEffect(() => { window.scrollTo(0, 0) }, [current.pathname])
  useEffect(() => {
    if (open) closeNavigationButton.current?.focus()
  }, [open])
  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 951px)')
    const dismissOnDesktop = () => { if (desktop.matches) setOpen(false) }
    desktop.addEventListener('change', dismissOnDesktop)
    return () => desktop.removeEventListener('change', dismissOnDesktop)
  }, [])
  function closeNavigation() {
    setOpen(false)
    requestAnimationFrame(() => navigationButton.current?.focus())
  }
  const groups = visibleNav(user.role)
  const match = groups.flatMap(group => group.items.map(item => ({...item, group: group.title})))
    .find(item => current.pathname === item.to || (item.to !== '/' && current.pathname.startsWith(item.to + '/')))
  async function signOut() {
    try {
      await api('/auth/logout', 'POST')
      client.setQueryData(['/auth/me'], null)
      await client.cancelQueries({predicate: query => query.queryKey[0] !== '/auth/me'})
      client.removeQueries({predicate: query => query.queryKey[0] !== '/auth/me'})
      navigate('/login', { replace: true })
    } catch (err) { setError((err as Error).message) }
  }
  return <div className="app-shell">
    <a className="skip" href="#workspace">Skip to workspace</a>
    {open && <button className="nav-overlay" tabIndex={-1} aria-label="Dismiss navigation" onClick={closeNavigation}/>}
    <aside className={'sidebar ' + (open ? 'open' : '')} onKeyDown={event => {if (event.key === 'Escape') closeNavigation()}}><div className="sidebar-brand"><Link to="/" aria-label="MediShare dashboard" onClick={() => setOpen(false)}><Brand/></Link><button ref={closeNavigationButton} className="icon-btn mobile" aria-label="Close navigation" onClick={closeNavigation}><X size={19}/></button></div>
      <nav aria-label="Main navigation">{groups.map(group => <div className="nav-group" key={group.title}><p>{group.title}</p>{group.items.map(item =>
        <NavLink key={item.to} to={item.to} end={item.to === '/'} onClick={() => setOpen(false)}><item.icon size={17}/><span>{item.name}</span></NavLink>
      )}</div>)}</nav><div className="side-footer"><span className="status-dot"/>{config.data?.demo ? 'Synthetic workspace' : 'Research workspace'}</div></aside>
    <div className="app-body" inert={open}><header className="topbar"><nav className="breadcrumbs" aria-label="Breadcrumb"><button ref={navigationButton} className="icon-btn mobile" aria-label="Open navigation" aria-expanded={open} onClick={() => setOpen(true)}><Menu size={20}/></button><span>{match?.group ?? 'Workspace'}</span><span className="crumb-slash" aria-hidden="true">/</span>{match && current.pathname !== match.to ? <Link to={match.to}>{match.name}</Link> : <strong aria-current="page">{match?.name ?? (current.pathname === '/notifications' ? 'Notifications' : current.pathname === '/account' ? 'Account' : 'Page')}</strong>}</nav>
      <div className="top-actions" onKeyDown={event => {if (event.key === 'Escape') {setNotices(false);setAccount(false)}}}><button type="button" className="icon-btn bell" aria-expanded={notices}
        aria-label={`Notifications, ${notifications.data?.unread ?? 0} unread`} onClick={() => {setNotices(!notices);setAccount(false)}}><Bell size={19}/>{Boolean(notifications.data?.unread) && <i/>}</button>
        {notices && <div className="account-menu notice-menu" onKeyDown={event => {if (event.key === 'Escape') setNotices(false)}}>
          <strong>Recent notifications</strong>
          {notifications.data?.items.map(item => <Link key={String(item.id)} to={String(item.link)} onClick={() => setNotices(false)}>
            {!item.read && <i className="status-dot"/>}{String(item.message)}</Link>)}
          {!notifications.data?.items.length && <p>No notifications to show.</p>}
          <Link to="/notifications" onClick={() => setNotices(false)}>View all notifications <ArrowRight size={15}/></Link>
        </div>}
        <button className="account-button" aria-label={`Account menu for ${user.name}`} aria-expanded={account} onClick={() => {setAccount(!account);setNotices(false)}}><span className="avatar">{user.name.split(' ').map(part => part[0]).slice(0, 2).join('')}</span><span className="account-name"><strong>{user.name}</strong><small>{label(user.role)}</small></span><ChevronDown size={13}/></button>
        {account && <div className="account-menu"><Link to="/account" onClick={() => setAccount(false)}><Settings size={16}/>Account</Link><button onClick={() => void signOut()}><LogOut size={16}/>Sign out</button>{error && <small role="alert">{error}</small>}</div>}
      </div></header><main id="workspace" tabIndex={-1} className="workspace"><Outlet/></main></div>
  </div>
}

function About({user, account = false}: {user: User; account?: boolean}) {
  return account ? <><Head eyebrow="System" title="Account" description="Your current workspace access."/><Panel title="Account details"><dl className="details"><div><dt>Name</dt><dd>{user.name}</dd></div><div><dt>Email</dt><dd>{user.email}</dd></div><div><dt>Role</dt><dd>{label(user.role)}</dd></div><div><dt>Organization</dt><dd>{user.organization ?? 'Independent staff'}</dd></div></dl></Panel></>
    : <><Head eyebrow="System" title="About MediShare" description={projectTitle}/><ResearchNotice/><div className="work-grid"><HandoverWorkflow/><Panel title="Project team" subtitle="KGiSL Institute of Technology · Computer Science and Engineering"><div className="prose"><p>Guide · Jaya Pratibha R</p><p>Sanjayganesh S, Sibi M, Saajahan A T and Vikranth S</p></div></Panel></div></>
}

function App() {
  const user = useData<User | null>('/auth/me')
  if (user.isPending) return <div className="app-loading"><Brand/><p role="status">Loading workspace…</p></div>
  if (user.isError && (!(user.error instanceof ApiError) || user.error.status !== 401)) return <DataState query={user}>{() => null}</DataState>
  if (!user.data) return <Routes><Route path="/login" element={<Login/>}/><Route path="*" element={<Navigate to="/login" replace/>}/></Routes>
  const active = user.data
  const guarded = (roles: Role[], page: React.ReactNode) => <Access user={active} roles={roles}>{page}</Access>
  return <Suspense fallback={<div className="app-loading" role="status">Loading workspace…</div>}><Routes>
    <Route path="/login" element={<Navigate to="/" replace/>}/>
    <Route element={<Shell user={active}/>}>
      <Route index element={<Dashboard user={active}/>}/>
      <Route path="inventory" element={guarded(stock, <Inventory user={active}/>)}/>
      <Route path="inventory/new" element={guarded(['DONOR'], <BatchEntry/>)}/>
      <Route path="inventory/:id" element={guarded(stock, <BatchDetail user={active}/>)}/>
      <Route path="inventory/:id/edit" element={guarded(['DONOR'], <BatchEntry edit/>)}/>
      <Route path="scanner" element={guarded(['DONOR'], <Scanner/>)}/>
      <Route path="verification" element={guarded(staff, <VerificationQueue/>)}/>
      <Route path="verification/:id" element={guarded(staff, <Verification user={active}/>)}/>
      <Route path="expiry" element={guarded(stock, <Expiry/>)}/>
      <Route path="requests" element={guarded(demand, <Requests user={active}/>)}/>
      <Route path="requests/new" element={guarded(['RECIPIENT'], <RequestEditor/>)}/>
      <Route path="requests/:id" element={guarded(demand, <RequestDetail user={active}/>)}/>
      <Route path="requests/:id/edit" element={guarded(['RECIPIENT'], <RequestEditor edit/>)}/>
      <Route path="allocations" element={guarded(staff, <Allocations user={active}/>)}/>
      <Route path="approvals" element={guarded(staff, <Transfers approvals/>)}/>
      <Route path="transfers" element={<Transfers/>}/>
      <Route path="transfers/:id" element={<TransferDetail user={active}/>}/>
      <Route path="traceability" element={<Traceability/>}/>
      <Route path="organizations" element={<Organizations user={active}/>}/>
      <Route path="organizations/:id" element={<OrganizationDetail user={active}/>}/>
      <Route path="audit" element={guarded(admin, <Audit/>)}/>
      <Route path="notifications" element={<Notifications/>}/>
      <Route path="research" element={guarded(admin, <Research/>)}/>
      <Route path="research/:id" element={guarded(admin, <Experiment/>)}/>
      <Route path="reports" element={guarded(stock, <Reports/>)}/>
      <Route path="users" element={guarded(admin, <UsersPage user={active}/>)}/>
      <Route path="policy" element={guarded(admin, <Policy/>)}/>
      <Route path="account" element={<About user={active} account/>}/>
      <Route path="about" element={<About user={active}/>}/>
      <Route path="*" element={<Head eyebrow="Workspace" title="Page not found" description="Choose a workspace from the navigation." actions={<Link className="btn" to="/">Return to dashboard</Link>}/>}/>
    </Route>
  </Routes></Suspense>
}

const client = new QueryClient({ defaultOptions: { queries: { staleTime: 20_000, refetchOnWindowFocus: false } } })
createRoot(document.getElementById('root')!).render(<React.StrictMode><QueryClientProvider client={client}><BrowserRouter><App/><Toaster position="bottom-right" richColors/></BrowserRouter></QueryClientProvider></React.StrictMode>)
