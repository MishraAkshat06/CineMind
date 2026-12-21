import '@testing-library/jest-dom'
import React from 'react'
import { vi } from 'vitest'

const MOTION_PROPS = new Set([
  'initial',
  'animate',
  'exit',
  'transition',
  'variants',
  'whileHover',
  'whileTap',
  'whileFocus',
  'whileInView',
  'viewport',
  'layout',
  'layoutId',
])

function stripMotionProps(props) {
  const clean = {}
  for (const [key, val] of Object.entries(props)) {
    if (!MOTION_PROPS.has(key)) clean[key] = val
  }
  return clean
}

function makeMotionComponent(tagOrComponent) {
  return React.forwardRef(function MotionStub({ children, ...props }, ref) {
    return React.createElement(
      tagOrComponent,
      { ...stripMotionProps(props), ref },
      children,
    )
  })
}

const motionCache = new Map()
const motionProxy = new Proxy(
  {
    create: (Comp) => {
      if (!motionCache.has(Comp)) motionCache.set(Comp, makeMotionComponent(Comp))
      return motionCache.get(Comp)
    },
  },
  {
    get(target, prop) {
      if (prop in target) return target[prop]
      if (!motionCache.has(prop)) motionCache.set(prop, makeMotionComponent(prop))
      return motionCache.get(prop)
    },
  },
)

vi.mock('framer-motion', () => ({
  motion: motionProxy,
  MotionConfig: ({ children }) => children,
  useReducedMotion: () => false,
}))
