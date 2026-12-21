import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../context/useAuth'
import Glass from './Glass'
import NeuButton from './NeuButton'

function AuthLoadingScreen() {
  return (
    <Glass tier="solid" style={{ padding: 'var(--space-6)', textAlign: 'center' }} role="status">
      Checking session...
    </Glass>
  )
}

export function ProtectedRoute({ requireOnboarded = false }) {
  const { user, loading, profile, profileLoading, profileError, refreshProfile } = useAuth()
  const location = useLocation()

  if (loading || (user && requireOnboarded && profileLoading)) {
    return <AuthLoadingScreen />
  }
  if (!user) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />
  }
  if (requireOnboarded && profileError && !profile) {
    return (
      <Glass tier="solid" style={{ padding: 'var(--space-6)', display: 'grid', gap: 'var(--space-3)' }} role="alert">
        <p style={{ color: 'var(--error)' }}>
          Could not verify your onboarding profile. Check your connection and retry.
        </p>
        <div>
          <NeuButton variant="accent" onClick={refreshProfile}>
            Retry
          </NeuButton>
        </div>
      </Glass>
    )
  }
  if (requireOnboarded && profile && !profile.onboarded) {
    return <Navigate to="/onboarding" replace />
  }
  return <Outlet />
}

export function OnboardingOnlyRoute() {
  const { user, loading, profile, profileLoading } = useAuth()

  if (loading || (user && profileLoading)) {
    return <AuthLoadingScreen />
  }
  if (!user) {
    return <Navigate to="/login" state={{ from: '/onboarding' }} replace />
  }
  if (profile?.onboarded) {
    return <Navigate to="/discover" replace />
  }
  return <Outlet />
}

export function PublicOnlyRoute() {
  const { user, loading, profile, profileLoading } = useAuth()

  if (loading || (user && profileLoading)) return <AuthLoadingScreen />
  if (user) {
    return <Navigate to={profile && !profile.onboarded ? '/onboarding' : '/discover'} replace />
  }
  return <Outlet />
}
