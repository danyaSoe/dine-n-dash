import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  createBrowserAccount,
  createBrowserSession,
  endBrowserSession,
  getCurrentUser,
} from './api'

const user = { email: 'student@example.com', role: 'user' as const }

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('browser authentication API', () => {
  it('registers an account and creates a cookie session', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(user), {
        status: 201,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await expect(
      createBrowserAccount({
        email: user.email,
        password: 'LongEnoughPassword123',
      }),
    ).resolves.toEqual(user)

    expect(fetchMock).toHaveBeenCalledWith('/api/users/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({
        email: user.email,
        password: 'LongEnoughPassword123',
      }),
    })
  })

  it('creates a cookie session without requiring a token in the response body', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(user), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await expect(
      createBrowserSession({
        email: user.email,
        password: 'LongEnoughPassword123',
      }),
    ).resolves.toEqual(user)

    expect(fetchMock).toHaveBeenCalledWith('/api/users/auth/session', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({
        email: user.email,
        password: 'LongEnoughPassword123',
      }),
    })
  })

  it('checks the current cookie session', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(user), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await expect(getCurrentUser()).resolves.toEqual(user)

    expect(fetchMock).toHaveBeenCalledWith('/api/users/auth/me', {
      credentials: 'same-origin',
    })
  })

  it('accepts an empty logout response', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(null, { status: 204 }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await expect(endBrowserSession()).resolves.toBeUndefined()

    expect(fetchMock).toHaveBeenCalledWith('/api/users/auth/logout', {
      method: 'POST',
      credentials: 'same-origin',
    })
  })
})
