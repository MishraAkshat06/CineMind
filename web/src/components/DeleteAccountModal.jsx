import { X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import Glass from './Glass'
import NeuButton from './NeuButton'
import NeuInput from './NeuInput'
import './DeleteAccountModal.css'

function DeleteAccountContent({ deleting, error, onCancel, onConfirm }) {
  const [confirmText, setConfirmText] = useState('')
  const panelRef = useRef(null)
  const onCancelRef = useRef(onCancel)

  useEffect(() => {
    onCancelRef.current = onCancel
  }, [onCancel])

  useEffect(() => {
    const prevFocus = document.activeElement
    const panel = panelRef.current
    const focusables = panel?.querySelectorAll(
      'button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])',
    )
    focusables?.[0]?.focus()

    const onKeyDown = (event) => {
      if (event.key === 'Escape') {
        onCancelRef.current()
        return
      }
      if (event.key !== 'Tab' || !focusables || focusables.length === 0) return
      const first = focusables[0]
      const last = focusables[focusables.length - 1]
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }

    window.addEventListener('keydown', onKeyDown)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      if (prevFocus && typeof prevFocus.focus === 'function') prevFocus.focus()
    }
  }, [])

  const canConfirm = confirmText.trim() === 'DELETE' && !deleting

  return (
    <div
      className="delete-modal-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget && !deleting) onCancel()
      }}
    >
      <Glass
        ref={panelRef}
        tier="glass"
        className="delete-modal-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="delete-account-title"
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h2 id="delete-account-title">Delete account</h2>
          <NeuButton iconOnly aria-label="Close delete confirmation" onClick={onCancel} disabled={deleting}>
            <X size={18} aria-hidden="true" />
          </NeuButton>
        </div>

        <p style={{ color: 'var(--text-secondary)', fontSize: '0.93rem' }}>
          This permanently removes your account, ratings, feedback, watchlist, and saved chats. Type{' '}
          <strong>DELETE</strong> to confirm.
        </p>

        <NeuInput
          label="Confirmation"
          name="deleteConfirm"
          placeholder="Type DELETE"
          value={confirmText}
          onChange={(e) => setConfirmText(e.target.value)}
          error={error}
        />

        <div className="delete-modal-actions">
          <NeuButton onClick={onCancel} disabled={deleting}>
            Cancel
          </NeuButton>
          <NeuButton
            className="danger-confirm-btn"
            disabled={!canConfirm}
            onClick={onConfirm}
          >
            {deleting ? 'Deleting...' : 'Permanently delete account'}
          </NeuButton>
        </div>
      </Glass>
    </div>
  )
}

export default function DeleteAccountModal({ open, deleting, error, onCancel, onConfirm }) {
  if (!open) return null
  return (
    <DeleteAccountContent
      deleting={deleting}
      error={error}
      onCancel={onCancel}
      onConfirm={onConfirm}
    />
  )
}
