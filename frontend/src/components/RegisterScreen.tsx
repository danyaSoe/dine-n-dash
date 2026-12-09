import { useRef, useState } from 'react'
import type { FormEvent } from 'react'

import { ApiError } from '../services/api'
import type { RegistrationCredentials } from '../types/api'
import UiIcon from './UiIcon'
import lunchBuddy from '../assets/lunch-buddy.svg'
import './LoginScreen.css'

interface RegisterScreenProps {
  onRegister: (credentials: RegistrationCredentials) => Promise<void>
  onNavigateToLogin: () => void
  sessionError: string
  onRetrySession: () => Promise<void>
}

function getRegistrationErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.statusCode === 409) {
      return 'Email ini sudah terdaftar. Silakan masuk dengan akunmu.'
    }
    if (error.statusCode === 422) {
      return 'Periksa kembali format email dan kata sandi. Kata sandi minimal 12 karakter.'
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
  return 'Pendaftaran belum berhasil. Coba lagi.'
}

export default function RegisterScreen({
  onRegister,
  onNavigateToLogin,
  sessionError,
  onRetrySession,
}: RegisterScreenProps) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isRetrying, setIsRetrying] = useState(false)
  const [registerError, setRegisterError] = useState('')
  const requestInFlight = useRef(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (requestInFlight.current) {
      return
    }
    if (password !== confirmPassword) {
      setRegisterError('Konfirmasi kata sandi belum cocok.')
      return
    }

    requestInFlight.current = true
    setIsSubmitting(true)
    setRegisterError('')
    try {
      await onRegister({ email: email.trim(), password })
      setPassword('')
      setConfirmPassword('')
    } catch (error: unknown) {
      setRegisterError(getRegistrationErrorMessage(error))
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
            Buat akun untuk merencanakan makan di sela jadwal kuliahmu.
          </p>
          <img src={lunchBuddy} alt="" className="auth-illustration" />
          <p className="auth-promo-footnote">
            KAMI HITUNG WAKTUNYA. KAMU TINGGAL MAKAN.
          </p>
        </section>

        <section className="login-card" aria-labelledby="register-title">
          <p className="eyebrow">MULAI DARI SINI</p>
          <h2 id="register-title">Buat akun baru.</h2>
          <p className="login-description">
            Daftar dengan email dan buat kata sandi yang aman.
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

          {registerError && (
            <p className="login-error" role="alert">
              {registerError}
            </p>
          )}

          <form
            className="login-form"
            onSubmit={(event) => void handleSubmit(event)}
          >
            <div className="login-field">
              <label htmlFor="register-email">Email</label>
              <input
                id="register-email"
                type="email"
                name="email"
                autoComplete="email"
                maxLength={254}
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="nama@email.com"
                disabled={isSubmitting}
              />
            </div>
            <div className="login-field">
              <label htmlFor="register-password">Kata sandi</label>
              <div className="password-input">
                <input
                  id="register-password"
                  type={showPassword ? 'text' : 'password'}
                  name="password"
                  autoComplete="new-password"
                  required
                  minLength={12}
                  maxLength={128}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="Minimal 12 karakter"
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
            <div className="login-field">
              <label htmlFor="register-confirm-password">
                Konfirmasi kata sandi
              </label>
              <input
                id="register-confirm-password"
                type={showPassword ? 'text' : 'password'}
                name="confirm-password"
                autoComplete="new-password"
                required
                minLength={12}
                maxLength={128}
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
                placeholder="Ulangi kata sandi"
                disabled={isSubmitting}
              />
            </div>
            <button
              className="login-submit"
              type="submit"
              disabled={isSubmitting}
            >
              {isSubmitting && <span className="login-spinner" aria-hidden="true" />}
              {isSubmitting ? 'Membuat akun…' : 'Daftar'}
            </button>
          </form>

          <p className="auth-switch">
            Sudah punya akun?{' '}
            <a
              href="/"
              onClick={(event) => {
                event.preventDefault()
                onNavigateToLogin()
              }}
            >
              Masuk
            </a>
          </p>
          <p className="login-security-note">
            Kata sandi di-hash di server dan tidak disimpan di browser.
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
