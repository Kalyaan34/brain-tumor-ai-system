import { useEffect, useState } from 'react'
import { loadSession, saveSession, setUnauthorizedHandler } from './api'
import Welcome from './pages/Welcome.jsx'
import Auth from './pages/Auth.jsx'
import Dashboard from './pages/Dashboard.jsx'

export default function App() {
  const [session, setSession] = useState(loadSession)
  const [authMode, setAuthMode] = useState(null) // 'login' | 'register' | null
  const [notice, setNotice] = useState(null)

  useEffect(() => {
    setUnauthorizedHandler(() => {
      saveSession(null)
      setSession(null)
      setAuthMode('login')
      setNotice('Your session has ended. Sign in again to continue.')
    })
  }, [])

  const signIn = (s) => {
    saveSession(s)
    setSession(s)
    setAuthMode(null)
    setNotice(null)
  }

  const signOut = () => {
    saveSession(null)
    setSession(null)
    setAuthMode(null)
  }

  if (session) return <Dashboard user={session.user} onSignOut={signOut} />
  if (authMode)
    return (
      <Auth
        key={authMode}
        mode={authMode}
        notice={notice}
        onSwitch={(m) => setAuthMode(m)}
        onSuccess={signIn}
        onBack={() => setAuthMode(null)}
      />
    )
  return <Welcome onLogin={() => setAuthMode('login')} onRegister={() => setAuthMode('register')} />
}
