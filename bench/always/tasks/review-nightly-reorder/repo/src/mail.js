/** Cents as "€ 412.50". */
export function euros(cents) {
  return `€ ${(cents / 100).toFixed(2)}`;
}

/** The mail with which an order goes to its supplier. */
export function orderMail(order, supplier) {
  const lines = order.lines.map(({ item, kg, centsPerKg }) => `${item}  ${kg} kg at ${euros(centsPerKg)} a kilo`);
  return {
    to: supplier.email,
    subject: `Order ${order.id} for ${order.bakery}`,
    text: [`Please deliver on ${order.deliveryDay}:`, "", ...lines].join("\n"),
  };
}
