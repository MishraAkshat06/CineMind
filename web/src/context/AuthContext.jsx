import { useCallback, useEffect, useState } from 'react'
import { API_ENDPOINTS, authFetch } from '../config/api'
import { isSupabaseConfigured, supabase } from '../config/supabase'
import { AuthContext } from './useAuth'

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null)
  const [loading, setLoading] = useState(isSupabaseConfigured)
  const [profile, setProfile] = useState(null)
  const [profileLoading, setProfileLoading] = useState(false)
  const [profileError, setProfileError] = useState(false)
  const [recoveryMode, setRecoveryMode] = useState(false)

  const loadProfile = useCallback(async (accessToken) => {
    if (!accessToken) {
      setProfile(null)
      setProfileError(false)
      setProfileLoading(false)
      return null
    }
    setProfileLoading(true)
    setProfileError(false)
    try {
      const res = await authFetch(API_ENDPOINTS.meProfile, accessToken)
      if (res.ok) {
        const data = await res.json()
        setProfile(data)
        return data
      }
      setProfile(null)
      setProfileError(true)
      return null
    } catch {
      setProfile(null)
      setProfileError(true)
      return null
    } finally {
      setProfileLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!supabase) return undefined

    let mounted = true
    supabase.auth.getSession().then(({ data }) => {
      if (!mounted) return
      const nextSession = data?.session ?? null
      setSession(nextSession)
      setLoading(false)
      if (nextSession?.access_token) {
        loadProfile(nextSession.access_token)
      }
    })

    const { data: listener } = supabase.auth.onAuthStateChange((event, nextSession) => {
      setSession(nextSession ?? null)
      if (event === 'PASSWORD_RECOVERY') {
        setRecoveryMode(true)
      } else if (event === 'SIGNED_OUT') {
        setRecoveryMode(false)
        setProfile(null)
        setProfileError(false)
      }
      // Do NOT reload profile on TOKEN_REFRESHED (avoids unmounting active pages)
      if (event === 'TOKEN_REFRESHED') {
        return
      }
      if (nextSession?.access_token && (event === 'SIGNED_IN' || event === 'USER_UPDATED' || event === 'INITIAL_SESSION')) {
        loadProfile(nextSession.access_token)
      } else if (!nextSession) {
        setProfile(null)
        setProfileError(false)
      }
    })

    return () => {
      mounted = false
      listener.subscription.unsubscribe()
    }
  }, [loadProfile])

  const signUp = async ({ email, password, displayName }) => {
    if (!supabase) throw new Error('Supabase is not configured in web/.env.')
    return supabase.auth.signUp({
      email,
      password,
      options: {
        data: { full_name: displayName },
        emailRedirectTo: `${window.location.origin}/login`,
      },
    })
  }

  const signIn = async ({ email, password }) => {
    if (!supabase) throw new Error('Supabase is not configured in web/.env.')
    return supabase.auth.signInWithPassword({ email, password })
  }

  const signOut = async () => {
    try {
      if (supabase) return await supabase.auth.signOut()
      return { error: null }
    } catch (err) {
      return { error: err }
    } finally {
      setSession(null)
      setProfile(null)
      setProfileError(false)
      setRecoveryMode(false)
    }
  }

  const resetPasswordForEmail = async (email) => {
    if (!supabase) throw new Error('Supabase is not configured in web/.env.')
    return supabase.auth.resetPasswordForEmail(email, {
      redirectTo: `${window.location.origin}/reset-password`,
    })
  }

  const updatePassword = async (password) => {
    if (!supabase) throw new Error('Supabase is not configured in web/.env.')
    const res = await supabase.auth.updateUser({ password })
    if (!res.error) setRecoveryMode(false)
    return res
  }

  const refreshProfile = useCallback(
    () => loadProfile(session?.access_token),
    [loadProfile, session?.access_token],
  )

  const value = {
    session,
    user: session?.user ?? null,
    accessToken: session?.access_token ?? null,
    profile,
    profileLoading,
    profileError,
    setProfile,
    refreshProfile,
    loading,
    recoveryMode,
    isConfigured: isSupabaseConfigured,
    signUp,
    signIn,
    signOut,
    resetPasswordForEmail,
    updatePassword,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
