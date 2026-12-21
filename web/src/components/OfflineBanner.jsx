import { WifiOff } from 'lucide-react'
import { useEffect, useState } from 'react'

export default function OfflineBanner() {
  const [offline, setOffline] = useState(
    typeof navigator !== 'undefined' ? !navigator.onLine : false,
  )

  useEffect(() => {
    const goOffline = () => setOffline(true)
    const goOnline = () => setOffline(false)
    window.addEventListener('offline', goOffline)
    window.addEventListener('online', goOnline)
    return () => {
      window.removeEventListener('offline', goOffline)
      window.removeEventListener('online', goOnline)
    }
  }, [])

  if (!offline) return null

  return (
    <div
      role="status"
      style={{
        maxWidth: '1120px',
        margin: 'var(--space-3) auto 0',
        padding: 'var(--space-3) var(--space-4)',
        borderRadius: 'var(--radius-control)',
        background: 'rgba(248, 113, 113, 0.16)',
        border: '1px solid rgba(248, 113, 113, 0.45)',
        color: 'var(--error)',
        display: 'flex',
        alignItems: 'center',
        gap: 'var(--space-2)',
        fontSize: '0.9rem',
      }}
    >
      <WifiOff size={16} aria-hidden="true" />
      <span>You appear to be offline. Reconnect to reach CineMind services.</span>
    </div>
  )
}
