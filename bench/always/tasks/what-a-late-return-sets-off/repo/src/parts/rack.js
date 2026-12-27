// The board outside that shows how many bikes are free.
export function start(hut) {
  hut.free = 0;
  hut.bus.on('bike.ready', 'rack.count-up', () => { hut.free += 1; });
  hut.bus.on('return.taken', 'rack.make-room', () => {}, { rank: 5 });
}
