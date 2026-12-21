import { useEffect, useState } from 'react'
import { API_ENDPOINTS } from '../config/api'

const bannerStyle = {
  position: 'fixed',
  top: 0,
  left: 0,
  right: 0,
  zIndex: 9999,
  padding: '10px 16px',
  backgroundColor: '#7f1d1d',
  color: '#fef2f2',
  fontSize: '14px',
  textAlign: 'center',
}

export default function BackendBanner() {
  const [down, setDown] = useState(false)

  useEffect(() => {
    let active = true
    let timerId = null

    const checkHealth = async () => {
      try {
        const res = await fetch(API_ENDPOINTS.health, { cache: 'no-store' })
        if (!active) return
        if (res.ok) {
          setDown(false)
          return
        }
        setDown(true)
      } catch {
        if (!active) return
        setDown(true)
      }
      timerId = window.setTimeout(checkHealth, 10000)
    }

    checkHealth()

    return () => {
      active = false
      if (timerId !== null) {
        window.clearTimeout(timerId)
      }
    }
  }, [])

  if (!down) return null

  return (
    <div style={bannerStyle} role="alert">
      Backend is not running. Start it with: uvicorn api.main:app --reload
    </div>
  )
}
