import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import DeleteAccountModal from '../components/DeleteAccountModal'
import { ProtectedRoute } from '../components/RouteGuards'
import { AuthContext } from '../context/useAuth'
import DiscoverPage from '../pages/DiscoverPage'
import ResetPasswordPage from '../pages/ResetPasswordPage'

describe('Frontend bugfix regressions', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('RouteGuards shows retry error instead of skipping onboarding when profileError is true', () => {
    const refreshProfile = vi.fn()
    render(
      <AuthContext.Provider
        value={{
          user: { email: 'u@example.com' },
          loading: false,
          profileLoading: false,
          profile: null,
          profileError: true,
          refreshProfile,
        }}
      >
        <MemoryRouter initialEntries={['/discover']}>
          <Routes>
            <Route element={<ProtectedRoute requireOnboarded />}>
              <Route path="/discover" element={<div>Discover</div>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>,
    )
    expect(screen.getByRole('alert')).toHaveTextContent(/Could not verify your onboarding profile/i)
    expect(screen.queryByText('Discover')).not.toBeInTheDocument()
  })

  it('DeleteAccountModal resets confirmText when closed and reopened', () => {
    const { rerender } = render(
      <DeleteAccountModal open deleting={false} error="" onCancel={vi.fn()} onConfirm={vi.fn()} />,
    )
    const input = screen.getByLabelText('Confirmation')
    fireEvent.change(input, { target: { value: 'DELETE' } })
    expect(screen.getByRole('button', { name: 'Permanently delete account' })).toBeEnabled()

    rerender(
      <DeleteAccountModal open={false} deleting={false} error="" onCancel={vi.fn()} onConfirm={vi.fn()} />,
    )
    rerender(
      <DeleteAccountModal open deleting={false} error="" onCancel={vi.fn()} onConfirm={vi.fn()} />,
    )
    expect(screen.getByLabelText('Confirmation')).toHaveValue('')
    expect(screen.getByRole('button', { name: 'Permanently delete account' })).toBeDisabled()
  })

  it('ResetPasswordPage disables submit when no user or recovery session exists', () => {
    render(
      <AuthContext.Provider
        value={{ updatePassword: vi.fn(), isConfigured: true, user: null, recoveryMode: false }}
      >
        <MemoryRouter>
          <ResetPasswordPage />
        </MemoryRouter>
      </AuthContext.Provider>,
    )
    expect(screen.getByRole('button', { name: 'Update password' })).toBeDisabled()
  })

  it('DiscoverPage preserves query draft and does not append orphan bubble on 429', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url) => {
        const path = String(url)
        if (path.includes('/me/recommendations')) return { ok: true, json: async () => ({ movies: [] }) }
        if (path.includes('/me/watchlist')) return { ok: true, json: async () => ({ movies: [] }) }
        if (path.includes('/me/sessions')) return { ok: true, json: async () => ({ sessions: [] }) }
        if (path.includes('/me/feedback')) return { ok: true, json: async () => ({ liked: [], disliked: [] }) }
        if (path.includes('/me/chat')) {
          return {
            ok: false,
            status: 429,
            headers: { get: () => '30' },
            json: async () => ({ detail: 'Slow down.', retry_after: 30 }),
          }
        }
        return { ok: true, json: async () => ({}) }
      }),
    )

    render(
      <AuthContext.Provider value={{ accessToken: 'jwt', user: { email: 'u@example.com' } }}>
        <MemoryRouter>
          <DiscoverPage />
        </MemoryRouter>
      </AuthContext.Provider>,
    )

    const input = await screen.findByPlaceholderText(/Ask for mind-bending sci-fi/i)
    fireEvent.change(input, { target: { value: 'my draft query' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send chat message' }))

    await screen.findByRole('status')
    expect(input).toHaveValue('my draft query')
  })

  it('DiscoverPage shows HTTP status and server detail on /me/chat failure', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url) => {
        const path = String(url)
        if (path.includes('/me/recommendations')) return { ok: true, json: async () => ({ movies: [] }) }
        if (path.includes('/me/watchlist')) return { ok: true, json: async () => ({ movies: [] }) }
        if (path.includes('/me/sessions')) return { ok: true, json: async () => ({ sessions: [] }) }
        if (path.includes('/me/feedback')) return { ok: true, json: async () => ({ liked: [], disliked: [] }) }
        if (path.includes('/me/chat')) {
          return {
            ok: false,
            status: 503,
            statusText: 'Service Unavailable',
            json: async () => ({ detail: 'Backend warming up' }),
          }
        }
        return { ok: true, json: async () => ({}) }
      }),
    )

    render(
      <AuthContext.Provider value={{ accessToken: 'jwt', user: { email: 'u@example.com' } }}>
        <MemoryRouter>
          <DiscoverPage />
        </MemoryRouter>
      </AuthContext.Provider>,
    )

    const input = await screen.findByPlaceholderText(/Ask for mind-bending sci-fi/i)
    fireEvent.change(input, { target: { value: 'hello' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send chat message' }))

    await screen.findByRole('alert')
    expect(screen.getByRole('alert')).toHaveTextContent('Chat request failed (HTTP 503: Backend warming up).')
  })
})
