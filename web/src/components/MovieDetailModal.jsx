import { X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { API_ENDPOINTS, authFetch } from '../config/api'
import { useAuth } from '../context/useAuth'
import Glass from './Glass'
import NeuButton from './NeuButton'
import './MovieDetailModal.css'

const TMDB_IMG_BASE = 'https://image.tmdb.org/t/p/w342'

function MovieDetailContent({ movie, onClose }) {
  const { accessToken } = useAuth()
  const panelRef = useRef(null)
  const onCloseRef = useRef(onClose)

  useEffect(() => {
    onCloseRef.current = onClose
  }, [onClose])
  const [details, setDetails] = useState(movie)
  const [loading, setLoading] = useState(Boolean(movie?.movie_id && accessToken))
  const [error, setError] = useState('')
  const [imgFailed, setImgFailed] = useState(false)

  useEffect(() => {
    if (!movie?.movie_id || !accessToken) return undefined
    let active = true
    authFetch(API_ENDPOINTS.meMovieDetails(movie.movie_id), accessToken)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(`HTTP ${res.status}`))))
      .then((data) => {
        if (active && data?.movies?.[0]) {
          setDetails((prev) => ({ ...prev, ...data.movies[0] }))
        }
      })
      .catch(() => {
        if (active) setError('Could not load extended cast details.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [movie?.movie_id, accessToken])

  useEffect(() => {
    const previousFocus = document.activeElement
    const panel = panelRef.current
    const focusables = panel?.querySelectorAll(
      'button:not([disabled]), a[href], input:not([disabled]), [tabindex]:not([tabindex="-1"])',
    )
    focusables?.[0]?.focus()

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        onCloseRef.current()
        return
      }
      if (event.key !== 'Tab' || !focusables || focusables.length === 0) return
      const first = focusables[0]
      const last = focusables[focusables.length - 1]
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => {
      window.removeEventListener('keydown', handleKeyDown)
      if (previousFocus && typeof previousFocus.focus === 'function') {
        previousFocus.focus()
      }
    }
  }, [])

  const posterPath = details?.poster_path
  const posterUrl =
    posterPath && posterPath.startsWith('/') && !imgFailed ? `${TMDB_IMG_BASE}${posterPath}` : ''

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <Glass
        ref={panelRef}
        tier="glass"
        className="modal-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="movie-modal-title"
      >
        <div className="modal-head">
          <h2 id="movie-modal-title">{details?.title}</h2>
          <NeuButton iconOnly aria-label="Close movie details" onClick={onClose}>
            <X size={18} aria-hidden="true" />
          </NeuButton>
        </div>

        <div className="modal-body">
          {posterUrl ? (
            <img
              src={posterUrl}
              alt={`${details.title} poster`}
              className="modal-poster"
              onError={() => setImgFailed(true)}
            />
          ) : (
            <div className="modal-poster-fallback" aria-hidden="true">
              <span>{details?.genres?.split('|')?.[0] || 'Movie'}</span>
            </div>
          )}

          <div className="modal-info">
            <div className="modal-meta">
              {details?.year && <span>{details.year}</span>}
              {details?.runtime && <span>{details.runtime} min</span>}
              {details?.avg_rating ? <span>★ {details.avg_rating}</span> : null}
              {details?.genres && <span>{details.genres.replaceAll('|', ' · ')}</span>}
            </div>

            <p className="modal-overview">
              {details?.overview || 'No plot overview available.'}
            </p>

            {loading && <p className="modal-cast">Loading cast...</p>}
            {details?.cast && (
              <p className="modal-cast">
                <strong>Cast:</strong> {details.cast}
              </p>
            )}
            {error && (
              <p className="neu-error" role="alert">
                {error}
              </p>
            )}
          </div>
        </div>
      </Glass>
    </div>
  )
}

export default function MovieDetailModal({ movie, onClose }) {
  if (!movie) return null
  return <MovieDetailContent key={movie.movie_id} movie={movie} onClose={onClose} />
}
