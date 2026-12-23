import { describe, expect, it } from 'vitest'
import { upcoming } from './systems'

describe('the systems still to come', () => {
  it('names none while the systems in SIMOLA are not known yet', () => {
    expect(upcoming(null)).toEqual([])
  })

  it('leaves out every type that is in SIMOLA', () => {
    expect(upcoming([{ type: 'AWOS_CAT3' }]).map((u) => u.type)).toEqual(['AWOS_CAT1', 'AWS', 'AWS_ARG'])
    expect(
      upcoming([{ type: 'AWOS_CAT3' }, { type: 'AWOS_CAT1' }, { type: 'AWS' }]).map((u) => u.type),
    ).toEqual(['AWS_ARG'])
  })
})
