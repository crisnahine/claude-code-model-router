const TEXTS = {
  'hire.called-off': 'We have called off your hire.',
  'bill.due': 'There is something left to pay.',
  'deposit.returned': 'Your deposit is on its way back to you.',
};

export function start({ bus, outbox }) {
  for (const [event, text] of Object.entries(TEXTS)) {
    bus.on(event, `mail.${event.split('.')[0]}`, ({ hire }) => {
      outbox.push({ to: hire.mail, text });
    }, { rank: 80, when: ({ hire }) => Boolean(hire.mail) });
  }
}
