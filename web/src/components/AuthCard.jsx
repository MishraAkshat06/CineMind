import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/useAuth'
import Glass from './Glass'
import NeuButton from './NeuButton'
import NeuInput from './NeuInput'
import './AuthCard.css'

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export default function AuthCard({ mode = 'login' }) {
  const isSignup = mode === 'signup'
  const { signIn, signUp, resetPasswordForEmail, isConfigured } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const [forgotMode, setForgotMode] = useState(false)
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState({})
  const [authError, setAuthError] = useState('')
  const [notice, setNotice] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const validate = () => {
    const next = {}
    if (isSignup && !forgotMode && name.trim().length < 2) {
      next.name = 'Enter a display name (at least 2 characters).'
    }
    if (!EMAIL_RE.test(email.trim())) {
      next.email = 'Enter a valid email address.'
    }
    if (!forgotMode && password.length < 8) {
      next.password = 'Password must be at least 8 characters.'
    }
    setErrors(next)
    return Object.keys(next).length === 0
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setNotice('')
    setAuthError('')
    if (!validate()) return

    if (!isConfigured) {
      setAuthError('Supabase is not configured. Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to web/.env.')
      return
    }

    setSubmitting(true)
    try {
      if (forgotMode) {
        const { error } = await resetPasswordForEmail(email.trim())
        if (error) {
          setAuthError(error.message)
        } else {
          setNotice('Password reset link sent. Check your email inbox.')
        }
        return
      }

      if (isSignup) {
        const { data, error } = await signUp({
          email: email.trim(),
          password,
          displayName: name.trim(),
        })
        if (error) {
          setAuthError(error.message)
          return
        }
        if (data?.user && !data?.session) {
          setNotice(
            'Account created! Check your email inbox to confirm your address before signing in.',
          )
          return
        }
        navigate('/discover', { replace: true })
        return
      }

      const { error } = await signIn({ email: email.trim(), password })
      if (error) {
        setAuthError(error.message)
        return
      }
      const nextPath = location.state?.from || '/discover'
      navigate(nextPath, { replace: true })
    } catch (err) {
      setAuthError(err.message || 'Authentication request failed.')
    } finally {
      setSubmitting(false)
    }
  }

  const heading = forgotMode
    ? 'Reset password'
    : isSignup
      ? 'Create your account'
      : 'Welcome back'

  const subtitle = forgotMode
    ? 'Enter your account email to receive a password reset link.'
    : isSignup
      ? 'Start saving ratings, watchlists, and AI movie chats.'
      : 'Sign in to access your personalised CineMind feed.'

  return (
    <div className="auth-page">
      <Glass tier="glass" className="auth-card">
        <div className="auth-header">
          <h1>{heading}</h1>
          <p className="auth-subtitle">{subtitle}</p>
        </div>

        {!isConfigured && (
          <p className="auth-notice" role="status">
            Supabase not configured yet. Add keys in <code>web/.env</code> to sign in.
          </p>
        )}

        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          {isSignup && !forgotMode && (
            <NeuInput
              label="Display name"
              type="text"
              name="name"
              autoComplete="name"
              placeholder="Aarav Sharma"
              value={name}
              onChange={(e) => setName(e.target.value)}
              error={errors.name}
            />
          )}

          <NeuInput
            label="Email"
            type="email"
            name="email"
            autoComplete="email"
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            error={errors.email}
          />

          {!forgotMode && (
            <NeuInput
              label="Password"
              type="password"
              name="password"
              autoComplete={isSignup ? 'new-password' : 'current-password'}
              placeholder="••••••••"
              hint={isSignup ? 'Minimum 8 characters.' : ''}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              error={errors.password}
            />
          )}

          {!isSignup && (
            <div className="auth-row">
              <button
                type="button"
                className="auth-link-btn"
                onClick={() => {
                  setForgotMode((prev) => !prev)
                  setErrors({})
                  setAuthError('')
                  setNotice('')
                }}
              >
                {forgotMode ? 'Back to sign in' : 'Forgot password?'}
              </button>
            </div>
          )}

          <NeuButton type="submit" variant="accent" fullWidth disabled={submitting}>
            {submitting
              ? 'Please wait...'
              : forgotMode
                ? 'Send reset link'
                : isSignup
                  ? 'Create account'
                  : 'Sign in'}
          </NeuButton>
        </form>

        {authError && (
          <p className="neu-error" style={{ marginTop: 'var(--space-3)' }} role="alert">
            {authError}
          </p>
        )}

        {notice && (
          <p className="auth-notice" role="status">
            {notice}
          </p>
        )}

        <div className="auth-divider">
          <span>or</span>
        </div>

        <NeuButton
          fullWidth
          disabled
          title="Out of scope for W2 (email + password only)"
          aria-label="Continue with Google (out of scope for W2)"
        >
          Continue with Google (Out of scope — W2)
        </NeuButton>

        <p className="auth-switch">
          {isSignup ? (
            <>
              Already have an account? <Link to="/login">Sign in</Link>
            </>
          ) : (
            <>
              New to CineMind? <Link to="/signup">Create an account</Link>
            </>
          )}
        </p>
      </Glass>
    </div>
  )
}
