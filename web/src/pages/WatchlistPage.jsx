import { useEffect, useState } from 'react'
import Glass from '../components/Glass'
import MovieCard from '../components/MovieCard'
import MovieCardSkeleton from '../components/MovieCardSkeleton'
import MovieDetailModal from '../components/MovieDetailModal'
import NeuButton from '../components/NeuButton'
import { API_ENDPOINTS, authFetch } from '../config/api'
import { useAuth } from '../context/useAuth'
import './WatchlistPage.css'

export default function WatchlistPage() {
  const { accessToken } = useAuth()
  const [movies, setMovies] = useState([])
  const [loading, setLoading] = useState(Boolean(accessToken))
  const [error, setError] = useState('')
  const [selectedMovie, setSelectedMovie] = useState(null)

  useEffect(() => {
    if (!accessToken) return undefined
    let active = true
    authFetch(API_ENDPOINTS.meWatchlist, accessToken)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(`HTTP ${res.status}`))))
      .then((data) => {
        if (active) setMovies(data?.movies || [])
      })
      .catch(() => {
        if (active) setError('Could not load your watchlist.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [accessToken])

  const handleRemove = async (movieId) => {
    const previous = movies
    setError('')
    setMovies((prev) => prev.filter((m) => m.movie_id !== movieId))
    try {
      const res = await authFetch(API_ENDPOINTS.meWatchlistItem(movieId), accessToken, {
        method: 'DELETE',
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
    } catch {
      setMovies(previous)
      setError('Could not remove movie from watchlist. Restored item.')
    }
  }

  return (
    <section>
      <h1 style={{ marginBottom: 'var(--space-2)' }}>Your Watchlist</h1>
      <p style={{ color: 'var(--text-secondary)' }}>
        Movies saved for later. Click any title for full cast and overview.
      </p>

      {error && (
        <p className="neu-error" style={{ marginTop: 'var(--space-3)' }} role="alert">
          {error}
        </p>
      )}

      {loading ? (
        <div className="watchlist-grid">
          <MovieCardSkeleton count={4} />
        </div>
      ) : movies.length === 0 ? (
        <Glass tier="solid" className="watchlist-empty">
          <p style={{ color: 'var(--text-secondary)' }}>
            Your watchlist is empty. Save movies from Discover to see them here.
          </p>
          <NeuButton to="/discover" variant="accent">
            Explore Discover
          </NeuButton>
        </Glass>
      ) : (
        <div className="watchlist-grid">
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
              inWatchlist
              whyRecommended={m.overview ? `${m.overview.slice(0, 95)}...` : 'Saved in your watchlist.'}
              onToggleWatchlist={handleRemove}
              onOpenDetails={() => setSelectedMovie(m)}
            />
          ))}
        </div>
      )}

      <MovieDetailModal movie={selectedMovie} onClose={() => setSelectedMovie(null)} />
    </section>
  )
}
