import { createContext } from 'react'

import type {
  AuthUser,
  LoginCredentials,
  RegistrationCredentials,
} from '../types/api'

export interface AuthContextValue {
  user: AuthUser | null
  isCheckingSession: boolean
  sessionError: string
  login: (credentials: LoginCredentials) => Promise<void>
  register: (credentials: RegistrationCredentials) => Promise<void>
  logout: () => Promise<void>
  retrySession: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)
