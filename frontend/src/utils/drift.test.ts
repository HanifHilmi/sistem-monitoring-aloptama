import { describe, expect, it } from 'vitest'
import { offsetText } from './drift'

describe('offsetText', () => {
  it('has a sign, the unit, and the decimals its field needs', () => {
    expect(offsetText(-0.43, 'QNH', 'hPa', 'en')).toBe('−0.43 hPa')
    expect(offsetText(1.24, 'TEMP', '°C', 'en')).toBe('+1.2 °C')
    expect(offsetText(1.24, 'TEMP', '°C', 'id')).toBe('+1,2 °C')
  })
  it('gives no sign to an offset that rounds to nothing', () => {
    expect(offsetText(-0.04, 'TEMP', '°C', 'en')).toBe('0 °C')
  })
})
