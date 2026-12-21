import { Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import DeleteAccountModal from '../components/DeleteAccountModal'
import Glass from '../components/Glass'
import NeuButton from '../components/NeuButton'
import NeuInput from '../components/NeuInput'
import { API_ENDPOINTS, authFetch } from '../config/api'
import { useAuth } from '../context/useAuth'
import './ProfilePage.css'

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

function ProfileForm({ initialName, initialGenres, profileLoading, accessToken, setProfile }) {
  const [displayName, setDisplayName] = useState(initialName)
  const [favoriteGenres, setFavoriteGenres] = useState(initialGenres)
  const [savingProfile, setSavingProfile] = useState(false)
  const [saveNotice, setSaveNotice] = useState('')
  const [saveError, setSaveError] = useState('')

  const toggleGenre = (genre) => {
    setFavoriteGenres((prev) =>
      prev.includes(genre) ? prev.filter((g) => g !== genre) : [...prev, genre],
    )
  }

  const handleSaveProfile = async (event) => {
    event.preventDefault()
    setSaveNotice('')
    setSaveError('')
    if (displayName.trim().length < 1) {
      setSaveError('Display name cannot be empty.')
      return
    }
    setSavingProfile(true)
    try {
      const res = await authFetch(API_ENDPOINTS.meProfile, accessToken, {
        method: 'PATCH',
        body: JSON.stringify({
          display_name: displayName.trim(),
          favorite_genres: favoriteGenres,
        }),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const updated = await res.json()
      setProfile((prev) => ({ ...(prev || {}), ...updated }))
      setSaveNotice('Profile updated.')
    } catch {
      setSaveError('Could not update profile.')
    } finally {
      setSavingProfile(false)
    }
  }

  return (
    <form onSubmit={handleSaveProfile} style={{ display: 'grid', gap: 'var(--space-4)' }}>
      <NeuInput
        label="Display name"
        name="displayName"
        value={displayName}
        onChange={(e) => setDisplayName(e.target.value)}
        error={saveError}
      />

      <div>
        <p className="neu-label" style={{ marginBottom: 'var(--space-2)' }}>
          Favourite genres
        </p>
        <div className="profile-genres" role="group" aria-label="Favourite genres">
          {GENRES.map((genre) => {
            const selected = favoriteGenres.includes(genre)
            return (
              <NeuButton
                key={genre}
                pressed={selected}
                className={`profile-genre-chip ${selected ? 'selected' : ''}`}
                onClick={() => toggleGenre(genre)}
              >
                {genre}
              </NeuButton>
            )
          })}
        </div>
      </div>

      <div>
        <NeuButton type="submit" variant="accent" disabled={savingProfile || profileLoading}>
          {savingProfile ? 'Saving...' : profileLoading ? 'Loading profile...' : 'Save profile'}
        </NeuButton>
      </div>

      {saveNotice && (
        <p role="status" style={{ color: 'var(--ok)', fontSize: '0.9rem' }}>
          {saveNotice}
        </p>
      )}
    </form>
  )
}

export default function ProfilePage() {
  const { user, profile, profileLoading, setProfile, accessToken, signOut } = useAuth()
  const navigate = useNavigate()

  const [ratings, setRatings] = useState([])
  const [sessions, setSessions] = useState([])
  const [loadingLists, setLoadingLists] = useState(Boolean(accessToken))
  const [listError, setListError] = useState('')

  const [deleteModalOpen, setDeleteModalOpen] = useState(false)
  const [deletingAccount, setDeletingAccount] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  useEffect(() => {
    if (!accessToken) return undefined
    let active = true
    Promise.all([
      authFetch(API_ENDPOINTS.meRatings, accessToken),
      authFetch(API_ENDPOINTS.meSessions, accessToken),
    ])
      .then(async ([ratRes, sessRes]) => {
        if (!active) return
        if (ratRes.ok) {
          const ratData = await ratRes.json()
          if (active) setRatings(ratData?.ratings || [])
        }
        if (sessRes.ok) {
          const sessData = await sessRes.json()
          if (active) setSessions(sessData?.sessions || [])
        }
      })
      .catch(() => {
        if (active) setListError('Could not load ratings or chat history.')
      })
      .finally(() => {
        if (active) setLoadingLists(false)
      })
    return () => {
      active = false
    }
  }, [accessToken])

  const handleDeleteSession = async (sessionId) => {
    const prev = sessions
    setSessions((cur) => cur.filter((s) => s.id !== sessionId))
    setListError('')
    try {
      const res = await authFetch(API_ENDPOINTS.meSession(sessionId), accessToken, {
        method: 'DELETE',
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
    } catch {
      setSessions(prev)
      setListError('Could not delete chat session.')
    }
  }

  const handleSignOut = async () => {
    await signOut()
    navigate('/login', { replace: true })
  }

  const handleConfirmDeleteAccount = async () => {
    setDeletingAccount(true)
    setDeleteError('')
    try {
      const res = await authFetch(API_ENDPOINTS.meAccount, accessToken, { method: 'DELETE' })
      if (!res.ok) {
        const data = await res.json().catch(() => ({}))
        throw new Error(data?.detail || `HTTP ${res.status}`)
      }
      await signOut()
      navigate('/', { replace: true })
    } catch (err) {
      setDeleteError(err.message || 'Could not delete account.')
    } finally {
      setDeletingAccount(false)
    }
  }

  const initialName = profile?.display_name || user?.email || ''
  const initialGenres = profile?.favorite_genres || []
  const profileFormKey = `${initialName}:${initialGenres.join(',')}`

  return (
    <div className="profile-stack">
      <Glass as="section" tier="solid" className="profile-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 'var(--space-3)' }}>
          <div>
            <h1 style={{ marginBottom: 'var(--space-1)' }}>Profile</h1>
            <p style={{ color: 'var(--text-secondary)' }}>{user?.email}</p>
          </div>
          <div style={{ display: 'flex', gap: 'var(--space-2)' }}>
            <NeuButton to="/watchlist">Watchlist</NeuButton>
            <NeuButton onClick={handleSignOut}>Sign out</NeuButton>
          </div>
        </div>

        <ProfileForm
          key={profileFormKey}
          initialName={initialName}
          initialGenres={initialGenres}
          profileLoading={profileLoading}
          accessToken={accessToken}
          setProfile={setProfile}
        />
      </Glass>

      {listError && (
        <p className="neu-error" role="alert">
          {listError}
        </p>
      )}

      <Glass as="section" tier="solid" className="profile-card" aria-labelledby="rated-heading">
        <h2 id="rated-heading">Rated movies</h2>
        {loadingLists ? (
          <p style={{ color: 'var(--text-muted)' }}>Loading rated movies...</p>
        ) : ratings.length === 0 ? (
          <p style={{ color: 'var(--text-secondary)' }}>No rated movies yet.</p>
        ) : (
          <div className="profile-list">
            {ratings.map((m) => (
              <Glass key={m.movie_id} tier="solid" className="profile-item">
                <div>
                  <strong>{m.title}</strong>
                  {m.year && (
                    <span style={{ color: 'var(--text-muted)', marginLeft: '6px', fontSize: '0.84rem' }}>
                      ({m.year})
                    </span>
                  )}
                </div>
                <span style={{ color: 'var(--warn)', fontWeight: 600 }}>★ {m.user_rating}</span>
              </Glass>
            ))}
          </div>
        )}
      </Glass>

      <Glass as="section" tier="solid" className="profile-card" aria-labelledby="sessions-heading">
        <h2 id="sessions-heading">Past chat sessions</h2>
        {loadingLists ? (
          <p style={{ color: 'var(--text-muted)' }}>Loading chat sessions...</p>
        ) : sessions.length === 0 ? (
          <p style={{ color: 'var(--text-secondary)' }}>No saved chat sessions yet.</p>
        ) : (
          <div className="profile-list">
            {sessions.map((s) => (
              <Glass key={s.id} tier="solid" className="profile-item">
                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {s.title || 'Movie chat'}
                </span>
                <NeuButton
                  iconOnly
                  aria-label={`Delete chat session ${s.title || 'Movie chat'}`}
                  onClick={() => handleDeleteSession(s.id)}
                >
                  <Trash2 size={16} aria-hidden="true" />
                </NeuButton>
              </Glass>
            ))}
          </div>
        )}
      </Glass>

      <Glass as="section" tier="solid" className="danger-zone" aria-labelledby="danger-heading">
        <h2 id="danger-heading">Danger zone</h2>
        <p style={{ color: 'var(--text-secondary)', fontSize: '0.92rem' }}>
          Permanently delete your account and all saved ratings, feedback, watchlist, and chats.
        </p>
        <div>
          <NeuButton className="danger-btn" onClick={() => setDeleteModalOpen(true)}>
            Delete account
          </NeuButton>
        </div>
      </Glass>

      <DeleteAccountModal
        open={deleteModalOpen}
        deleting={deletingAccount}
        error={deleteError}
        onCancel={() => {
          setDeleteModalOpen(false)
          setDeleteError('')
        }}
        onConfirm={handleConfirmDeleteAccount}
      />
    </div>
  )
}
