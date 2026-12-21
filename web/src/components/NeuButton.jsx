import { motion, useReducedMotion } from 'framer-motion'
import { Link } from 'react-router-dom'
import './NeuButton.css'

const MotionLink = motion.create(Link)

export default function NeuButton({
  variant = 'neu',
  iconOnly = false,
  fullWidth = false,
  pressed = false,
  to = '',
  className = '',
  type = 'button',
  children,
  ...props
}) {
  const shouldReduceMotion = useReducedMotion()
  const classes = [
    'neu',
    'neu-btn',
    variant === 'accent' ? 'neu-btn-accent' : '',
    iconOnly ? 'neu-btn-icon' : '',
    fullWidth ? 'neu-btn-full' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ')

  if (to) {
    return (
      <MotionLink
        to={to}
        className={classes}
        whileTap={shouldReduceMotion ? undefined : { scale: 0.98 }}
        {...props}
      >
        {children}
      </MotionLink>
    )
  }

  return (
    <motion.button
      type={type}
      className={classes}
      aria-pressed={pressed ? 'true' : undefined}
      whileTap={shouldReduceMotion || props.disabled ? undefined : { scale: 0.98 }}
      {...props}
    >
      {children}
    </motion.button>
  )
}
