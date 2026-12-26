import { ArrowRight, FileText } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { api, message, write, type Session } from '../api'
import { useAuth } from '../auth'
import { Brand, Notice } from '../ui'

export function AuthPage({ register = false }: { register?: boolean }) {
  const auth = useAuth()
  const location = useLocation()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const destination = typeof location.state?.from === 'string' &&
    /^\/documents\/\d+$/.test(location.state.from) ? location.state.from : '/'

  if (auth.user) return <Navigate replace to={destination} />

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPending(true)
    setError('')
    try {
      const data = Object.fromEntries(new FormData(event.currentTarget))
      auth.signIn(await api<Session>(register ? '/auth/register' : '/auth/login', write('POST', data)))
    } catch (error) {
      setError(message(error))
    } finally {
      setPending(false)
    }
  }

  return <main className="auth-layout">
    <aside className="auth-aside">
      <Brand />
      <div className="auth-story"><FileText size={32} strokeWidth={1.4} /><p>A place for<br />your words.</p><span>Write, organize and share documents in one workspace.</span></div>
    </aside>
    <section className="auth-main">
      <div className="mobile-brand"><Brand /></div>
      <form key={String(register)} onSubmit={submit} className="auth-form">
        <h1>{register ? 'Create your account' : 'Welcome back'}</h1>
        <p>{register ? 'Set up your DocSpace workspace.' : 'Sign in to your DocSpace workspace.'}</p>
        {error && <Notice text={error} />}
        {register && <label>Name<input name="name" autoComplete="name" required maxLength={80} /></label>}
        <label>Email<input name="email" type="email" autoComplete="email" required maxLength={254} /></label>
        <label>Password<input name="password" type="password" autoComplete={register ? 'new-password' : 'current-password'} required minLength={register ? 8 : 1} maxLength={128} /></label>
        <button className="button primary" disabled={pending}>{pending ? 'Please wait…' : register ? 'Create account' : 'Sign in'}<ArrowRight size={17} /></button>
        <p className="auth-switch">{register ? 'Already have an account?' : 'New to DocSpace?'} <Link state={location.state} onClick={() => setError('')} to={register ? '/login' : '/register'}>{register ? 'Sign in' : 'Create an account'}</Link></p>
      </form>
    </section>
  </main>
}
