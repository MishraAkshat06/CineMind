import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { makeSessionId } from '../config/api'
import { AuthContext } from '../context/useAuth'
import DiscoverPage from '../pages/DiscoverPage'

const SAMPLE_MOVIES = [
  {
    movie_id: 101,
    title: 'Inception',
    year: 2010,
    runtime: 148,
    avg_rating: 4.5,
    genres: 'Sci-Fi|Thriller',
    overview: 'Dream heist thriller.',
    poster_path: '',
  },
  {
    movie_id: 102,
    title: 'Arrival',
    year: 2016,
    runtime: 116,
    avg_rating: 4.3,
    genres: 'Sci-Fi|Drama',
    overview: 'Linguist decodes alien language.',
    poster_path: '',
  },
]

function mockFetch(handlers) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url, opts) => {
      const path = String(url)
      if (path.includes('/me/recommendations')) {
        return { ok: true, json: async () => ({ movies: SAMPLE_MOVIES }) }
      }
      if (path.includes('/me/watchlist')) {
        return { ok: true, json: async () => ({ movies: [] }) }
      }
      if (path.includes('/me/sessions/') && path.includes('/messages')) {
        return {
          ok: true,
          json: async () => ({
            messages: [
              { role: 'user', content: 'old query' },
              { role: 'assistant', content: 'restored', movies: SAMPLE_MOVIES },
            ],
          }),
        }
      }
      if (path.includes('/me/sessions')) {
        return { ok: true, json: async () => ({ sessions: handlers?.sessions || [] }) }
      }
      if (path.includes('/me/feedback') && (!opts?.method || opts.method === 'GET')) {
        return {
          ok: true,
          json: async () => handlers?.initialFeedback || { liked: [], disliked: [] },
        }
      }
      if (path.includes('/me/feedback') && handlers?.feedback) {
        return handlers.feedback(JSON.parse(opts.body))
      }
      if (path.includes('/me/chat') && handlers?.chat) {
        return handlers.chat(JSON.parse(opts.body))
      }
      return { ok: true, json: async () => ({}) }
    }),
  )
}

function renderDiscover() {
  return render(
    <AuthContext.Provider value={{ accessToken: 'test-jwt', user: { email: 'u@example.com' } }}>
      <MemoryRouter>
        <DiscoverPage />
      </MemoryRouter>
    </AuthContext.Provider>,
  )
}

describe('DiscoverPage like/dislike & fallback flow', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('optimistically likes and rolls back on feedback API failure', async () => {
    mockFetch({
      feedback: () => ({ ok: false, status: 500, json: async () => ({}) }),
    })
    renderDiscover()

    const likeBtn = await screen.findByRole('button', { name: 'Like Inception' })
    fireEvent.click(likeBtn)

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Could not save like feedback. Reverted.')
    })
    expect(likeBtn).not.toHaveAttribute('aria-pressed', 'true')
  })

  it('removes disliked movie immediately and shows fallback banner when LLM falls back', async () => {
    mockFetch({
      feedback: () => ({ ok: true, json: async () => ({ status: 'saved', liked: false }) }),
      chat: () => ({
        ok: true,
        json: async () => ({
          reply: 'LLM assistant unavailable; showing personalised ML recommendations instead.',
          fallback: true,
          movies: [SAMPLE_MOVIES[1]],
        }),
      }),
    })
    renderDiscover()

    await screen.findByText('Inception')
    fireEvent.click(screen.getByRole('button', { name: 'Dislike Inception' }))

    await waitFor(() => {
      expect(screen.queryByText('Inception')).not.toBeInTheDocument()
    })
    expect(screen.getByText('Arrival')).toBeInTheDocument()

    const input = screen.getByPlaceholderText(/Ask for mind-bending sci-fi/i)
    fireEvent.change(input, { target: { value: 'recommend sci-fi' } })
    fireEvent.click(screen.getByRole('button', { name: 'Send chat message' }))

    await waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent(/LLM assistant unavailable/i)
    })
  })

  it('generates valid UUID v4 session IDs even without crypto.randomUUID', () => {
    const uuidRe = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i
    expect(makeSessionId()).toMatch(uuidRe)

    const origRandomUUID = globalThis.crypto?.randomUUID
    if (globalThis.crypto) {
      vi.spyOn(globalThis.crypto, 'randomUUID').mockImplementation(undefined)
    }
    try {
      expect(makeSessionId()).toMatch(uuidRe)
    } finally {
      if (origRandomUUID && globalThis.crypto) {
        globalThis.crypto.randomUUID.mockRestore()
      }
    }
  })

  it('loads liked/disliked state on mount and filters restored session movies', async () => {
    mockFetch({
      initialFeedback: { liked: [102], disliked: [101] },
      sessions: [{ id: '11111111-1111-4111-8111-111111111111', title: 'Past Chat' }],
    })
    renderDiscover()

    const likeArrival = await screen.findByRole('button', { name: 'Like Arrival' })
    expect(likeArrival).toHaveAttribute('aria-pressed', 'true')
    expect(screen.queryByText('Inception')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Past Chat' }))
    await waitFor(() => {
      expect(screen.getByText('restored')).toBeInTheDocument()
    })
    expect(screen.queryByText('Inception')).not.toBeInTheDocument()
    expect(screen.getByText('Arrival')).toBeInTheDocument()
  })
})
