/*
 * One clock for the landing film. The particle scene works out how far the film has been scrolled, once per
 * frame, and publishes it here; the captions read the same number, so text and particles can never drift apart.
 *
 *   step  0 = hero, 1..4 = the four scenes, fractions = between two scenes
 *   exit  0..1 while the finished film scrolls away
 */
const listeners = new Set()
export const filmProgress = {
  step: 0,
  exit: 0,
  publish(step, exit) {
    if (step === this.step && exit === this.exit) return
    this.step = step
    this.exit = exit
    listeners.forEach((fn) => fn(step, exit))
  },
  subscribe(fn) {
    listeners.add(fn)
    fn(this.step, this.exit)
    return () => listeners.delete(fn)
  },
}
