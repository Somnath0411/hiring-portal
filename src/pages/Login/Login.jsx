import { useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { homePathFor } from '../../utils/paths'
import './Login.css'

export default function Login() {
  const { user, login } = useAuth()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const fillCredentials = (demoEmail, demoPassword) => {
    setEmail(demoEmail)
    setPassword(demoPassword)
    setError('')
  }

  // Already signed in, or just signed in: go to the right dashboard.
  if (user) {
    const home = homePathFor(user.role)
    const from = location.state?.from
    return <Navigate to={from?.startsWith(home) ? from : home} replace />
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(email, password)
    } catch (err) {
      setError(err.message)
      setLoading(false)
    }
  }

  return (
    <main className="login container">
      <div className="login__panel">
        <h1 className="login__title">Log in</h1>
        <p className="muted">Admins land on the hiring dashboard. Employees see open roles.</p>

        <form className="stack" onSubmit={handleSubmit} noValidate>
          <div className="field">
            <label htmlFor="login-email">Email</label>
            <input
              id="login-email"
              type="email"
              className="input"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="username"
              required
            />
          </div>

          <div className="field">
            <label htmlFor="login-password">Password</label>
            <input
              id="login-password"
              type="password"
              className="input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </div>

          {error && <p className="alert alert--error" role="alert">{error}</p>}

          <button type="submit" className="btn btn-primary btn-block" disabled={loading || !email || !password}>
            {loading ? (
              <>
                <span className="spinner" aria-hidden="true" /> Logging in
              </>
            ) : (
              'Log in'
            )}
          </button>

          <div className="login__demo">
            <p className="login__demo-title">Quick demo login</p>
            <div className="login__demo-row">
              <span>Candidate</span>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => fillCredentials('candidate@hiringportal.com', 'Candidate@123')}
              >
                Fill candidate
              </button>
            </div>
            <div className="login__demo-row">
              <span>Admin</span>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => fillCredentials('admin@hiringportal.com', 'Admin@123')}
              >
                Fill admin
              </button>
            </div>
          </div>
        </form>

      </div>
    </main>
  )
}
