import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import Glass from '../components/Glass'
import NeuButton from '../components/NeuButton'
import NeuInput from '../components/NeuInput'
import { useAuth } from '../context/useAuth'
import '../components/AuthCard.css'

export default function ResetPasswordPage() {
  const { updatePassword, isConfigured, user, recoveryMode } = useAuth()
  const navigate = useNavigate()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState('')
  const [status, setStatus] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setStatus('')

    if (password.length < 8) {
      setError('Password must be at least 8 characters.')
      return
    }
    if (password !== confirm) {
      setError('Passwords do not match.')
      return
    }

    setSubmitting(true)
    try {
      const { error: updateErr } = await updatePassword(password)
      if (updateErr) {
        setError(updateErr.message)
      } else {
        setStatus('Password updated! Redirecting to Discover...')
        setTimeout(() => navigate('/discover', { replace: true }), 1200)
      }
    } catch (err) {
      setError(err.message || 'Unable to update password.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-page">
      <Glass tier="glass" className="auth-card">
        <div className="auth-header">
          <h1>Set a new password</h1>
          <p className="auth-subtitle">
            {user
              ? 'Choose a new password (8+ characters) for your account.'
              : 'Open this page from your password reset email link to update your password.'}
          </p>
        </div>

        {!isConfigured && (
          <p className="auth-notice" role="status">
            Supabase env vars missing in <code>web/.env</code>.
          </p>
        )}

        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          <NeuInput
            label="New password"
            type="password"
            name="password"
            autoComplete="new-password"
            placeholder="••••••••"
            hint="Minimum 8 characters."
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <NeuInput
            label="Confirm new password"
            type="password"
            name="confirmPassword"
            autoComplete="new-password"
            placeholder="••••••••"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            error={error}
          />
          <NeuButton
            type="submit"
            variant="accent"
            fullWidth
            disabled={submitting || !isConfigured || (!user && !recoveryMode)}
          >
            {submitting ? 'Updating...' : 'Update password'}
          </NeuButton>
        </form>

        {status && (
          <p className="auth-notice" role="status">
            {status}
          </p>
        )}

        <p className="auth-switch">
          <Link to="/login">Back to sign in</Link>
        </p>
      </Glass>
    </div>
  )
}
