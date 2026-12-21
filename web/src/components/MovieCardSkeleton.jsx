import Glass from './Glass'
import './MovieCardSkeleton.css'

export default function MovieCardSkeleton({ count = 4 }) {
  return (
    <>
      {Array.from({ length: count }).map((_, idx) => (
        <Glass key={idx} tier="solid" className="skeleton-card" aria-hidden="true">
          <div className="skeleton-box skeleton-poster" />
          <div className="skeleton-box skeleton-title" />
          <div className="skeleton-box skeleton-meta" />
          <div className="skeleton-box skeleton-note" />
        </Glass>
      ))}
    </>
  )
}
