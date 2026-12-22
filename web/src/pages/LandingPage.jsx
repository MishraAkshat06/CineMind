import { motion, useReducedMotion } from 'framer-motion'
import { Flame, Sparkles, Star } from 'lucide-react'
import MovieCard from '../components/MovieCard'
import NeuButton from '../components/NeuButton'
import { useAuth } from '../context/useAuth'
import './LandingPage.css'

const POPULAR_CARDS = [
  { title: 'Forrest Gump', year: 1994, runtime: 142, rating: '4.2', genre: 'Drama', posterPath: '/Cw4hIUIAmSYfK9QfaUW5igp9La.jpg' },
  { title: 'The Shawshank Redemption', year: 1994, runtime: 142, rating: '4.4', genre: 'Drama', posterPath: '/9cqNxx0GxF0bflZmeSMuL5tnGzr.jpg' },
  { title: 'Pulp Fiction', year: 1994, runtime: 154, rating: '4.2', genre: 'Crime', posterPath: '/vQWk5YBFWF4bZaofAbv0tShwBvQ.jpg' },
  { title: 'The Silence of the Lambs', year: 1991, runtime: 119, rating: '4.2', genre: 'Thriller', posterPath: '/uS9m8OBk1A8eM9I042bx8XXpqAq.jpg' },
  { title: 'The Matrix', year: 1999, runtime: 136, rating: '4.2', genre: 'Sci-Fi', posterPath: '/dXNAPwY7VrqMAo51EKhhCJfaGb5.jpg' },
  { title: 'Star Wars: A New Hope', year: 1977, runtime: 121, rating: '4.2', genre: 'Sci-Fi', posterPath: '/fai0rspsNeJCS69wHNjOdWxcI7P.jpg' },
  { title: 'Jurassic Park', year: 1993, runtime: 127, rating: '3.8', genre: 'Adventure', posterPath: '/oU7Oq2kFAAlGqbU4VoAE36g4hoI.jpg' },
  { title: 'Braveheart', year: 1995, runtime: 178, rating: '4.0', genre: 'Drama', posterPath: '/or1gBugydmjToAEq7OZY0owwFk.jpg' },
]

const WORTH_CARDS = [
  { title: 'Fight Club', year: 1999, runtime: 139, rating: '4.3', genre: 'Drama', posterPath: '/jSziioSwPVrOy9Yow3XhWIBDjq1.jpg' },
  { title: "Schindler's List", year: 1993, runtime: 195, rating: '4.2', genre: 'Drama', posterPath: '/sF1U4EUQS8YHUYjNl3pMGNIQyr0.jpg' },
  { title: 'Toy Story', year: 1995, runtime: 81, rating: '3.9', genre: 'Animation', posterPath: '/uXDfjJbdP4ijW5hWSBrPrlKpxab.jpg' },
  { title: 'Se7en', year: 1995, runtime: 127, rating: '4.0', genre: 'Thriller', posterPath: '/191nKfP0ehp3uIvWqgPbFmI4lv9.jpg' },
]

function SectionHead({ icon: Icon, id, title, sub }) {
  return (
    <div className="home-section-head">
      <span className="home-section-icon" aria-hidden="true">
        <Icon size={22} />
      </span>
      <div>
        <h2 id={id}>{title}</h2>
        {sub && <p>{sub}</p>}
      </div>
    </div>
  )
}

export default function LandingPage() {
  const shouldReduceMotion = useReducedMotion()
  const { user, profile } = useAuth()
  const nextPath = profile && !profile.onboarded ? '/onboarding' : '/discover'

  return (
    <div className="home-layout">
      <div className="home-main">
        <section aria-labelledby="popular-heading">
          <SectionHead
            icon={Flame}
            id="popular-heading"
            title="Popular on CineMind"
            sub="Most-rated films from the CineMind catalog. Posters via TMDB."
          />
          <div className="sample-grid">
            {POPULAR_CARDS.map((card, idx) => (
              <motion.div
                key={card.title}
                initial={shouldReduceMotion ? false : { opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.25, delay: shouldReduceMotion ? 0 : idx * 0.05 }}
              >
                <MovieCard {...card} />
              </motion.div>
            ))}
          </div>
        </section>

        <section aria-labelledby="worth-heading">
          <SectionHead icon={Star} id="worth-heading" title="Worth watching" />
          <div className="sample-grid">
            {WORTH_CARDS.map((card) => (
              <MovieCard key={card.title} {...card} isSample />
            ))}
          </div>
        </section>

      </div>

      <aside className="home-rail" aria-label="About CineMind">
        <div className="promo-card">
          <div className="promo-segments" aria-hidden="true">
            {Array.from({ length: 5 }).map((_, i) => (
              <span key={i} className={i === 0 ? 'promo-segment active' : 'promo-segment'} />
            ))}
          </div>
          <span className="hero-eyebrow">
            <Sparkles size={14} aria-hidden="true" />
            <span>Hybrid Movie Intelligence</span>
          </span>
          <h1 className="promo-title">Discover your next film with grounded AI.</h1>
          <p className="promo-desc">
            Collaborative filtering, FAISS semantic search and a tool-calling
            assistant — transparent, hallucination-free recommendations.
          </p>
          <div className="promo-actions">
            {user ? (
              <NeuButton to={nextPath} variant="accent">
                Go to Discover
              </NeuButton>
            ) : (
              <>
                <NeuButton to="/signup" variant="accent">
                  Get started
                </NeuButton>
                <NeuButton to="/login">Sign in</NeuButton>
              </>
            )}
          </div>
          <ul className="promo-points">
            <li>Rate a few films, get a ranked list</li>
            <li>Ask in plain words, answers stay grounded</li>
            <li>Watchlist and feedback in one place</li>
          </ul>
        </div>
      </aside>
    </div>
  )
}
