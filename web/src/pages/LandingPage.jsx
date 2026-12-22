import { motion, useReducedMotion } from 'framer-motion'
import { Bot, Clapperboard, Flame, Search, Sparkles, Star } from 'lucide-react'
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

const POPULAR_CARDS = [
  { title: 'Sample Sci-Fi Thriller', year: 2014, runtime: 169, rating: '4.4', genre: 'Sci-Fi', posterGradient: 'linear-gradient(160deg, #7f1d1d 0%, #1c1917 100%)' },
  { title: 'Sample Mystery Drama', year: 2019, runtime: 132, rating: '4.5', genre: 'Thriller', posterGradient: 'linear-gradient(160deg, #991b1b 0%, #111827 100%)' },
  { title: 'Sample Animated Feature', year: 2001, runtime: 125, rating: '4.3', genre: 'Animation', posterGradient: 'linear-gradient(160deg, #b91c1c 0%, #292524 100%)' },
  { title: 'Sample Crime Saga', year: 2008, runtime: 152, rating: '4.6', genre: 'Crime', posterGradient: 'linear-gradient(160deg, #450a0a 0%, #0c0a09 100%)' },
  { title: 'Sample Space Odyssey', year: 2021, runtime: 148, rating: '4.2', genre: 'Adventure', posterGradient: 'linear-gradient(160deg, #881337 0%, #111827 100%)' },
  { title: 'Sample Courtroom Drama', year: 2016, runtime: 121, rating: '4.4', genre: 'Drama', posterGradient: 'linear-gradient(160deg, #7f1d1d 0%, #27272a 100%)' },
  { title: 'Sample Heist Comedy', year: 2023, runtime: 109, rating: '4.1', genre: 'Comedy', posterGradient: 'linear-gradient(160deg, #dc2626 0%, #1f2937 100%)' },
  { title: 'Sample Neo-Noir', year: 2017, runtime: 138, rating: '4.5', genre: 'Noir', posterGradient: 'linear-gradient(160deg, #3b0d11 0%, #000000 100%)' },
]

const WORTH_CARDS = [
  { title: 'Sample Coming-of-Age', year: 2015, runtime: 104, rating: '4.3', genre: 'Drama', posterGradient: 'linear-gradient(160deg, #9f1239 0%, #1c1917 100%)' },
  { title: 'Sample War Epic', year: 2012, runtime: 176, rating: '4.6', genre: 'War', posterGradient: 'linear-gradient(160deg, #57534e 0%, #0c0a09 100%)' },
  { title: 'Sample Romantic Classic', year: 1998, runtime: 118, rating: '4.4', genre: 'Romance', posterGradient: 'linear-gradient(160deg, #be123c 0%, #292524 100%)' },
  { title: 'Sample Horror Night', year: 2020, runtime: 97, rating: '4.0', genre: 'Horror', posterGradient: 'linear-gradient(160deg, #450a0a 0%, #000000 100%)' },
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
            sub="Poster previews — your real recommendations load after sign-in."
          />
          <div className="sample-grid">
            {POPULAR_CARDS.map((card, idx) => (
              <motion.div
                key={card.title}
                initial={shouldReduceMotion ? false : { opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.25, delay: shouldReduceMotion ? 0 : idx * 0.05 }}
              >
                <MovieCard {...card} isSample />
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

        <section aria-labelledby="features-heading">
          <SectionHead
            icon={Clapperboard}
            id="features-heading"
            title="How CineMind works"
            sub="Three coordinated layers power every recommendation."
          />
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
