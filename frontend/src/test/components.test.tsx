import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Evidence } from '../api/types'
import { segments } from '../components/analysis/MessageThread'
import { StatusBadge } from '../components/analysis/StatusBadge'

describe('StatusBadge', () => {
  it.each(['confirmed', 'unclear', 'missing', 'conflict'] as const)('renders a text label and icon for %s, not colour alone', (status) => {
    const { container } = render(<StatusBadge status={status} />)
    expect(container.textContent?.trim().length).toBeGreaterThan(0)
    expect(container.querySelector('svg')).not.toBeNull()
  })

  it('uses readable labels', () => {
    render(<StatusBadge status="conflict" />)
    expect(screen.getByText(/conflict/i)).toBeInTheDocument()
  })
})

describe('MessageThread segments', () => {
  const ev = (id: string, start: number, end: number): Evidence => ({ id, message_id: 'm1', start, end, quote: '' }) as unknown as Evidence

  it('highlights exact backend offsets', () => {
    const s = segments('budget is 40k only', [ev('E1', 10, 13)])
    expect(s.map((x) => x.text)).toEqual(['budget is ', '40k', ' only'])
    expect(s[1]?.ev?.id).toBe('E1')
  })

  it('skips overlapping and out-of-range spans', () => {
    const s = segments('abcdef', [ev('E1', 0, 3), ev('E2', 2, 5), ev('E3', 4, 99)])
    expect(s.map((x) => x.text)).toEqual(['abc', 'def'])
  })
})
