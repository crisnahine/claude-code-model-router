/** Looks for parts that aren't in the book. A loop among the recipes has ended the command before. */
export function checkCommand(book) {
  const problems = [];
  for (const product of book.products) {
    if (!book.recipes.has(product.recipe)) problems.push(`${product.code}: no such recipe: ${product.recipe}`);
  }
  for (const recipe of book.recipes.values()) {
    for (const part of recipe.versions.flatMap((version) => version.parts)) {
      if (part.recipe !== undefined && !book.recipes.has(part.recipe)) {
        problems.push(`${recipe.code}: no such recipe: ${part.recipe}`);
      }
      if (part.ingredient !== undefined && !book.ingredients.has(part.ingredient)) {
        problems.push(`${recipe.code}: no such ingredient: ${part.ingredient}`);
      }
    }
  }
  return problems.length > 0 ? problems.join("\n") : `${book.products.length} products, nothing missing.`;
}
