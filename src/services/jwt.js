// The backend owns signing and verification. The browser only reads claims for display.
const decoder = new TextDecoder()

function b64UrlToBytes(text) {
  const padded = text.replace(/-/g, '+').replace(/_/g, '/').padEnd(Math.ceil(text.length / 4) * 4, '=')
  return Uint8Array.from(atob(padded), (c) => c.charCodeAt(0))
}

const decodePart = (part) => JSON.parse(decoder.decode(b64UrlToBytes(part)))

export function isExpired(claims) {
  return !claims || typeof claims.exp !== 'number' || claims.exp * 1000 <= Date.now()
}

// Reads the payload without checking the signature. For display only.
export function decodeToken(token) {
  try {
    const parts = token.split('.')
    if (parts.length !== 3) return null
    return decodePart(parts[1])
  } catch {
    return null
  }
}
