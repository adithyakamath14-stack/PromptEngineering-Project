// Checks and messages of the sign-in and register forms (SRS FR-U). The server checks everything again.
export const MIN_PASSWORD = 8
export const MAX_PASSWORD = 128

/** { email?, password?, consent? }: only the fields that need attention. */
export function formErrors({ email, password, consent }, registering) {
  const errors = {}
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) errors.email = 'Enter an email address such as name@example.com.'
  if (!password) errors.password = 'Enter your password.'
  else if (registering && (password.length < MIN_PASSWORD || password.length > MAX_PASSWORD))
    errors.password = `Use ${MIN_PASSWORD} to ${MAX_PASSWORD} characters.`
  if (registering && !consent) errors.consent = 'Tick this box to create an account.'
  return errors
}

/** What to tell the user about a failed reply of /api/auth/*. */
export function failureMessage(status, body) {
  if (status === 0) return 'Could not reach the server. Check that it is running and try again.'
  if (status === 400) return 'Enter a valid email address and a password of 8 to 128 characters.'
  if ([401, 403, 409, 429].includes(status) && body?.message) return body.message
  return 'The server could not do that. Please try again.'
}
