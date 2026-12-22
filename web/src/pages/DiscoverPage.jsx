import { MessageSquarePlus, Send } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import Glass from '../components/Glass'
import MovieCard from '../components/MovieCard'
import MovieCardSkeleton from '../components/MovieCardSkeleton'
import MovieDetailModal from '../components/MovieDetailModal'
import NeuButton from '../components/NeuButton'
import { API_ENDPOINTS, authFetch, makeSessionId } from '../config/api'
import { useAuth } from '../context/useAuth'
import './DiscoverPage.css'

function extractWhyRecommended(title, reply, overview) {
  if (reply) {
    const lines = reply.split('\n').map((l) => l.trim()).filter(Boolean)
    const lowerTitle = title.toLowerCase()
    const cleanTitle = lowerTitle.replace(/\s*\(\d{4}\)\s*$/, '')
    const match = lines.find((line) => line.toLowerCase().includes(cleanTitle))?.replace(/^\s*\d+\.\s*/, '').replace(/\*\*/g, '')
    if (match) {
      return match.length > 140 ? `${match.slice(0, 137)}...` : match
    }
  }
  if (overview) {
    return overview.length > 110 ? `${overview.slice(0, 107)}...` : overview
  }
  return 'Recommended by CineMind hybrid ranker.'
}

