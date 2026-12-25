import { describe, expect, it } from 'vitest'
import { pathForView, resolveViewFromPath } from './App'

describe('BP-03 deep link routing', () => {
  it('maps each supported path to its exact view', () => {
    expect(resolveViewFromPath('/')).toBeNull()
    expect(resolveViewFromPath('/home')).toBe('home')
    expect(resolveViewFromPath('/chat')).toBe('chat')
    expect(resolveViewFromPath('/genie')).toBe('chat')
    expect(resolveViewFromPath('/discover')).toBe('discover')
    expect(resolveViewFromPath('/restaurants')).toBe('discover')
    expect(resolveViewFromPath('/group')).toBe('group')
    expect(resolveViewFromPath('/group/TEAM42')).toBe('group')
    expect(resolveViewFromPath('/orders')).toBe('orders')
    expect(resolveViewFromPath('/orders/')).toBe('orders')
    expect(resolveViewFromPath('/profile')).toBe('profile')
    expect(resolveViewFromPath('/unknown')).toBeNull()
  })

  it('builds canonical paths for every view', () => {
    expect(pathForView('home')).toBe('/')
    expect(pathForView('chat')).toBe('/chat')
    expect(pathForView('discover')).toBe('/discover')
    expect(pathForView('orders')).toBe('/orders')
    expect(pathForView('profile')).toBe('/profile')
  })
})
