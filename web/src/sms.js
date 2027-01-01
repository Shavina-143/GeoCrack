/* The one-time SMS code (Firebase Phone Authentication). Loaded only when the server has it switched on.
   Google sends the SMS and checks the code; our server then checks Google's signed token. */
export async function smsSend(phone, config, lang) {
  const { initializeApp, getApps } = await import('firebase/app')
  const A = await import('firebase/auth')
  const auth = A.getAuth(getApps().find(a => a.name === 'sms') || initializeApp(config, 'sms'))
  auth.languageCode = lang
  const digits = phone.replace(/[\s-]/g, '')
  const check = new A.RecaptchaVerifier(auth, 'sms-check', { size: 'invisible' })
  try {
    const confirmation = await A.signInWithPhoneNumber(auth, digits.startsWith('+') ? digits : `+94${digits.slice(1)}`, check)
    return { confirmation, done: () => A.signOut(auth).catch(() => {}) }
  } catch (e) { check.clear(); throw e }
}

export async function smsToken(sent, code) {
  const { user } = await sent.confirmation.confirm(code)
  const token = await user.getIdToken()
  sent.done()                                    // our own session token is all the phone keeps
  return token
}
