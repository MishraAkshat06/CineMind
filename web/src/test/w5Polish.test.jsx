import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import ErrorBoundary from '../components/ErrorBoundary'
import { AuthContext } from '../context/useAuth'
import DiscoverPage from '../pages/DiscoverPage'
import ProfilePage from '../pages/ProfilePage'

describe('W5 Safety & Polish UI', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows friendly 429 rate-limit banner with Retry-After on /me/chat', async () => {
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
            headers: { get: (k) => (k === 'Retry-After' ? '45' : null) },
            json: async () => ({ detail: 'Too many chat messages per minute.', retry_after: 45 }),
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

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent(
        'Too many chat messages per minute. Retry in 45s.',
      )
    })
  })

  it('renders ErrorBoundary fallback when child throws', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {})
    function Boom() {
      throw new Error('render crash')
    }
    render(
      <ErrorBoundary>
        <Boom />
      </ErrorBoundary>,
    )
    expect(screen.getByRole('alert')).toHaveTextContent('Something went wrong')
    spy.mockRestore()
  })

  it('gates account deletion behind typing DELETE and signs out on confirm', async () => {
    const signOut = vi.fn(async () => ({ error: null }))
    const fetchMock = vi.fn(async (url, opts) => {
      const path = String(url)
      if (path.includes('/me/ratings')) return { ok: true, json: async () => ({ ratings: [] }) }
      if (path.includes('/me/sessions')) return { ok: true, json: async () => ({ sessions: [] }) }
      if (path.includes('/me/account') && opts?.method === 'DELETE') {
        return { ok: true, json: async () => ({ status: 'deleted' }) }
      }
      return { ok: true, json: async () => ({}) }
    })
    vi.stubGlobal('fetch', fetchMock)

    render(
      <AuthContext.Provider
        value={{
          accessToken: 'jwt',
          user: { email: 'u@example.com' },
          profile: { display_name: 'Aarav', favorite_genres: ['Sci-Fi'] },
          setProfile: vi.fn(),
          signOut,
        }}
      >
        <MemoryRouter>
          <ProfilePage />
        </MemoryRouter>
      </AuthContext.Provider>,
    )

    await screen.findByText('No rated movies yet.')
    fireEvent.click(screen.getByRole('button', { name: 'Delete account' }))
    const confirmBtn = screen.getByRole('button', { name: 'Permanently delete account' })
    expect(confirmBtn).toBeDisabled()

    fireEvent.change(screen.getByLabelText('Confirmation'), { target: { value: 'DELETE' } })
    await waitFor(() => expect(confirmBtn).toBeEnabled())
    fireEvent.click(confirmBtn)

    await waitFor(() => {
      expect(signOut).toHaveBeenCalled()
    })
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/me/account'),
      expect.objectContaining({ method: 'DELETE' }),
    )
  })
})
