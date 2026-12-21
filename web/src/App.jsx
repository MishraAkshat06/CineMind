import { MotionConfig } from 'framer-motion'
import { useEffect, useRef } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import AnimatedBackground from './components/AnimatedBackground'
import BackendBanner from './components/BackendBanner'
import ErrorBoundary from './components/ErrorBoundary'
import Footer from './components/Footer'
import Navbar from './components/Navbar'
import OfflineBanner from './components/OfflineBanner'
import {
  OnboardingOnlyRoute,
  ProtectedRoute,
  PublicOnlyRoute,
} from './components/RouteGuards'
import { AuthProvider } from './context/AuthContext'
import DiscoverPage from './pages/DiscoverPage'
import LandingPage from './pages/LandingPage'
import LoginPage from './pages/LoginPage'
import OnboardingPage from './pages/OnboardingPage'
import ProfilePage from './pages/ProfilePage'
import ResetPasswordPage from './pages/ResetPasswordPage'
import SignupPage from './pages/SignupPage'
import WatchlistPage from './pages/WatchlistPage'

function AppLayout() {
  const { pathname } = useLocation()
  const mainRef = useRef(null)
  const prevPathnameRef = useRef(pathname)

  useEffect(() => {
    if (prevPathnameRef.current !== pathname) {
      prevPathnameRef.current = pathname
      mainRef.current?.focus({ preventScroll: true })
    }
  }, [pathname])

  return (
    <>
      <AnimatedBackground />
      <div className="app-shell">
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>
        <Navbar />
        <OfflineBanner />
        <BackendBanner />
        <main id="main-content" ref={mainRef} tabIndex={-1} className="page-main">
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />

            <Route element={<PublicOnlyRoute />}>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/signup" element={<SignupPage />} />
            </Route>

            <Route element={<OnboardingOnlyRoute />}>
              <Route path="/onboarding" element={<OnboardingPage />} />
            </Route>

            <Route element={<ProtectedRoute requireOnboarded />}>
              <Route path="/discover" element={<DiscoverPage />} />
              <Route path="/watchlist" element={<WatchlistPage />} />
            </Route>

            <Route element={<ProtectedRoute />}>
              <Route path="/profile" element={<ProfilePage />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
        <Footer />
      </div>
    </>
  )
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <ErrorBoundary>
        <AuthProvider>
          <BrowserRouter>
            <AppLayout />
          </BrowserRouter>
        </AuthProvider>
      </ErrorBoundary>
    </MotionConfig>
  )
}
