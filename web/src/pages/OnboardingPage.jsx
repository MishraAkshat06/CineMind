import { Star } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Glass from '../components/Glass'
import MovieCardSkeleton from '../components/MovieCardSkeleton'
import NeuButton from '../components/NeuButton'
import { API_ENDPOINTS, authFetch } from '../config/api'
import { useAuth } from '../context/useAuth'
import './OnboardingPage.css'

const GENRES = [
  'Action',
  'Adventure',
  'Animation',
  'Comedy',
  'Crime',
  'Documentary',
  'Drama',
  'Fantasy',
  'Horror',
  'Mystery',
  'Romance',
  'Sci-Fi',
  'Thriller',
]

export default function OnboardingPage() {
  const { accessToken, setProfile } = useAuth()
  const navigate = useNavigate()
  const [step, setStep] = useState(1)
  const [selectedGenres, setSelectedGenres] = useState([])
  const [movies, setMovies] = useState([])
  const [ratings, setRatings] = useState({})
  const [loading, setLoading] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const handleNextStep = async () => {
    setStep(2)
    if (movies.length > 0 || !accessToken) return
    setLoading(true)
    setError('')
    try {
      const res = await authFetch(API_ENDPOINTS.meOnboardingMovies, accessToken)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = await res.json()
      setMovies((data?.movies || []).slice(0, 12))
    } catch {
      setError('Could not load starter movies. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  const toggleGenre = (genre) => {
    setSelectedGenres((prev) =>
      prev.includes(genre) ? prev.filter((g) => g !== genre) : [...prev, genre],
    )
  }

  const handleFinish = async () => {
    setError('')
    const ratingPayload = Object.entries(ratings).map(([movieId, rating]) => ({
      movie_id: Number(movieId),
      rating: Number(rating),
    }))
    if (ratingPayload.length < 5) {
      setError('Please rate at least 5 movies so personalised recommendations can kick in.')
      return
    }
    setSubmitting(true)
    try {
      const res = await authFetch(API_ENDPOINTS.meOnboarding, accessToken, {
        method: 'POST',
        body: JSON.stringify({
          favorite_genres: selectedGenres,
          ratings: ratingPayload,
        }),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      setProfile((prev) => ({
        ...(prev || {}),
        favorite_genres: selectedGenres,
        onboarded: true,
        rated_count: ratingPayload.length,
      }))
      navigate('/discover', { replace: true })
    } catch {
      setError('Could not save onboarding preferences. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  const ratedCount = Object.keys(ratings).length

  return (
    <Glass tier="solid" className="onboard-card">
      <div>
        <h1 style={{ marginBottom: 'var(--space-2)' }}>
          {step === 1 ? 'Step 1: Pick your favourite genres' : 'Step 2: Rate ~10 movies'}
        </h1>
        <p style={{ color: 'var(--text-secondary)' }}>
          {step === 1
            ? 'Choose at least 1 genre so we know your taste.'
            : `Rate movies you have seen (${ratedCount} rated, minimum 5 for SVD fold-in).`}
        </p>
      </div>

      {step === 1 ? (
        <>
          <div className="genre-grid" role="group" aria-label="Favourite genres">
            {GENRES.map((genre) => {
              const selected = selectedGenres.includes(genre)
              return (
                <NeuButton
                  key={genre}
                  pressed={selected}
                  className={`genre-chip ${selected ? 'selected' : ''}`}
                  onClick={() => toggleGenre(genre)}
                >
                  {genre}
                </NeuButton>
              )
            })}
          </div>
          <div className="onboard-actions">
            <span />
            <NeuButton
              variant="accent"
              disabled={selectedGenres.length === 0}
              onClick={handleNextStep}
            >
              Next: Rate movies
            </NeuButton>
          </div>
        </>
      ) : (
        <>
          {loading ? (
            <div className="rate-grid">
              <MovieCardSkeleton count={6} />
            </div>
          ) : movies.length === 0 && !error ? (
            <p style={{ color: 'var(--text-muted)' }}>No starter movies found.</p>
          ) : (
            <div className="rate-grid">
              {movies.map((m) => {
                const current = ratings[m.movie_id] || 0
                return (
                  <Glass key={m.movie_id} tier="solid" className={`rate-item ${current ? 'rated' : ''}`}>
                    {m.poster_path?.startsWith('/') && (
                      <img
                        className="rate-poster"
                        src={`https://image.tmdb.org/t/p/w342${m.poster_path}`}
                        alt={`${m.title} poster`}
                        loading="lazy"
                      />
                    )}
                    <strong>
                      {m.title.replace(/\s*\(\d{4}\)\s*$/, '')} {m.year ? `(${m.year})` : ''}
                    </strong>
                    <span style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                      {m.genres?.replaceAll('|', ' · ')}
                    </span>
                    <div className="star-row" role="group" aria-label={`Rate ${m.title}`}>
                      {[1, 2, 3, 4, 5].map((star) => (
                        <button
                          key={star}
                          type="button"
                          className={`star-btn ${current >= star ? 'filled' : ''}`}
                          aria-label={`${star} stars for ${m.title}`}
                          aria-pressed={current === star}
                          onClick={() =>
                            setRatings((prev) => ({ ...prev, [m.movie_id]: star }))
                          }
                        >
                          <Star
                            size={16}
                            fill={current >= star ? 'currentColor' : 'none'}
                            aria-hidden="true"
                          />
                        </button>
                      ))}
                    </div>
                  </Glass>
                )
              })}
            </div>
          )}

          {error && (
            <p className="neu-error" role="alert">
              {error}
            </p>
          )}

          <div className="onboard-actions">
            <NeuButton onClick={() => setStep(1)} disabled={submitting}>
              Back
            </NeuButton>
            <NeuButton variant="accent" onClick={handleFinish} disabled={submitting}>
              {submitting ? 'Saving...' : 'Finish & Go to Discover'}
            </NeuButton>
          </div>
        </>
      )}
    </Glass>
  )
}
