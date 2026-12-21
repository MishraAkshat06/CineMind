import { motion, useReducedMotion } from 'framer-motion'
import { Bookmark, Clock, Info, Star, ThumbsDown, ThumbsUp } from 'lucide-react'
import { useState } from 'react'
import Glass from './Glass'
import NeuButton from './NeuButton'
import './MovieCard.css'

const TMDB_IMG_BASE = 'https://image.tmdb.org/t/p/w342'

export default function MovieCard({
  movieId,
  title,
  year,
  runtime,
  rating,
  genre,
  posterPath = '',
  posterGradient = 'linear-gradient(135deg, #164e63 0%, #4c1d95 100%)',
  isSample = false,
  interactive = false,
  whyRecommended = 'Sample card layout — live recommendations load after sign-in.',
  liked = false,
  disliked = false,
  inWatchlist = false,
  onLike,
  onDislike,
  onToggleWatchlist,
  onOpenDetails,
}) {
  const shouldReduceMotion = useReducedMotion()
  const [imgFailed, setImgFailed] = useState(false)
  const showPoster = !isSample && posterPath && posterPath.startsWith('/') && !imgFailed
  const firstGenre = genre ? String(genre).split('|')[0] : 'Film'

  return (
    <motion.article
      whileHover={shouldReduceMotion ? undefined : { y: -4 }}
      transition={{ duration: 0.18 }}
    >
      <Glass tier="solid" className="movie-card">
        <div className="movie-poster-wrap">
          {showPoster ? (
            <img
              src={`${TMDB_IMG_BASE}${posterPath}`}
              alt={`${title} poster`}
              className="movie-poster-img"
              loading="lazy"
              onError={() => setImgFailed(true)}
            />
          ) : (
            <div
              className="movie-poster-placeholder"
              style={{ background: posterGradient }}
              aria-hidden="true"
            />
          )}
          {isSample && <span className="movie-sample-badge">Sample</span>}
          <span className="movie-genre-chip">{firstGenre}</span>
        </div>

        {interactive && onOpenDetails ? (
          <button
            type="button"
            className="movie-title-btn"
            onClick={() => onOpenDetails(movieId)}
          >
            {title}
          </button>
        ) : (
          <h3 className="movie-title">{title}</h3>
        )}

        <div className="movie-meta">
          {year && <span>{year}</span>}
          {runtime && (
            <span className="movie-meta-item">
              <Clock size={14} aria-hidden="true" />
              <span>{runtime} min</span>
            </span>
          )}
          <span className="movie-meta-item">
            <Star size={14} aria-hidden="true" />
            <span>{rating ?? '—'}</span>
          </span>
        </div>

        <p className="movie-preview-note">{whyRecommended}</p>

        <div className="movie-actions">
          <NeuButton
            iconOnly
            disabled={!interactive}
            pressed={liked}
            className={liked ? 'movie-action-active' : ''}
            aria-label={interactive ? `Like ${title}` : `Like ${title} (preview only)`}
            title={interactive ? 'Like' : 'Preview only'}
            onClick={interactive ? () => onLike?.(movieId) : undefined}
          >
            <ThumbsUp size={16} aria-hidden="true" />
          </NeuButton>
          <NeuButton
            iconOnly
            disabled={!interactive}
            pressed={disliked}
            className={disliked ? 'movie-action-active' : ''}
            aria-label={interactive ? `Dislike ${title}` : `Dislike ${title} (preview only)`}
            title={interactive ? 'Dislike & hide' : 'Preview only'}
            onClick={interactive ? () => onDislike?.(movieId) : undefined}
          >
            <ThumbsDown size={16} aria-hidden="true" />
          </NeuButton>
          <NeuButton
            iconOnly
            disabled={!interactive}
            pressed={inWatchlist}
            className={inWatchlist ? 'movie-action-active' : ''}
            aria-label={
              interactive
                ? inWatchlist
                  ? `Remove ${title} from watchlist`
                  : `Save ${title} to watchlist`
                : `Save ${title} to watchlist (preview only)`
            }
            title={interactive ? (inWatchlist ? 'In watchlist' : 'Add to watchlist') : 'Preview only'}
            onClick={interactive ? () => onToggleWatchlist?.(movieId) : undefined}
          >
            <Bookmark size={16} aria-hidden="true" />
          </NeuButton>
          {interactive && onOpenDetails ? (
            <NeuButton
              iconOnly
              aria-label={`View details for ${title}`}
              title="Details"
              onClick={() => onOpenDetails(movieId)}
            >
              <Info size={16} aria-hidden="true" />
            </NeuButton>
          ) : (
            <span className="movie-preview-label">Preview controls</span>
          )}
        </div>
      </Glass>
    </motion.article>
  )
}
