import { motion, useReducedMotion } from 'framer-motion'
import './AnimatedBackground.css'

export default function AnimatedBackground() {
  const shouldReduceMotion = useReducedMotion()

  const blobAnim = (xRange, yRange, duration) =>
    shouldReduceMotion
      ? {}
      : {
          animate: {
            x: xRange,
            y: yRange,
          },
          transition: {
            duration,
            repeat: Infinity,
            repeatType: 'reverse',
            ease: 'easeInOut',
          },
        }

  return (
    <div className="bg-canvas" aria-hidden="true">
      <motion.div
        className="bg-blob bg-blob-cyan"
        {...blobAnim([0, 40, -20], [0, 30, -15], 18)}
      />
      <motion.div
        className="bg-blob bg-blob-violet"
        {...blobAnim([0, -45, 20], [0, -30, 25], 22)}
      />
      <motion.div
        className="bg-blob bg-blob-pink"
        {...blobAnim([0, 30, -30], [0, -25, 15], 20)}
      />
    </div>
  )
}
