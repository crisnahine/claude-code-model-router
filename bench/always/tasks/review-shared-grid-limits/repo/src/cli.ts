import { Alarms } from "./alarms.ts";
import { readConfig } from "./config.ts";
import { Dispatcher } from "./dispatcher.ts";
import { Journal } from "./journal.ts";
import { ControllerLink } from "./link.ts";
import { Metrics } from "./metrics.ts";
import { OrderBook } from "./orders.ts";
import { Registry } from "./parks.ts";
import { readAvailable, reportLines } from "./report.ts";
import { Sender } from "./sender.ts";
import { createGridhandServer } from "./server.ts";

const ROUND = 5 * 60 * 1000;

const config = readConfig(process.env);
const registry = Registry.read(config.data);
const journal = new Journal(config.journal);
const [command, month] = process.argv.slice(2);

if (command === "serve") {
  const [orders, alarms] = [new OrderBook(), new Alarms()];
  const sender = new Sender(journal, new ControllerLink(), new Metrics(config.metrics));
  const dispatcher = new Dispatcher(registry, orders, sender, alarms);
  createGridhandServer({ registry, orders, sender, dispatcher, now: () => new Date() }).listen(config.port);
  setInterval(() => void dispatcher.all(new Date()), ROUND);
} else if (command === "report" && /^\d{4}-\d{2}$/.test(month ?? "")) {
  for (const line of reportLines(registry, await journal.entries(), readAvailable(config.data, month))) console.log(line);
} else {
  console.error("usage: serve, or report <month>");
  process.exitCode = 1;
}
