import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from 'react'
import type { PropsWithChildren } from 'react'

import { AuthContext } from './context'
import type { AuthContextValue } from './context'
import {
  ApiError,
  createBrowserAccount,
  createBrowserSession,
  endBrowserSession,
  getCurrentUser,
} from '../services/api'
import type {
  AuthUser,
  LoginCredentials,
  RegistrationCredentials,
} from '../types/api'

function isUnauthorized(error: unknown): boolean {
  return error instanceof ApiError && error.statusCode === 401
}

function sessionErrorMessage(error: unknown): string {
  if (error instanceof TypeError) {
    return 'Layanan autentikasi tidak dapat dihubungi. Periksa koneksi lalu coba lagi.'
  }
  if (error instanceof ApiError && error.statusCode >= 500) {
    return 'Layanan autentikasi sedang bermasalah. Coba lagi sebentar.'
  }
  return 'Sesi belum dapat diverifikasi. Periksa koneksi lalu coba lagi.'
}

export function AuthProvider({ children }: PropsWithChildren) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [isCheckingSession, setIsCheckingSession] = useState(true)
  const [sessionError, setSessionError] = useState('')

  const refreshSession = useCallback(async () => {
    try {
      setUser(await getCurrentUser())
      setSessionError('')
    } catch (error: unknown) {
      if (isUnauthorized(error)) {
        setUser(null)
        setSessionError('')
      } else {
        setSessionError(sessionErrorMessage(error))
      }
    }
  }, [])

  useEffect(() => {
    let active = true

    void getCurrentUser()
      .then((currentUser) => {
        if (active) {
          setUser(currentUser)
          setSessionError('')
        }
      })
      .catch((error: unknown) => {
        if (!active) {
          return
        }
        if (isUnauthorized(error)) {
          setUser(null)
          setSessionError('')
        } else {
          setSessionError(sessionErrorMessage(error))
        }
      })
      .finally(() => {
        if (active) {
          setIsCheckingSession(false)
        }
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!user) {
      return
    }

    const checkSession = () => {
      void refreshSession()
    }
    const interval = window.setInterval(checkSession, 30_000)
    window.addEventListener('focus', checkSession)

    return () => {
      window.clearInterval(interval)
      window.removeEventListener('focus', checkSession)
    }
  }, [refreshSession, user])

  const login = useCallback(async (credentials: LoginCredentials) => {
    setUser(await createBrowserSession(credentials))
    setSessionError('')
  }, [])

  const register = useCallback(async (credentials: RegistrationCredentials) => {
    setUser(await createBrowserAccount(credentials))
    setSessionError('')
  }, [])

  const logout = useCallback(async () => {
    try {
      await endBrowserSession()
    } catch (error: unknown) {
      if (!isUnauthorized(error)) {
        throw error
      }
    }
    setUser(null)
    setSessionError('')
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isCheckingSession,
      sessionError,
      login,
      register,
      logout,
      retrySession: () => refreshSession(),
    }),
    [isCheckingSession, login, logout, refreshSession, register, sessionError, user],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
