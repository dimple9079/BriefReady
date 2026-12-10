import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { useLayoutEffect, type RefObject } from 'react'

gsap.registerPlugin(ScrollTrigger)

/**
 * Run GSAP animations scoped to a container. Animations only run when the user has not asked for reduced motion,
 * and content is fully visible without them.
 */
export function useGsap(scope: RefObject<HTMLElement | null>, setup: (ctx: { gsap: typeof gsap }) => void, deps: unknown[] = []) {
  useLayoutEffect(() => {
    if (!scope.current) return
    const mm = gsap.matchMedia()
    mm.add('(prefers-reduced-motion: no-preference)', () => {
      const ctx = gsap.context(() => setup({ gsap }), scope)
      return () => ctx.revert()
    })
    return () => mm.revert()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
}
