import Glass from './Glass'
import './Footer.css'

export default function Footer() {
  return (
    <footer className="site-footer">
      <Glass tier="solid" className="footer-inner">
        <span>CineMind — Hybrid ML, FAISS RAG &amp; Agentic Discovery</span>
        <span>
          This product uses the TMDB API but is not endorsed or certified by TMDB.
        </span>
      </Glass>
    </footer>
  )
}
