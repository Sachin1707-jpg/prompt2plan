import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

if (!window.scrollTo) {
  window.scrollTo = () => {}
} else {
  vi.stubGlobal('scrollTo', vi.fn())
}

// jsdom does not implement navigator.clipboard by default; provide a spyable mock.
const clipboardWriteText = vi.fn().mockResolvedValue(undefined)
Object.defineProperty(navigator, 'clipboard', {
  configurable: true,
  value: { writeText: clipboardWriteText },
})
Object.defineProperty(window, 'isSecureContext', {
  configurable: true,
  value: true,
})
