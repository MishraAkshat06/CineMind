import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { OnboardingOnlyRoute, ProtectedRoute } from '../components/RouteGuards'
import { AuthContext } from '../context/useAuth'
import LandingPage from '../pages/LandingPage'

function renderWithAuth(authValue, initialEntries) {
  return render(
    <AuthContext.Provider value={authValue}>
      <MemoryRouter initialEntries={initialEntries}>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route element={<OnboardingOnlyRoute />}>
            <Route path="/onboarding" element={<div>Onboarding Screen</div>} />
          </Route>
          <Route element={<ProtectedRoute requireOnboarded />}>
            <Route path="/discover" element={<div>Discover Screen</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  )
}

describe('Onboarding redirects & Landing CTA', () => {
  it('redirects non-onboarded user from /discover to /onboarding', () => {
    renderWithAuth(
      {
        user: { email: 'new@example.com' },
        loading: false,
        profileLoading: false,
        profile: { onboarded: false },
      },
      ['/discover'],
    )
    expect(screen.getByText('Onboarding Screen')).toBeInTheDocument()
  })

  it('redirects returning onboarded user from /onboarding to /discover', () => {
    renderWithAuth(
      {
        user: { email: 'old@example.com' },
        loading: false,
        profileLoading: false,
        profile: { onboarded: true },
      },
      ['/onboarding'],
    )
    expect(screen.getByText('Discover Screen')).toBeInTheDocument()
  })

  it('shows Go to Discover CTA on LandingPage when logged in', () => {
    renderWithAuth(
      {
        user: { email: 'old@example.com' },
        loading: false,
        profileLoading: false,
        profile: { onboarded: true },
      },
      ['/'],
    )
    expect(screen.getByRole('link', { name: 'Go to Discover' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Get started' })).not.toBeInTheDocument()
  })
})
