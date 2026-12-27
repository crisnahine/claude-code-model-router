#!/usr/bin/env node
// The desk's screen: reads a command or a question from each line and prints what comes of it.
//   node bin/desk.js <folder>          then type, or send lines in:  echo 'bike E-07' | node bin/desk.js data
import { createInterface } from 'node:readline';
import { euros } from '../src/money.js';
import { Refused, openShop } from '../src/shop.js';

const HELP = `rack [kind]                      what can go out now
bike <id>                        one bike
out                              what is out, and what is late
hire <number>                    one hire
customer <number>                one customer
extras                           child seats and the like
workshop                         the jobs that are open
waiting                          who waits for a bike
lend <customer> <end or -> <bike[+extra…]>…
back <hire> <bike> <km> [damage]
swap <hire> <bike> <by> <km> [damage]
extend <hire> <end or ->
pay <customer> <cents>
job <bike> <what>                into the workshop
done <job>                       out of the workshop
close                            the evening`;

const end = (text) => (text === '-' ? null : text);
const rest = (words) => words.join(' ') || undefined;

function run(shop, [word, ...args]) {
  switch (word) {
    case 'rack': return shop.rack(args[0]);
    case 'bike': return shop.bike(args[0]);
    case 'out': return shop.out();
    case 'hire': return shop.hire(Number(args[0]));
    case 'customer': return shop.customer(Number(args[0]));
    case 'extras': return shop.extras();
    case 'workshop': return shop.workshop();
    case 'waiting': return shop.waiting();
    case 'lend': {
      const items = args.slice(2).map((item) => item.split('+')).map(([bike, ...extras]) => ({ bike, extras }));
      return `hire ${shop.lend(Number(args[0]), items, end(args[1]))}`;
    }
    case 'back': shop.giveBack(Number(args[0]), args[1], Number(args[2]), rest(args.slice(3))); return 'ok';
    case 'swap': shop.swap(Number(args[0]), args[1], args[2], Number(args[3]), rest(args.slice(4))); return 'ok';
    case 'extend': shop.extend(Number(args[0]), end(args[1])); return 'ok';
    case 'pay': shop.pay(Number(args[0]), Number(args[1])); return `customer ${args[0]} owes ${euros(shop.customer(Number(args[0])).owes)}`;
    case 'job': shop.openJob(args[0], rest(args.slice(1))); return 'ok';
    case 'done': shop.finishJob(Number(args[0])); return 'ok';
    default: return HELP;
  }
}

if (process.argv.length !== 3) {
  console.error('usage: node bin/desk.js <folder>');
  process.exit(2);
}
const shop = openShop(process.argv[2]);
for await (const line of createInterface({ input: process.stdin })) {
  const words = line.trim().split(/\s+/);
  if (words[0] === 'close') {
    shop.close();
    break;
  }
  try {
    const came = run(shop, words);
    if (Array.isArray(came)) console.table(came);
    else console.log(came);
  } catch (error) {
    if (!(error instanceof Refused)) throw error;
    console.log(`no: ${error.message}`);
  }
}
