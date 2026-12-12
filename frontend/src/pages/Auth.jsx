import { useState } from 'react'
import { api, errorMessage } from '../api'

export default function Auth({ mode, notice, onSwitch, onSuccess, onBack }) {
  const isLogin = mode === 'login'
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setError(null)
    if (!isLogin && form.password.length < 8) {
      setError('Password must be at least 8 characters.')
      return
    }
    setBusy(true)
    try {
      const payload = isLogin
        ? { email: form.email.trim(), password: form.password }
        : { name: form.name.trim(), email: form.email.trim(), password: form.password }
      const { data } = await api.post(isLogin ? '/auth/login' : '/auth/register', payload)
      onSuccess({ token: data.access_token, user: data.user })
    } catch (err) {
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <div className="page auth">
      <header className="topbar">
        <button type="button" className="btn btn-quiet" onClick={onBack}>
          Back
        </button>
        <span className="brand">
          <img src="/favicon.svg" alt="" width="28" height="28" />
          MediAI
        </span>
      </header>

      <main className="auth-main">
        <form className="auth-card" onSubmit={submit} noValidate>
          <h1>{isLogin ? 'Sign in' : 'Create your account'}</h1>
          <p className="muted">
            {isLogin ? 'Your scans and reports are saved to your account.' : 'Free. Your scans stay private to your account.'}
          </p>

          {notice && !error && <p className="alert alert-info">{notice}</p>}
          {error && (
            <p className="alert alert-error" role="alert">
              {error}
            </p>
          )}

          {!isLogin && (
            <label className="field">
              <span>Full name</span>
              <input autoComplete="name" value={form.name} onChange={set('name')} required minLength={2} />
            </label>
          )}
          <label className="field">
            <span>Email</span>
            <input type="email" autoComplete="email" value={form.email} onChange={set('email')} required />
          </label>
          <label className="field">
            <span>Password</span>
            <span className="password">
              <input
                type={showPassword ? 'text' : 'password'}
                autoComplete={isLogin ? 'current-password' : 'new-password'}
                value={form.password}
                onChange={set('password')}
                required
                minLength={isLogin ? 1 : 8}
              />
              <button type="button" className="btn-link" onClick={() => setShowPassword((v) => !v)}>
                {showPassword ? 'Hide' : 'Show'}
              </button>
            </span>
            {!isLogin && <small>At least 8 characters.</small>}
          </label>

          <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
            {busy ? (isLogin ? 'Signing in…' : 'Creating account…') : isLogin ? 'Sign in' : 'Create account'}
          </button>

          <p className="switch">
            {isLogin ? 'New here? ' : 'Already have an account? '}
            <button type="button" className="btn-link" onClick={() => onSwitch(isLogin ? 'register' : 'login')}>
              {isLogin ? 'Create an account' : 'Sign in'}
            </button>
          </p>
        </form>
      </main>
    </div>
  )
}
