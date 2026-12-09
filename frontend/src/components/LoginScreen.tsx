import { useRef, useState } from 'react'
import type { FormEvent } from 'react'

import { ApiError } from '../services/api'
import type { LoginCredentials } from '../types/api'
import UiIcon from './UiIcon'
import lunchBuddy from '../assets/lunch-buddy.svg'
import './LoginScreen.css'

interface LoginScreenProps {
  onLogin: (credentials: LoginCredentials) => Promise<void>
  onNavigateToRegister: () => void
  sessionError: string
  onRetrySession: () => Promise<void>
}

function getLoginErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.statusCode === 401) {
      return 'Email atau kata sandi tidak cocok. Coba periksa lagi.'
    }
    if (error.statusCode === 422) {
      return 'Masukkan email dan kata sandi yang valid.'
    }
    if (error.statusCode === 429) {
      return 'Terlalu banyak percobaan. Tunggu sebentar lalu coba lagi.'
    }
    if (error.statusCode >= 500) {
      return 'Layanan sedang bermasalah. Coba lagi sebentar.'
    }
  }
  if (error instanceof TypeError) {
    return 'Tidak dapat terhubung ke server. Periksa koneksi lalu coba lagi.'
  }
  return 'Login belum berhasil. Coba lagi.'
}

export default function LoginScreen({
  onLogin,
  onNavigateToRegister,
  sessionError,
  onRetrySession,
}: LoginScreenProps) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isRetrying, setIsRetrying] = useState(false)
  const [loginError, setLoginError] = useState('')
  const requestInFlight = useRef(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (requestInFlight.current) {
      return
    }

    requestInFlight.current = true
    setIsSubmitting(true)
    setLoginError('')
    try {
      await onLogin({ email: email.trim(), password })
      setPassword('')
    } catch (error: unknown) {
      setLoginError(getLoginErrorMessage(error))
    } finally {
      requestInFlight.current = false
      setIsSubmitting(false)
    }
  }

  async function handleRetrySession() {
    setIsRetrying(true)
    try {
      await onRetrySession()
    } finally {
      setIsRetrying(false)
    }
  }

  return (
    <div className="app-page auth-page">
      <header className="site-header">
        <div className="content-width header-content">
          <a className="brand" href="/" aria-label="Dine-N-Dash, halaman utama">
            <span className="brand-mark" aria-hidden="true">
              <UiIcon name="meal" />
            </span>
            <span>
              dine<span className="brand-n">n</span>dash
              <span className="brand-period">.</span>
            </span>
          </a>
          <span className="header-motto">SEDIKIT JEDA. BANYAK TENAGA.</span>
          <p className="header-tagline">
            <UiIcon name="pin" /> ITB Ganesha
          </p>
        </div>
      </header>

      <main className="content-width auth-content">
        <section className="auth-promo" aria-labelledby="auth-promo-title">
          <p className="eyebrow">
            <span aria-hidden="true">✳</span> BUAT KAMU YANG JADWALNYA PADAT.
          </p>
          <h1 id="auth-promo-title">
            Jeda singkat.
            <br />
            Makan <span>dulu.</span>
          </h1>
          <p className="auth-promo-copy">
            Masuk untuk merencanakan makan di sela jadwal kuliahmu.
          </p>
          <img src={lunchBuddy} alt="" className="auth-illustration" />
          <p className="auth-promo-footnote">
            KAMI HITUNG WAKTUNYA. KAMU TINGGAL MAKAN.
          </p>
        </section>

        <section className="login-card" aria-labelledby="login-title">
          <p className="eyebrow">SELAMAT DATANG KEMBALI</p>
          <h2 id="login-title">Masuk ke akunmu.</h2>
          <p className="login-description">
            Gunakan email dan kata sandi akun Dine-N-Dash.
          </p>

          {sessionError && (
            <div className="login-alert" role="status">
              <p>{sessionError}</p>
              <button
                type="button"
                className="login-retry"
                disabled={isRetrying}
                onClick={() => void handleRetrySession()}
              >
                {isRetrying ? 'Memeriksa…' : 'Coba lagi'}
              </button>
            </div>
          )}

          {loginError && (
            <p className="login-error" role="alert">
              {loginError}
            </p>
          )}

          <form className="login-form" onSubmit={(event) => void handleSubmit(event)}>
            <div className="login-field">
              <label htmlFor="login-email">Email</label>
              <input
                id="login-email"
                type="email"
                name="email"
                autoComplete="username"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="nama@email.com"
                disabled={isSubmitting}
              />
            </div>
            <div className="login-field">
              <label htmlFor="login-password">Kata sandi</label>
              <div className="password-input">
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  name="password"
                  autoComplete="current-password"
                  required
                  minLength={12}
                  maxLength={128}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="Masukkan kata sandi"
                  disabled={isSubmitting}
                />
                <button
                  className="password-toggle"
                  type="button"
                  aria-label={showPassword ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi'}
                  aria-pressed={showPassword}
                  onClick={() => setShowPassword((shown) => !shown)}
                  disabled={isSubmitting}
                >
                  {showPassword ? 'Sembunyikan' : 'Tampilkan'}
                </button>
              </div>
            </div>
            <button
              className="login-submit"
              type="submit"
              disabled={isSubmitting}
            >
              {isSubmitting && <span className="login-spinner" aria-hidden="true" />}
              {isSubmitting ? 'Memproses login…' : 'Masuk'}
            </button>
          </form>

          <p className="auth-switch">
            Belum punya akun?{' '}
            <a
              href="/?auth=signup"
              onClick={(event) => {
                event.preventDefault()
                onNavigateToRegister()
              }}
            >
              Daftar sekarang
            </a>
          </p>
          <p className="login-security-note">
            Sesi memakai cookie HttpOnly; gunakan HTTPS untuk deployment.
          </p>
        </section>
      </main>
      <footer className="content-width auth-footer">
        <span>Dine-N-Dash</span>
        <p>Jeda singkat. Makan nikmat.</p>
      </footer>
    </div>
  )
}
