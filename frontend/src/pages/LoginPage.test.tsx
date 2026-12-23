import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { api, session } from '../api/client'
import { AuthProvider } from '../auth/AuthProvider'
import { useAuth } from '../auth/context'
import { mockApi, renderApp } from '../test/fixtures'
import { LoginPage } from './LoginPage'

function Gate() {
  return useAuth().isLoggedIn ? <p>Inside</p> : <LoginPage />
}
const renderGate = () =>
  renderApp(
    <AuthProvider>
      <Gate />
    </AuthProvider>,
  )

async function logIn() {
  const user = userEvent.setup()
  await user.type(screen.getByLabelText('Email'), 'ada@example.com')
  await user.type(screen.getByLabelText('Password'), 'correct horse')
  await user.click(screen.getByRole('button', { name: 'Log in' }))
}

it('logs in, and logs out again when the token expires', async () => {
  mockApi({
    'POST /auth/login': (body) => {
      expect(String(body)).toBe('username=ada%40example.com&password=correct+horse')
      return { body: { access_token: 'token' } }
    },
    'GET /accounts': () => ({
      status: 401,
      body: { code: 'not_authenticated', detail: 'Expired' },
    }),
  })
  renderGate()
  await logIn()
  expect(await screen.findByText('Inside')).toBeVisible()
  expect(session.get()).toBe('token')

  await expect(api.get('/accounts')).rejects.toThrow('Expired')
  expect(await screen.findByLabelText('Email')).toBeVisible()
  expect(session.get()).toBeNull()
})

it('shows why a login failed', async () => {
  mockApi({
    'POST /auth/login': () => ({
      status: 401,
      body: { code: 'not_authenticated', detail: 'Incorrect email or password' },
    }),
  })
  renderGate()
  await logIn()
  expect(await screen.findByRole('alert')).toHaveTextContent('Incorrect email or password')
})