export default function DiscoverPage() {
  const { accessToken } = useAuth()
  const [sessionId, setSessionId] = useState(() => makeSessionId())
  const [sessions, setSessions] = useState([])
  const [messages, setMessages] = useState([])
  const [movies, setMovies] = useState([])
  const [lastReply, setLastReply] = useState('')
  const [query, setQuery] = useState('')

  const [loadingMovies, setLoadingMovies] = useState(Boolean(accessToken))
  const [sending, setSending] = useState(false)
  const [wakingUp, setWakingUp] = useState(false)
  const [banner, setBanner] = useState('')
  const [error, setError] = useState('')

  const [likedIds, setLikedIds] = useState(() => new Set())
  const [dislikedIds, setDislikedIds] = useState(() => new Set())
  const [watchlistIds, setWatchlistIds] = useState(() => new Set())
  const [selectedMovie, setSelectedMovie] = useState(null)

  const wakeTimerRef = useRef(null)
  const chatEndRef = useRef(null)
  useEffect(() => { chatEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }) }, [messages, sending])

  const startWakeTimer = () => {
    clearTimeout(wakeTimerRef.current)
    wakeTimerRef.current = setTimeout(() => setWakingUp(true), 12000)
  }

  const stopWakeTimer = () => {
    clearTimeout(wakeTimerRef.current)
    setWakingUp(false)
  }

  useEffect(() => {
    if (!accessToken) return undefined
    let active = true
    const timer = setTimeout(() => {
      if (active) setWakingUp(true)
    }, 12000)

    Promise.all([
      authFetch(API_ENDPOINTS.meRecommendations(8), accessToken),
      authFetch(API_ENDPOINTS.meWatchlist, accessToken).catch(() => null),
      authFetch(API_ENDPOINTS.meSessions, accessToken).catch(() => null),
      authFetch(API_ENDPOINTS.meFeedback, accessToken).catch(() => null),
    ])
      .then(async ([recRes, wlRes, sessRes, fbRes]) => {
        if (!recRes.ok) throw new Error(`HTTP ${recRes.status}`)
        const recData = await recRes.json()
        if (!active) return

        let dislikedSet = new Set()
        if (fbRes?.ok) {
          const fbData = await fbRes.json()
          if (active) {
            setLikedIds(new Set(fbData?.liked || []))
            dislikedSet = new Set(fbData?.disliked || [])
            setDislikedIds(dislikedSet)
          }
        }

        setMovies((recData?.movies || []).filter((m) => !dislikedSet.has(m.movie_id)))
        if (recData?.note) setBanner(recData.note)

        if (wlRes?.ok) {
          const wlData = await wlRes.json()
          if (active) setWatchlistIds(new Set((wlData?.movies || []).map((m) => m.movie_id)))
        }
        if (sessRes?.ok) {
          const sessData = await sessRes.json()
          if (active) setSessions(sessData?.sessions || [])
        }
      })
      .catch(() => {
        if (active) {
          setError('Could not load initial recommendations. Check that the backend is running.')
        }
      })
      .finally(() => {
        clearTimeout(timer)
        if (active) {
          setWakingUp(false)
          setLoadingMovies(false)
        }
      })

    return () => {
      active = false
      clearTimeout(timer)
      clearTimeout(wakeTimerRef.current)
    }
  }, [accessToken])

  const handleSelectSession = async (id) => {
    setSessionId(id)
    setError('')
    setBanner('')
    try {
      const res = await authFetch(API_ENDPOINTS.meSessionMessages(id), accessToken)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = await res.json()
      const msgs = data?.messages || []
      setMessages(msgs)
      const lastAssistant = [...msgs].reverse().find((m) => m.role === 'assistant')
      setLastReply(lastAssistant?.content || '')
      setMovies(
        Array.isArray(lastAssistant?.movies)
          ? lastAssistant.movies.filter((m) => !dislikedIds.has(m.movie_id))
          : [],
      )
    } catch {
      setError('Could not load selected chat session.')
    }
  }

  const handleNewChat = () => {
    setSessionId(makeSessionId())
    setMessages([])
    setLastReply('')
    setBanner('')
    setError('')
  }

  const handleSend = async (event) => {
    event.preventDefault()
    const trimmed = query.trim()
    if (!trimmed || sending) return

    setSending(true)
    setQuery('')
    setMessages((prev) => [...prev, { role: 'user', content: trimmed }])
    setError('')
    setBanner('')
    startWakeTimer()

    try {
      const res = await authFetch(API_ENDPOINTS.meChat, accessToken, {
        method: 'POST',
        body: JSON.stringify({ session_id: sessionId, message: trimmed }),
      })
      if (res.status === 429) {
        const retryHeader = res.headers?.get?.('Retry-After')
        const body = await res.json().catch(() => ({}))
        const retrySec = body?.retry_after || retryHeader
        setBanner(
          `${body?.detail || 'Rate limit reached (429).'}${retrySec ? ` Retry in ${retrySec}s.` : ''}`,
        )
        setQuery(trimmed)
        setMessages((prev) => prev.slice(0, -1))
        return
      }
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        const reason = body?.detail || res.statusText || 'Unexpected error'
        throw new Error(`HTTP ${res.status}: ${reason}`)
      }
      const data = await res.json()
      if (data.fallback) {
        setBanner(
          `Fallback mode: ${data.reply || 'LLM assistant unavailable; showing personalised ML recommendations instead.'}`,
        )
      }
      const chatText = data.fallback
        ? 'Showing personalised ML recommendations while the assistant is offline.'
        : data.reply || ''
      setLastReply(chatText)
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', content: chatText, movies: data.movies || [] },
      ])
      if (Array.isArray(data.movies) && data.movies.length > 0) {
        setMovies(data.movies.filter((m) => !dislikedIds.has(m.movie_id)))
      }
      setSessions((prev) =>
        prev.some((s) => s.id === sessionId)
          ? prev
          : [{ id: sessionId, title: trimmed.slice(0, 60) }, ...prev],
      )
      // Sync feedback in case agent called save_feedback during chat
      authFetch(API_ENDPOINTS.meFeedback, accessToken)
        .then((fbRes) => (fbRes.ok ? fbRes.json() : null))
        .then((fbData) => {
          if (!fbData) return
          const nextDisliked = new Set(fbData.disliked || [])
          setLikedIds(new Set(fbData.liked || []))
          setDislikedIds(nextDisliked)
          setMovies((prev) => prev.filter((m) => !nextDisliked.has(m.movie_id)))
        })
        .catch(() => {})
    } catch (err) {
      setError(`Chat request failed (${err?.message || 'network error'}).`)
    } finally {
      stopWakeTimer()
      setSending(false)
    }
  }

  const handleLike = async (movieId) => {
    const wasLiked = likedIds.has(movieId)
    const nextLiked = !wasLiked
    setLikedIds((prev) => {
      const next = new Set(prev)
      if (nextLiked) next.add(movieId)
      else next.delete(movieId)
      return next
    })
    setError('')
    try {
      const res = await authFetch(API_ENDPOINTS.meFeedback, accessToken, {
        method: 'POST',
        body: JSON.stringify({ movie_id: movieId, liked: nextLiked }),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
    } catch {
      setLikedIds((prev) => {
        const next = new Set(prev)
        if (wasLiked) next.add(movieId)
        else next.delete(movieId)
        return next
      })
      setError('Could not save like feedback. Reverted.')
    }
  }

  const handleDislike = async (movieId) => {
    const removedMovie = movies.find((m) => m.movie_id === movieId)
    const wasLiked = likedIds.has(movieId)
    setMovies((prev) => prev.filter((m) => m.movie_id !== movieId))
    setLikedIds((prev) => {
      const next = new Set(prev)
      next.delete(movieId)
      return next
    })
    setDislikedIds((prev) => {
      const next = new Set(prev)
      next.add(movieId)
      return next
    })
    setError('')
    try {
      const res = await authFetch(API_ENDPOINTS.meFeedback, accessToken, {
        method: 'POST',
        body: JSON.stringify({ movie_id: movieId, liked: false }),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
    } catch {
      if (removedMovie) {
        setMovies((prev) => (prev.some((m) => m.movie_id === movieId) ? prev : [removedMovie, ...prev]))
      }
      if (wasLiked) {
        setLikedIds((prev) => {
          const next = new Set(prev)
          next.add(movieId)
          return next
        })
      }
      setDislikedIds((prev) => {
        const next = new Set(prev)
        next.delete(movieId)
        return next
      })
      setError('Could not save dislike feedback. Restored movie.')
    }
  }

  const handleToggleWatchlist = async (movieId) => {
    const wasIn = watchlistIds.has(movieId)
    setWatchlistIds((prev) => {
      const next = new Set(prev)
      if (wasIn) next.delete(movieId)
      else next.add(movieId)
      return next
    })
    setError('')
    try {
      const res = wasIn
        ? await authFetch(API_ENDPOINTS.meWatchlistItem(movieId), accessToken, { method: 'DELETE' })
        : await authFetch(API_ENDPOINTS.meWatchlist, accessToken, {
            method: 'POST',
            body: JSON.stringify({ movie_id: movieId }),
          })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
    } catch {
      setWatchlistIds((prev) => {
        const next = new Set(prev)
        if (wasIn) next.add(movieId)
        else next.delete(movieId)
        return next
      })
      setError('Could not update watchlist. Reverted.')
    }
  }

  return (
    <div className="discover-layout">
      <Glass as="aside" tier="solid" className="sessions-panel" aria-label="Saved chat sessions">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h2 style={{ fontSize: '1.05rem' }}>Chats</h2>
          <NeuButton iconOnly aria-label="New chat session" onClick={handleNewChat}>
            <MessageSquarePlus size={16} aria-hidden="true" />
          </NeuButton>
        </div>

        {sessions.length === 0 ? (
          <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
            No saved sessions yet. Send a message to start one.
          </p>
        ) : (
          <div className="sessions-list">
            {sessions.map((s) => (
              <NeuButton
                key={s.id}
                className={`session-item ${s.id === sessionId ? 'active' : ''}`}
                onClick={() => handleSelectSession(s.id)}
              >
                {s.title || 'Movie chat'}
              </NeuButton>
            ))}
          </div>
        )}
      </Glass>

      <div className="discover-main">
        <Glass tier="solid" className="chat-panel">
          <h1 style={{ fontSize: '1.35rem' }}>Discover Movies</h1>

          {messages.length > 0 && (
            <div className="chat-messages" aria-live="polite">
              {messages.map((msg, idx) => (
                <div key={idx} className={`chat-bubble ${msg.role}`}>
                  {String(msg.content || '').replace(/\*\*/g, '')}
                </div>
              ))}
              <div ref={chatEndRef} />
            </div>
          )}

          <form className="chat-form" onSubmit={handleSend}>
            <label htmlFor="discover-chat-input" className="sr-only">
              Ask CineMind for movie recommendations
            </label>
            <input
              id="discover-chat-input"
              type="text"
              className="chat-input"
              placeholder="Ask for mind-bending sci-fi under 2 hours, Hindi thrillers, or mood..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              disabled={sending}
            />
            <NeuButton
              type="submit"
              variant="accent"
              disabled={sending || !query.trim()}
              aria-label="Send chat message"
            >
              <Send size={16} aria-hidden="true" />
              <span>{sending ? 'Thinking...' : 'Ask'}</span>
            </NeuButton>
          </form>
        </Glass>

        {wakingUp && (
          <p className="banner-info" role="status">
            Waking up the server and warming up the semantic index...
          </p>
        )}

        {banner && (
          <p className="banner-warn" role="status">
            {banner}
          </p>
        )}

        {error && (
          <p className="neu-error" role="alert">
            {error}
          </p>
        )}

        {loadingMovies || sending ? (
          <div className="results-grid">
            <MovieCardSkeleton count={4} />
          </div>
        ) : movies.length === 0 ? (
          <Glass tier="solid" style={{ padding: 'var(--space-6)' }}>
            <p style={{ color: 'var(--text-secondary)' }}>
              No movies to display right now. Try asking for a genre, mood, or runtime filter.
            </p>
          </Glass>
        ) : (
          <div className="results-grid">
            {movies.map((m) => (
              <MovieCard
                key={m.movie_id}
                movieId={m.movie_id}
                title={m.title}
                year={m.year}
                runtime={m.runtime}
                rating={m.avg_rating}
                genre={m.genres}
                posterPath={m.poster_path}
                interactive
                liked={likedIds.has(m.movie_id)}
                inWatchlist={watchlistIds.has(m.movie_id)}
                whyRecommended={extractWhyRecommended(m.title, lastReply, m.overview)}
                onLike={handleLike}
                onDislike={handleDislike}
                onToggleWatchlist={handleToggleWatchlist}
                onOpenDetails={() => setSelectedMovie(m)}
              />
            ))}
          </div>
        )}
      </div>

      <MovieDetailModal movie={selectedMovie} onClose={() => setSelectedMovie(null)} />
    </div>
  )
}
