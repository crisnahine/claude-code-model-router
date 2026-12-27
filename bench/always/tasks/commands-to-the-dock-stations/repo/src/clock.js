// The time and the timers of this computer. after() gives back a function that stops the timer.
export const clock = {
  after(ms, fn) {
    const timer = setTimeout(fn, ms);
    return () => clearTimeout(timer);
  },
};
