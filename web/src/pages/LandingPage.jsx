import { motion, useReducedMotion } from 'framer-motion'
import { Bot, Search, Sparkles } from 'lucide-react'
import Glass from '../components/Glass'
import MovieCard from '../components/MovieCard'
import NeuButton from '../components/NeuButton'
import { useAuth } from '../context/useAuth'
import './LandingPage.css'

const FEATURES = [
  {
    icon: Sparkles,
    title: 'Hybrid ML Ranking',
    desc: 'Combines SVD collaborative filtering, semantic similarity, and popularity in a deterministic ranker.',
  },
  {
    icon: Search,
    title: 'FAISS Semantic RAG',
    desc: 'Finds movies from natural-language plot vibes and metadata filters, even for unrated titles.',
  },
  {
    icon: Bot,
    title: 'Tool-Calling AI Agent',
    desc: 'Grounds every reply in real catalog tools so the assistant never invents titles or alters scores.',
  },
]

const SAMPLE_CARDS = [
  {
    title: 'Sample Sci-Fi Thriller',
    year: 2014,
    runtime: 169,
    rating: '4.4',
    genre: 'Sci-Fi',
    posterGradient: 'linear-gradient(135deg, #0e7490 0%, #312e81 100%)',
  },
  {
    title: 'Sample Mystery Drama',
    year: 2019,
    runtime: 132,
    rating: '4.5',
    genre: 'Thriller',
    posterGradient: 'linear-gradient(135deg, #6d28d9 0%, #9d174d 100%)',
  },
  {
    title: 'Sample Animated Feature',
    year: 2001,
    runtime: 125,
    rating: '4.3',
    genre: 'Animation',
    posterGradient: 'linear-gradient(135deg, #0369a1 0%, #4c1d95 100%)',
  },
]

export default function LandingPage() {
  const shouldReduceMotion = useReducedMotion()
  const { user, profile } = useAuth()
  const nextPath = profile && !profile.onboarded ? '/onboarding' : '/discover'

  return (
    <div className="landing-stack">
      <Glass as="section" tier="glass" className="hero-card">
        <div className="hero-copy">
          <span className="hero-eyebrow">
            <Sparkles size={14} aria-hidden="true" />
            <span>Hybrid Movie Intelligence</span>
          </span>
          <h1 className="hero-title">Discover your next film with grounded AI.</h1>
          <p className="hero-desc">
            CineMind pairs collaborative filtering with FAISS semantic search and a
            tool-calling assistant—built for transparent, hallucination-free recommendations.
          </p>
          <div className="hero-actions">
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
        </div>

        <div className="hero-stack" aria-label="Sample movie preview stack">
          {SAMPLE_CARDS.map((card, idx) => (
            <motion.div
              key={card.title}
              initial={shouldReduceMotion ? false : { opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25, delay: shouldReduceMotion ? 0 : idx * 0.08 }}
            >
              <Glass tier="solid" className="hero-stack-card">
                <div
                  className="hero-stack-thumb"
                  style={{ background: card.posterGradient }}
                  aria-hidden="true"
                />
                <div className="hero-stack-info">
                  <strong>{card.title}</strong>
                  <span>
                    {card.genre} · {card.year} · ★ {card.rating}
                  </span>
                </div>
                <span className="hero-stack-badge">Sample</span>
              </Glass>
            </motion.div>
          ))}
        </div>
      </Glass>

      <section aria-labelledby="features-heading">
        <div className="section-head">
          <h2 id="features-heading">How CineMind works</h2>
          <p>Three coordinated layers power every recommendation.</p>
        </div>
        <div className="feature-grid">
          {FEATURES.map(({ icon: Icon, title, desc }, idx) => (
            <motion.div
              key={title}
              initial={shouldReduceMotion ? false : { opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25, delay: shouldReduceMotion ? 0 : idx * 0.06 }}
            >
              <Glass tier="solid" className="feature-card">
                <span className="feature-icon" aria-hidden="true">
                  <Icon size={20} />
                </span>
                <h3>{title}</h3>
                <p>{desc}</p>
              </Glass>
            </motion.div>
          ))}
        </div>
      </section>

      <section aria-labelledby="samples-heading">
        <div className="section-head">
          <h2 id="samples-heading">Card layout preview</h2>
          <p>Static UI samples using placeholder artwork before backend sign-in is wired.</p>
        </div>
        <div className="sample-grid">
          {SAMPLE_CARDS.map((card) => (
            <MovieCard key={card.title} {...card} isSample />
          ))}
        </div>
      </section>
    </div>
  )
}
