import { Eye, EyeOff } from 'lucide-react'
import { useId, useState } from 'react'
import './NeuInput.css'

export default function NeuInput({
  label,
  type = 'text',
  error = '',
  hint = '',
  id,
  className = '',
  ...props
}) {
  const generatedId = useId()
  const inputId = id || generatedId
  const errorId = `${inputId}-error`
  const hintId = `${inputId}-hint`
  const isPassword = type === 'password'
  const [showPassword, setShowPassword] = useState(false)

  const describedBy = [error ? errorId : '', hint ? hintId : '']
    .filter(Boolean)
    .join(' ')

  return (
    <div className={`neu-field ${className}`.trim()}>
      <label className="neu-label" htmlFor={inputId}>
        {label}
      </label>
      <div className="neu-input-wrap">
        <input
          id={inputId}
          type={isPassword && showPassword ? 'text' : type}
          className={`neu-input ${isPassword ? 'has-toggle' : ''}`.trim()}
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={describedBy || undefined}
          {...props}
        />
        {isPassword && (
          <button
            type="button"
            className="neu-eye-btn"
            onClick={() => setShowPassword((prev) => !prev)}
            aria-label={showPassword ? `Hide ${label}` : `Show ${label}`}
            aria-pressed={showPassword}
          >
            {showPassword ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
          </button>
        )}
      </div>
      {hint && (
        <p id={hintId} className="neu-hint">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="neu-error" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}
