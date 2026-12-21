import { Bookmark, Compass, Film, LogIn, LogOut, Menu, User, UserPlus, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/useAuth'
import Glass from './Glass'
import NeuButton from './NeuButton'
import './Navbar.css'

const GUEST_ITEMS = [
  { to: '/', label: 'Home', icon: Film, end: true },
  { to: '/discover', label: 'Discover', icon: Compass },
  { to: '/login', label: 'Login', icon: LogIn },
  { to: '/signup', label: 'Sign up', icon: UserPlus },
]

const AUTH_ITEMS = [
  { to: '/', label: 'Home', icon: Film, end: true },
  { to: '/discover', label: 'Discover', icon: Compass },
  { to: '/watchlist', label: 'Watchlist', icon: Bookmark },
  { to: '/profile', label: 'Profile', icon: User },
]

export default function Navbar() {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)
  const toggleRef = useRef(null)

  const navItems = user ? AUTH_ITEMS : GUEST_ITEMS

  useEffect(() => {
    if (!menuOpen) return undefined
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setMenuOpen(false)
        toggleRef.current?.focus()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [menuOpen])

  const closeMenu = () => setMenuOpen(false)

  const handleLogout = async () => {
    closeMenu()
    await signOut()
    navigate('/login', { replace: true })
  }

  return (
    <div className="nav-wrapper">
      <Glass as="header" tier="glass" className="navbar-glass">
        <NavLink to="/" className="nav-brand" onClick={closeMenu}>
          <span className="nav-brand-icon" aria-hidden="true">
            <Film size={18} />
          </span>
          <span>CineMind</span>
        </NavLink>

        <nav className="nav-desktop" aria-label="Primary navigation">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}
            >
              <Icon size={16} aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
          {user && (
            <NeuButton onClick={handleLogout} aria-label="Sign out">
              <LogOut size={16} aria-hidden="true" />
              <span>Sign out</span>
            </NeuButton>
          )}
        </nav>

        <NeuButton
          ref={toggleRef}
          iconOnly
          className="nav-toggle"
          aria-expanded={menuOpen}
          aria-controls="mobile-nav-drawer"
          aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
          onClick={() => setMenuOpen((prev) => !prev)}
        >
          {menuOpen ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
        </NeuButton>
      </Glass>

      {menuOpen && (
        <Glass
          as="nav"
          tier="glass"
          id="mobile-nav-drawer"
          className="nav-mobile-drawer"
          aria-label="Mobile navigation"
        >
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={closeMenu}
              className={({ isActive }) => (isActive ? 'nav-link active' : 'nav-link')}
            >
              <Icon size={16} aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
          {user && (
            <NeuButton onClick={handleLogout} fullWidth>
              <LogOut size={16} aria-hidden="true" />
              <span>Sign out</span>
            </NeuButton>
          )}
        </Glass>
      )}
    </div>
  )
}
