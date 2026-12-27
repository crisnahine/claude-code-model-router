import { euros } from "../mail.js";

/** The mail to purchasing about a run. A part with nothing in it isn't there. */
export function reportMail(report, to) {
  const parts = [
    ["Orders made", report.made],
    ["Waiting for your approval", report.waiting],
    ["Below the supplier's minimum, looked at again tomorrow", report.tooSmall.map(tooSmall)],
    ["Sent", report.sent],
    ["Not sent, tried again tomorrow", report.notSent.map(({ order, reason }) => `${order}: ${reason}`)],
    ["Suppliers left out", report.failed.map(({ supplier, reason }) => `${supplier}: ${reason}`)],
  ];
  const text = parts
    .filter(([, lines]) => lines.length > 0)
    .map(([head, lines]) => [head, ...lines.map((line) => `- ${line}`)].join("\n"));
  return { to, subject: `Orders of ${report.day}`, text: text.join("\n\n") || "Nothing to order." };
}

function tooSmall({ bakery, supplier, value }) {
  return `${supplier} for ${bakery}: ${euros(value)}`;
}
