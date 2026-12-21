import { useEffect, useState } from 'react'
import { Activity, Database } from 'lucide-react'
import { API_BASE_URL, fetchHealth } from '../config/api'
import { isSupabaseConfigured } from '../config/supabase'

export default function HomePage() {
  const [apiStatus, setApiStatus] = useState('checking')

  useEffect(() => {
    let active = true
    fetchHealth()
      .then((data) => {
        if (active) setApiStatus(data?.status === 'ok' ? 'connected' : 'unexpected')
      })
      .catch(() => {
        if (active) setApiStatus('offline')
      })
    return () => {
      active = false
    }
  }, [])

  return (
    <section className="page">
      <h1>CineMind React Frontend</h1>
      <p className="muted">
        Base scaffold ready. FastAPI backend stays separate; Streamlit stays untouched.
      </p>

      <div className="status-grid">
        <div className="card">
          <div className="card-title">
            <Activity size={18} />
            <span>FastAPI Backend</span>
          </div>
          <p className={`badge ${apiStatus}`}>
            {apiStatus === 'connected'
              ? 'Connected (/health ok)'
              : apiStatus === 'checking'
                ? 'Checking...'
                : 'Offline (start uvicorn on :8000)'}
          </p>
          <code>Base URL: {API_BASE_URL}</code>
        </div>

        <div className="card">
          <div className="card-title">
            <Database size={18} />
            <span>Supabase Client</span>
          </div>
          <p className={`badge ${isSupabaseConfigured ? 'connected' : 'pending'}`}>
            {isSupabaseConfigured ? 'Configured' : 'Not configured (.env keys empty)'}
          </p>
          <code>Auth &amp; user persistence pending next task</code>
        </div>
      </div>
    </section>
  )
}
